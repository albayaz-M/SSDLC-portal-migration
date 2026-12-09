"""DefectDojo API integration for SSDLC findings."""

import base64
import mimetypes
import os
import re
from urllib.parse import urljoin, urlparse
import logging

import requests
from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from io import BytesIO
from PIL import Image
from core.models import DefectDojoFindingImport, DefectDojoProjectMapping, UserProfile

logger = logging.getLogger(__name__)

class DefectDojoError(Exception):
    """An actionable error returned by the DefectDojo integration."""


DEFECTDOJO_NUMERICAL_SEVERITY = {
    'Critical': 'S0',
    'High': 'S1',
    'Medium': 'S2',
    'Low': 'S3',
    'Info': 'S4',
}

SSDLCPORTAL_BASE_URL = 'https://sd01.syncfusion.com'
IMAGE_SOURCE_PATTERN = re.compile(
    r'(<img\b[^>]*\bsrc\s*=\s*["\'])([^"\']+)(["\'])',
    re.IGNORECASE,
)


def compress_image(image_bytes, max_width=1200, quality=75):
    image = Image.open(BytesIO(image_bytes))

    if image.mode != "RGB":
        image = image.convert("RGB")

    # Resize if too wide
    if image.width > max_width:
        ratio = max_width / image.width
        image = image.resize(
            (max_width, int(image.height * ratio)),
            Image.Resampling.LANCZOS,
        )

    output = BytesIO()
    image.save(output, format="JPEG", quality=quality, optimize=True)

    return output.getvalue(), "image/jpeg"



def _resolve_local_media_path(source):
    """Resolve a URL/path that points to a locally served media file.

    Returns an absolute filesystem path under ``MEDIA_ROOT`` if the source
    refers to a file that lives on the local disk and is exposed via
    ``MEDIA_URL``. Returns ``None`` for external URLs (http/https) or for
    sources that don't map to a real file. Guards against path-traversal
    by ensuring the resolved path stays inside ``MEDIA_ROOT``.
    """
    media_root = getattr(settings, 'MEDIA_ROOT', None)
    media_url = getattr(settings, 'MEDIA_URL', '/media/') or '/media/'

    if not media_root:
        return None

    # Skip data: URIs and absolute external URLs entirely.
    parsed = urlparse(source)
    if parsed.scheme in ('http', 'https'):
        return None

    # Normalize the path portion. ``source`` may be one of:
    #   /media/findings/<id>/<file>.png
    #   media/findings/<id>/<file>.png
    #   findings/<id>/<file>.png
    raw_path = parsed.path if parsed.scheme else source
    raw_path = (raw_path or '').lstrip('/')

    media_prefix = media_url.lstrip('/').rstrip('/')  # e.g. "media"
    if not media_prefix:
        return None

    if raw_path == media_prefix:
        return None
    if raw_path.startswith(media_prefix + '/'):
        relative = raw_path[len(media_prefix) + 1:]
    else:
        # Source doesn't reference MEDIA_URL at all -- not a local media file.
        return None

    # Reject obvious traversal attempts before joining with the root.
    if '..' in relative.split(os.sep) or os.path.isabs(relative):
        logger.warning("Rejected suspicious media path: %s", source)
        return None

    absolute = os.path.normpath(os.path.join(media_root, relative))
    normalized_root = os.path.normpath(media_root)
    if os.path.commonpath([absolute, normalized_root]) != normalized_root:
        logger.warning("Resolved media path escapes MEDIA_ROOT: %s", source)
        return None
    return absolute


def _load_image_bytes(source):
    """Return (image_bytes, content_type) for an image ``source``.

    Locally hosted media files (``/media/...``) are read straight from
    disk so we don't have to make an HTTP request back to ourselves --
    which fails in production when DEBUG is off or behind a TLS proxy.
    Anything that isn't a local media file falls back to an HTTP GET for
    absolute ``http(s)://`` URLs.
    """
    local_path = _resolve_local_media_path(source)
    if local_path and os.path.isfile(local_path):
        try:
            with open(local_path, 'rb') as fh:
                image_bytes = fh.read()
        except OSError as exc:
            logger.warning(
                "Failed to read local media file %s: %s", local_path, exc
            )
            image_bytes = None
        if image_bytes is not None:
            content_type = (
                mimetypes.guess_type(local_path)[0]
                or 'application/octet-stream'
            )
            return image_bytes, content_type

    if source.lower().startswith(('http://', 'https://')):
        try:
            response = requests.get(source, timeout=20)
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.warning(
                "Failed to fetch external image %s: %s", source, exc
            )
            return None, None
        content_type = (
            response.headers.get('Content-Type', '').split(';', 1)[0].strip()
            or mimetypes.guess_type(source)[0]
            or 'application/octet-stream'
        )
        return response.content, content_type

    # No way to obtain the bytes (relative path that isn't local media,
    # missing file, etc.) -- leave the tag untouched.
    return None, None


