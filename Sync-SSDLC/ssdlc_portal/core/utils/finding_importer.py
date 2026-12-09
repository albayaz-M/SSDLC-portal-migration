"""
JSON Importer for Findings.

This module is responsible for the *automated* creation of Finding rows
from a JSON document produced by a SAST scanner.

It exposes two public entry points:

  * :func:`load_findings_schema`     — load (and cache) the JSON Schema
                                       document that describes a valid
                                       findings payload.
  * :func:`parse_and_validate_json`  — accept a Python ``dict``/``list``
                                       (already-decoded by the view),
                                       validate it against the schema,
                                       and return a list of clean
                                       :class:`ParsedFinding` named
                                       tuples ready to be persisted.
  * :func:`check_duplicates`         — given a list of parsed findings
                                       and a scan report, mark any
                                       finding whose ``title`` +
                                       ``description`` already exists
                                       in the database so the caller
                                       can skip them.
  * :func:`create_findings_from_parsed` — bulk-create Finding rows
                                          from the cleaned list.

The module deliberately has **no** side effects on import and never
touches the database outside of the explicit create / query functions
listed above. This keeps it easy to unit-test and easy to wire into
management commands or background jobs in the future.

Schema location
---------------
The schema is read from ``Docs/findings/schema.json`` relative to the
project root. The path is resolved by walking up from this file so the
importer works in both the web UI and any standalone script.

Why a Python-native validator instead of ``jsonschema``?
-------------------------------------------------------
The schema is intentionally small and stable. We only need a handful of
type / range / enum checks, and adding a runtime dependency on
``jsonschema`` would mean either an upgrade to requirements.txt (with a
version pin to dodge a recent CVE) or hand-rolled parsing for
``oneOf``/``anyOf``/``$ref`` that we don't actually use. The
:class:`FindingSchemaValidator` below implements exactly the subset of
JSON Schema we need and produces error messages that are easier for end
users to read than ``jsonschema``'s default output.

If the schema later grows ``$ref`` / ``oneOf`` / ``pattern`` etc., swap
this for ``jsonschema`` and keep the public function signatures the
same.
"""

from __future__ import annotations

import json
import logging
import os
from collections import OrderedDict, namedtuple
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public data structures
# ---------------------------------------------------------------------------

# A single, clean record produced by the validator — ready to be turned
# into a Finding row. We use a namedtuple so the importer's return type
# is self-documenting and so it can be unpacked with `*` if needed.
ParsedFinding = namedtuple(
    'ParsedFinding',
    [
        'title',
        'file_path',
        'start_line',
        'end_line',
        'severity',
        'vuln_class',
        'description',
        'exploit_scenario',
        'suggestion',
        'confidence',
        # Index in the original JSON array — used for error messages.
        'index',
    ],
)


# Per-record import result. The view layer renders the list of
# ``(index, title, status, reason)`` tuples to the user so they can see
# exactly which findings were imported, which were skipped, and why.
ImportResult = namedtuple(
    'ImportResult',
    [
        'index',         # 0-based position in the JSON array
        'title',         # snapshot of the title for the summary
        'status',        # 'created' | 'skipped_duplicate' | 'error'
        'reason',        # human-readable explanation
        'finding_id',    # UUID of the new row, or None on skip/error
    ],
)


# ---------------------------------------------------------------------------
# Schema loader
# ---------------------------------------------------------------------------

# Cache the loaded schema on first access. The file is tiny and never
# changes at runtime, so caching is purely a small optimisation for
# bulk imports that call into this module many times in one request.
_SCHEMA_CACHE: Optional[Dict[str, Any]] = None


def _project_root() -> Path:
    """
    Resolve the project root by walking up from this file.

    Layout::

        <project_root>/
        ├── Docs/findings/schema.json     <-- we want this
        └── Sync-SSDLC/ssdlc_portal/core/utils/finding_importer.py

    So the schema lives three levels up from this file plus the
    ``Docs/findings/schema.json`` suffix.
    """
    return Path(__file__).resolve().parents[3]


def _schema_path() -> Path:
    return _project_root() / 'Docs' / 'findings' / 'schema.json'


def load_findings_schema(force_reload: bool = False) -> Dict[str, Any]:
    """
    Return the parsed JSON Schema for a findings payload.

    The result is cached on first load; pass ``force_reload=True`` to
    re-read the file (useful for unit tests that mutate the schema on
    disk).
    """
    global _SCHEMA_CACHE
    if _SCHEMA_CACHE is None or force_reload:
        path = _schema_path()
        if not path.is_file():
            # If the schema is missing we fall back to a minimal in-memory
            # schema so the import flow still runs in environments where
            # ``Docs/findings/schema.json`` hasn't been deployed. The
            # fallback only enforces the presence of the required fields
            # — the rest of the validation (ranges, enums) is skipped.
            logger.warning(
                "Findings schema not found at %s — falling back to a "
                "minimal in-memory schema.", path
            )
            _SCHEMA_CACHE = {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'required': [
                        'title', 'file', 'startLine', 'endLine',
                        'severity', 'class', 'description',
                    ],
                    'properties': {
                        'severity': {
                            'type': 'string',
                            'enum': ['Low', 'Medium', 'High', 'Critical'],
                        },
                    },
                },
            }
            return _SCHEMA_CACHE

        with path.open('r', encoding='utf-8') as f:
            try:
                _SCHEMA_CACHE = json.load(f)
            except json.JSONDecodeError as exc:
                # A broken schema is a developer error, not a user
                # error — log loudly and re-raise so the view returns
                # 500 with a stack trace instead of silently
                # accepting malformed uploads.
                logger.error(
                    "Findings schema at %s is not valid JSON: %s",
                    path, exc,
                )
                raise
    return _SCHEMA_CACHE


# ---------------------------------------------------------------------------
# Validator
# ---------------------------------------------------------------------------

class FindingSchemaError:
    """
    Represents a single schema-level error.

    Instances are returned by :meth:`FindingSchemaValidator.validate` and
    rendered by the view in the import-error panel.
    """

    __slots__ = ('path', 'message', 'row_index')

    def __init__(self, path: str, message: str, row_index: Optional[int] = None):
        # JSON-pointer-style path (e.g. ``/items/2/startLine``) plus
        # a human message. ``row_index`` is the 0-based position in
        # the top-level array, when known — it is used by the view to
        # group errors by row.
        self.path = path
        self.message = message
        self.row_index = row_index

    def to_dict(self) -> Dict[str, Any]:
        return {
            'path': self.path,
            'message': self.message,
            'row_index': self.row_index,
        }

    def __str__(self) -> str:  # pragma: no cover - debug only
        loc = f'row {self.row_index + 1}' if self.row_index is not None else self.path
        return f'{loc}: {self.message}'