def embed_html_images(value):
    """Replace fetchable HTML image URLs with data URIs."""
    if not isinstance(value, str) or '<img' not in value.lower():
        return value

    def replace_source(match):
        source = match.group(2)
        if source.lower().startswith('data:'):
            return match.group(0)

        image_bytes, content_type = _load_image_bytes(source)
        if not image_bytes:
            return match.group(0)

        # Compress large images regardless of how they were loaded
        # (local media file or external HTTP(S) URL).
        MAX_INLINE_SIZE = 500 * 1024  # 500 KB
        if len(image_bytes) > MAX_INLINE_SIZE:
            try:
                compressed_bytes, compressed_type = compress_image(
                    image_bytes, quality=75
                )
                image_bytes, content_type = compressed_bytes, compressed_type
            except Exception as exc:
                logger.warning(
                    "Image compression failed for %s: %s", source, exc
                )
                # Fall back to embedding the original bytes verbatim
                # with the original content type. ``image_bytes`` and
                # ``content_type`` are already set, so nothing to do.

        # Always base64-encode so DefectDojo receives an inline
        # ``data:`` URI regardless of image source or size.
        encoded = base64.b64encode(image_bytes).decode('ascii')
        return f'{match.group(1)}data:{content_type};base64,{encoded}{match.group(3)}'

    return IMAGE_SOURCE_PATTERN.sub(replace_source, value)


def build_finding_payload(finding, request):
    mapping = DefectDojoProjectMapping.objects.filter(
        project_id=finding.scan_report.feature.project_id
    ).first()
    if not mapping:
        raise DefectDojoError('No DefectDojo test ID is configured for this project.')
    reporter_user = finding.assigned_to or request.user
    try:
        reporter_id = reporter_user.profile.defectdojo_reporter_id
    except (AttributeError, UserProfile.DoesNotExist):
        reporter_id = None
    if reporter_id is None:
        raise DefectDojoError(
            'No DefectDojo reporter ID is configured for the finding assignee.'
            if finding.assigned_to
            else 'No DefectDojo reporter ID is configured for the current user.'
        )

    finding_url = SSDLCPORTAL_BASE_URL + reverse(
        'web:finding-detail', kwargs={'pk': finding.id}
    )
    report_url = finding.scan_report.scan_report_url or request.build_absolute_uri(
        reverse('web:scanreport-detail', kwargs={'pk': finding.scan_report_id})
    )
    references = []
    for label, value in (
        ('PR', finding.pr_link),
        ('Fix PR', finding.fix_pr),
        ('Finding', finding_url),
        ('Scan report', report_url),
        ('Risk acceptance', finding.risk_acceptance_url),
    ):
        if value:
            references.append(f'{label}: {value}')

    severity = finding.get_severity_display()
    payload = {
        'test': mapping.test_id,
        'reporter': reporter_id,
        'title': finding.title,
        'description': finding.issue_details or '',
        'steps_to_reproduce': finding.exploit_scenario or '',
        'mitigation': finding.suggestion or '',
        'severity': severity,
        'numerical_severity': DEFECTDOJO_NUMERICAL_SEVERITY[severity],
        'active': finding.status in ('Open', 'In-Progress', 'Review', 'Dev team pending'),
        'verified': True,
        'false_p': finding.status == 'False positive',
        'duplicate': False,
        'out_of_scope': False,
        'risk_accepted': finding.status == 'Risk Acceptance',
        'found_by': [9],
        'references': '\n'.join(references),
        'severity_justification': finding.appsec_validation or '',
        'unique_id_from_tool': f'ssdlc-{finding.id}',
        'vuln_id_from_tool': finding.vulnerability_type or '',
    }
    return {
        key: embed_html_images(value) if isinstance(value, str) else value
        for key, value in payload.items()
    }