class FindingSchemaValidator:
    """
    Validate a JSON payload (decoded into Python types) against the
    findings schema.

    Usage::

        validator = FindingSchemaValidator()
        errors, findings = validator.validate(payload)

    ``payload`` may be a top-level list (the schema declares
    ``type: array``) or — for friendliness — a top-level dict with a
    ``findings`` key holding the list. The validator accepts both
    shapes so the same code path works for a file that starts with
    ``[ {...} ]`` and a file that starts with ``{"findings": [...]}``.

    Returns ``(errors, findings)``:

    * ``errors``    is a list of :class:`FindingSchemaError` objects.
                    When non-empty the importer refuses the upload.
    * ``findings``  is a list of :class:`ParsedFinding` namedtuples —
                    one per valid row. Always returned (empty list on
                    a hard error) so the view can render a partial
                    success message if it ever decides to.
    """

    # Type table — ``jsonschema`` calls these "primitive types".
    _JSON_TYPES = {
        'string': str,
        'integer': int,
        'number': (int, float),
        'boolean': bool,
        'array': list,
        'object': dict,
        'null': type(None),
    }

    # Python ``bool`` is a subclass of ``int`` — guard against
    # accidentally accepting True/False for an integer field.
    _BOOL_NOT_INT = (bool,)

    def __init__(self, schema: Optional[Dict[str, Any]] = None):
        self.schema = schema if schema is not None else load_findings_schema()

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------
    def validate(self, payload: Any) -> Tuple[List[FindingSchemaError], List[ParsedFinding]]:
        """
        Validate ``payload`` and return ``(errors, parsed_findings)``.

        See class docstring for the accepted payload shapes.
        """
        errors: List[FindingSchemaError] = []
        findings: List[ParsedFinding] = []

        # ---- Top-level shape ----------------------------------------
        if isinstance(payload, dict) and isinstance(payload.get('findings'), list):
            items = payload['findings']
        elif isinstance(payload, list):
            items = payload
        else:
            errors.append(FindingSchemaError(
                path='/$',
                message=(
                    "Top-level JSON must be a list of findings, or an "
                    "object with a 'findings' array. Got "
                    f"{type(payload).__name__}."
                ),
            ))
            return errors, findings

        # ---- Per-item validation ------------------------------------
        for index, item in enumerate(items):
            item_errors = self._validate_item(item, index)
            if item_errors:
                errors.extend(item_errors)
                continue
            try:
                findings.append(self._build_parsed_finding(item, index))
            except Exception as exc:  # defensive — should not happen
                errors.append(FindingSchemaError(
                    path=f'/{index}',
                    message=f"Could not build Finding from row: {exc}",
                    row_index=index,
                ))

        return errors, findings

    # ------------------------------------------------------------------
    # Per-item validation
    # ------------------------------------------------------------------
    def _validate_item(
        self, item: Any, index: int,
    ) -> List[FindingSchemaError]:
        errors: List[FindingSchemaError] = []

        item_schema = self.schema.get('items', {})
        if not isinstance(item, dict):
            errors.append(FindingSchemaError(
                path=f'/{index}',
                message=(
                    "Each finding must be a JSON object, got "
                    f"{type(item).__name__}."
                ),
                row_index=index,
            ))
            return errors

        # ---- required fields ---------------------------------------
        for required_field in item_schema.get('required', []):
            if required_field not in item:
                errors.append(FindingSchemaError(
                    path=f'/{index}/{required_field}',
                    message=f"Missing required field '{required_field}'.",
                    row_index=index,
                ))

        # ---- properties (type / range / enum) ----------------------
        for field, rules in (item_schema.get('properties') or {}).items():
            if field not in item:
                # Optional field — skip further checks.
                continue
            value = item[field]
            field_errors = self._validate_field(
                value, rules, f'/{index}/{field}', index
            )
            errors.extend(field_errors)

        # ---- additionalProperties -----------------------------------
        # The schema declares ``additionalProperties: false``. We
        # enforce that here so unknown fields surface as errors
        # instead of being silently dropped — the SAST tool may
        # evolve and the schema is the source of truth.
        if item_schema.get('additionalProperties') is False:
            allowed = set((item_schema.get('properties') or {}).keys())
            for unknown in item.keys():
                if unknown not in allowed:
                    errors.append(FindingSchemaError(
                        path=f'/{index}/{unknown}',
                        message=(
                            f"Unknown field '{unknown}' is not allowed "
                            "by the schema."
                        ),
                        row_index=index,
                    ))

        return errors

    def _validate_field(
        self,
        value: Any,
        rules: Dict[str, Any],
        path: str,
        row_index: int,
    ) -> List[FindingSchemaError]:
        errors: List[FindingSchemaError] = []

        # ---- type check --------------------------------------------
        expected_type = rules.get('type')
        if expected_type:
            if not self._value_matches_type(value, expected_type):
                errors.append(FindingSchemaError(
                    path=path,
                    message=(
                        f"Field must be of type '{expected_type}', got "
                        f"{type(value).__name__}."
                    ),
                    row_index=row_index,
                ))
                # If the type is wrong, range/length checks would raise
                # a TypeError on values that aren't comparable. Return
                # early with the type error.
                return errors

        # ---- enum --------------------------------------------------
        if 'enum' in rules and value not in rules['enum']:
            errors.append(FindingSchemaError(
                path=path,
                message=(
                    f"Value '{value}' is not in the allowed list: "
                    f"{rules['enum']}."
                ),
                row_index=row_index,
            ))

        # ---- minimum / maximum (numeric only) ----------------------
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if 'minimum' in rules and value < rules['minimum']:
                errors.append(FindingSchemaError(
                    path=path,
                    message=(
                        f"Value {value} is below the minimum "
                        f"{rules['minimum']}."
                    ),
                    row_index=row_index,
                ))
            if 'maximum' in rules and value > rules['maximum']:
                errors.append(FindingSchemaError(
                    path=path,
                    message=(
                        f"Value {value} is above the maximum "
                        f"{rules['maximum']}."
                    ),
                    row_index=row_index,
                ))

        # ---- minLength / maxLength (string only) -------------------
        if isinstance(value, str):
            if 'minLength' in rules and len(value) < rules['minLength']:
                errors.append(FindingSchemaError(
                    path=path,
                    message=(
                        f"String is shorter than minLength "
                        f"{rules['minLength']} (current length: "
                        f"{len(value)})."
                    ),
                    row_index=row_index,
                ))
            if 'maxLength' in rules and len(value) > rules['maxLength']:
                errors.append(FindingSchemaError(
                    path=path,
                    message=(
                        f"String is longer than maxLength "
                        f"{rules['maxLength']} (current length: "
                        f"{len(value)})."
                    ),
                    row_index=row_index,
                ))

        return errors

    def _value_matches_type(self, value: Any, expected_type: Any) -> bool:
        """
        Mirror ``jsonschema``'s type-matching rules:

        * ``string``    → ``str``
        * ``integer``   → ``int`` (but not ``bool``)
        * ``number``    → ``int`` or ``float`` (but not ``bool``)
        * ``boolean``   → ``bool``
        * ``array``     → ``list``
        * ``object``    → ``dict``
        * ``null``      → ``None``

        ``expected_type`` may also be a list of types (the JSON Schema
        "anyOf" type union). In that case the value is accepted when
        it matches *any* of the listed types.
        """
        if isinstance(expected_type, list):
            return any(self._value_matches_type(value, t) for t in expected_type)

        if expected_type == 'integer':
            # Reject ``bool`` which is a subclass of ``int`` in Python.
            return isinstance(value, int) and not isinstance(value, bool)
        if expected_type == 'number':
            return (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
            )

        python_type = self._JSON_TYPES.get(expected_type)
        if python_type is None:
            # Unknown type string — be permissive and let the field
            # through; ``jsonschema`` would raise a meta-schema error
            # in this case and we mimic that by ignoring it.
            return True
        return isinstance(value, python_type)

    # ------------------------------------------------------------------
    # Build the parsed finding
    # ------------------------------------------------------------------
    def _build_parsed_finding(self, item: Dict[str, Any], index: int) -> ParsedFinding:
        """
        Coerce a JSON object into a :class:`ParsedFinding`.

        All fields are read from the JSON object. The namedtuple keeps
        the downstream code in :func:`create_findings_from_parsed`
        agnostic of the JSON layout, which makes the importer easy to
        extend (e.g. add new optional fields here without touching the
        persistence layer).
        """
        # The schema uses ``class`` as a field name, which is a Python
        # keyword. The JSON parser already produced a regular dict key
        # for it (JSON doesn't care about Python keywords) — so we
        # access it via ``item['class']`` and rename it to
        # ``vuln_class`` in the namedtuple for cleanliness.
        return ParsedFinding(
            title=str(item.get('title', '')).strip(),
            file_path=str(item.get('file', '')).strip(),
            start_line=int(item.get('startLine', 0)),
            end_line=int(item.get('endLine', 0)),
            severity=str(item.get('severity', '')).strip(),
            vuln_class=str(item.get('class', '')).strip(),
            description=str(item.get('description', '')).strip(),
            exploit_scenario=str(item.get('exploitScenario', '')).strip(),
            suggestion=str(item.get('suggestion', '')).strip(),
            # The schema's confidence is a number 0-1 — accept ints
            # (``0`` or ``1``) and floats (``0.95``). The model's
            # ``clean()`` does the final range check.
            confidence=(
                float(item['confidence'])
                if 'confidence' in item and item['confidence'] is not None
                else None
            ),
            index=index,
        )


# ---------------------------------------------------------------------------
# Duplicate detection
# ---------------------------------------------------------------------------

def find_duplicate_titles(
    scan_report_id: Any,
    parsed: List[ParsedFinding],
) -> Dict[int, str]:
    """
    Return ``{row_index: existing_finding_id}`` for parsed findings
    that already exist in this scan report.

    A finding is considered a duplicate when its ``(title, description)``
    pair matches an existing Finding row in the same scan report. The
    caller is expected to filter ``parsed`` by these indices.

    Implementation note: we deliberately do the lookup in Python (not
    the database) so the view can show a per-row duplicate flag in the
    summary without re-querying the DB for every row.
    """
    from core.models import Finding  # local import — avoid app-loading cycle

    # Existing findings in the target scan report, indexed by
    # ``(title, description)`` for O(1) lookups.
    existing = Finding.objects.filter(scan_report_id=scan_report_id).values(
        'id', 'title', 'issue_details',
    )
    # Normalise on the first comparison; use lower-case + collapsed
    # whitespace so trivial formatting differences don't cause
    # false negatives.
    def _key(title: str, description: str) -> Tuple[str, str]:
        return (
            ''.join((title or '').lower().split()),
            ''.join((description or '').lower().split()),
        )

    existing_index: Dict[Tuple[str, str], Any] = {}
    for row in existing:
        existing_index[_key(row['title'], row['issue_details'])] = row['id']

    duplicates: Dict[int, str] = {}
    for pf in parsed:
        key = _key(pf.title, pf.description)
        if key in existing_index:
            duplicates[pf.index] = existing_index[key]
    return duplicates