def import_finding(finding, request, force=False):
    record = DefectDojoFindingImport.objects.filter(finding=finding).first()
    if record and record.status == 'imported' and not force:
        return {
            'status': 'duplicate',
            'message': 'This finding was already imported to DefectDojo.',
            'defectdojo_id': record.defectdojo_id,
            'imported_at': (
                record.imported_at.isoformat() if record.imported_at else None
            ),
            'existing': True,
        }

    payload = build_finding_payload(finding, request)
    record = record or DefectDojoFindingImport(finding=finding)
    record.payload = payload
    record.attempts += 1
    record.status = 'failed'
    record.last_error = ''
    record.save()

    token = getattr(settings, 'DEFECTDOJO_API_TOKEN', '')
    if not token:
        message = 'DefectDojo API token is not configured.'
        record.last_error = message
        record.save(update_fields=['status', 'last_error', 'attempts', 'payload', 'updated_at'])
        return {'status': 'error', 'message': message}

    base_url = getattr(settings, 'DEFECTDOJO_BASE_URL', 'https://sfdo.syncfusion.com/').rstrip('/') + '/'
    headers = {
        'Authorization': f'Token {token}',
        'Content-Type': 'application/json',
    }
    try:
        response = requests.post(
            urljoin(base_url, 'api/v2/findings/'),
            json=payload,
            headers=headers,
            timeout=20,
        )
        if not 200 <= response.status_code < 300:
            detail = response.text[:1000] or f'HTTP {response.status_code}'
            raise DefectDojoError(f'DefectDojo rejected the finding ({response.status_code}): {detail}')
        data = response.json() if response.content else {}
        defectdojo_id = data.get('id')
        if not defectdojo_id:
            raise DefectDojoError('DefectDojo did not return the created finding ID.')

        if finding.status == 'Fixed':
            close_response = requests.post(
                urljoin(base_url, f'api/v2/findings/{defectdojo_id}/close/'),
                json={'is_mitigated': True},
                headers=headers,
                timeout=20,
            )
            if not 200 <= close_response.status_code < 300:
                detail = close_response.text[:1000] or f'HTTP {close_response.status_code}'
                raise DefectDojoError(
                    f'DefectDojo could not close the finding ({close_response.status_code}): {detail}'
                )

        # note_entry = embed_html_images(
        #     '\n'.join(
        #         line for line in (
        #             f'SSDLC status: {finding.status}',
        #             f'Fix PR: {finding.fix_pr}' if finding.fix_pr else '',
        #             f'Development details: {finding.dev_team_justification}'
        #             if finding.dev_team_justification else '',
        #             f'AppSec validation: {finding.appsec_validation}'
        #             if finding.appsec_validation else '',
        #             f'Risk acceptance: {finding.risk_acceptance_url}'
        #             if finding.risk_acceptance_url else '',
        #         )
        #         if line
        #     )
        # )
        # note_response = requests.post(
        #     urljoin(base_url, f'api/v2/findings/{defectdojo_id}/notes/'),
        #     json={'entry': note_entry, 'private': False},
        #     headers=headers,
        #     timeout=20,
        # )
        # if not 200 <= note_response.status_code < 300:
        #     detail = note_response.text[:1000] or f'HTTP {note_response.status_code}'
        #     raise DefectDojoError(
        #         f'DefectDojo could not add the finding note ({note_response.status_code}): {detail}'
        #     )
    except (requests.RequestException, ValueError, DefectDojoError) as exc:
        record.last_error = str(exc)
        record.save(update_fields=['status', 'last_error', 'attempts', 'payload', 'updated_at'])
        return {'status': 'error', 'message': str(exc), 'existing': bool(record.id)}

    record.status = 'imported'
    record.defectdojo_id = defectdojo_id
    record.imported_at = timezone.now()
    record.last_error = ''
    record.save(update_fields=['status', 'defectdojo_id', 'imported_at', 'last_error', 'attempts', 'payload', 'updated_at'])
    return {
        'status': 'imported',
        'message': 'Finding imported successfully.',
        'defectdojo_id': record.defectdojo_id,
        'imported_at': record.imported_at.isoformat() if record.imported_at else None,
        'existing': False,
    }