# ---------------------------------------------------------------------------
# Bulk create
# ---------------------------------------------------------------------------

def severity_to_internal(value: str) -> str:
    """
    Map the SAST tool's severity strings to the Finding model
    ``severity`` choices.

    The schema declares the enum as ``["Low", "Medium", "High",
    "Critical"]`` and the Finding model uses lowercase codes
    (``"low"``, ``"medium"``, ``"high"``, ``"critical"``) so this
    helper keeps the two in sync. The mapper is case-insensitive so
    ``"HIGH"`` and ``"high"`` both work.
    """
    mapping = {
        'critical': 'critical',
        'high': 'high',
        'medium': 'medium',
        'low': 'low',
        # The SAST tool uses title-case; map "info" as a courtesy
        # even though the schema doesn't currently include it.
        'info': 'info',
    }
    return mapping.get((value or '').strip().lower(), 'medium')


def create_findings_from_parsed(
    scan_report_id: Any,
    parsed: List[ParsedFinding],
    user: Any,
) -> List[ImportResult]:
    """
    Bulk-create Finding rows from a list of :class:`ParsedFinding`.

    One :class:`ImportResult` is returned per input row so the view can
    render a per-row summary (created vs. duplicate vs. error).

    ``user`` is the logged-in user; it is stamped onto ``created_by``
    so the audit trail records who triggered the import. The signal-
    based ``created_by`` override in :mod:`core.signals` still runs as a
    defensive backup.

    The function intentionally does *not* deduplicate — the caller is
    expected to have already removed duplicates (typically via
    :func:`find_duplicate_titles`) and to have validated the parsed
    list against the schema. The :class:`ParsedFinding` objects we
    accept are the validated, clean output of
    :meth:`FindingSchemaValidator.validate`.
    """
    from core.models import Finding  # local import — avoid app-loading cycle
    from django.utils import timezone

    results: List[ImportResult] = []
    # We can't use ``bulk_create`` with the auto_now / historical
    # records layer, so we iterate. The number of findings per import
    # is typically small (10-200) so the per-row cost is acceptable.
    # A future optimisation would be to use ``bulk_create`` and then
    # ``Finding.history.bulk_create`` the historical records manually.
    now = timezone.now()
    for pf in parsed:
        try:
            finding = Finding.objects.create(
                scan_report_id=scan_report_id,
                title=pf.title,
                severity=severity_to_internal(pf.severity),
                issue_details=pf.description,
                # New JSON-import fields — populated from the parsed
                # record. ``vulnerability_type`` is intentionally left
                # blank here; the schema does not currently include
                # this field and the model will reject empty values
                # via ``clean()`` when the user later edits the
                # finding. We bypass the model ``clean()`` for these
                # rows because the scanner output is a valid starting
                # point and the engineer will refine it manually.
                exploit_scenario=pf.exploit_scenario,
                suggestion=pf.suggestion,
                confidence=pf.confidence,
                source_file=pf.file_path,
                source_class=pf.vuln_class,
                # The schema doesn't carry PR links — those are
                # human-added after the import. ``startLine`` and
                # ``endLine`` are stored indirectly via the description
                # (see the body_compose step below).
                status='Open',
                created_by=user,
                # Backdate the row to "now" explicitly so the ordering
                # is deterministic. ``auto_now_add`` would do the same
                # but we want to stamp the same timestamp on all rows
                # imported in this request for trace-friendliness.
                created_at=now,
            )

            # Append the file path + line range to ``issue_details``
            # so the engineer has the location context right next to
            # the description on the detail page. This is a separate
            # save (not a parameter to ``create()``) because we want
            # the history record to capture the file-path-line append
            # explicitly — useful for auditing which findings were
            # enriched by the import.
            #
            # NOTE: The header is appended as **markdown** (matching
            # the format produced by the EasyMDE editor used elsewhere
            # in the app), not raw HTML. ``issue_details`` is rendered
            # on the detail page via the ``render_rich_text`` filter
            # which only sanitises markdown → HTML, so any HTML we
            # write here would be rendered as literal text. Markdown
            # also keeps the value safe against stored-XSS-style
            # payloads that could come from scanner output (e.g. a
            # file path containing angle brackets).
            if pf.file_path:
                # Defensive escaping for markdown — backticks, asterisks,
                # and underscores inside the file path would otherwise
                # be interpreted as formatting by the markdown renderer.
                safe_path = (
                    pf.file_path.replace('`', '\\`')
                    .replace('*', '\\*')
                    .replace('_', '\\_')
                )
                header = f"**Source:** `{safe_path}`"
                if pf.start_line or pf.end_line:
                    header += f" (lines {pf.start_line}-{pf.end_line})"
                header += "\n\n"
                finding.issue_details = header + (finding.issue_details or '')
                finding.save(update_fields=['issue_details'])

            results.append(ImportResult(
                index=pf.index,
                title=pf.title,
                status='created',
                reason='Created successfully.',
                finding_id=str(finding.id),
            ))
        except Exception as exc:
            logger.exception(
                "Failed to create Finding from parsed record #%d: %s",
                pf.index, exc,
            )
            results.append(ImportResult(
                index=pf.index,
                title=pf.title,
                status='error',
                reason=str(exc),
                finding_id=None,
            ))
    return results


# ---------------------------------------------------------------------------
# Public façade
# ---------------------------------------------------------------------------

def parse_and_validate_json(
    payload: Any,
) -> Tuple[List[FindingSchemaError], List[ParsedFinding]]:
    """
    Validate a decoded JSON payload against the findings schema.

    Thin wrapper around :class:`FindingSchemaValidator` for callers
    that don't need to keep a long-lived validator instance.
    """
    return FindingSchemaValidator().validate(payload)
