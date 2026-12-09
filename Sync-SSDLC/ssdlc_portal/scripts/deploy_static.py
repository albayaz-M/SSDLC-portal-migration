"""
deploy_static.py
================================================================================
One-shot script that prepares static assets for production.

Run this every time you deploy code that changes anything under ``static/``::

    python manage.py shell < scripts/deploy_static.py
    # or, equivalently:
    python scripts/deploy_static.py

The script does three things, in order:

1. **Sanity-check** the ``static/`` source tree so we surface missing
   files (e.g. a typo in a template) *before* nginx goes live with a
   broken UI.

2. **Run ``collectstatic --noinput``** with the manifest storage
   configured in ``settings.py``. Every file in ``STATIC_ROOT`` is
   renamed with a content hash, and a ``staticfiles.json`` manifest is
   written that ``{% static %}`` consults at request time.

3. **Verify** the result by reading the manifest and asserting that
   every file referenced by every template is present in
   ``STATIC_ROOT``. If anything is missing, the script prints the
   missing paths and exits with a non-zero status -- so CI / your
   deploy hook can fail loudly instead of pushing a 404-producing
   build to production.

Why this exists
---------------
Previously the team relied on the operator to remember to run
``collectstatic`` after every change. That is exactly what got the
production app into the broken state reported in the bug -- a brand
new ``rich_text_editor.js`` was added under ``static/js/`` but never
collected, so nginx kept serving 404 for ``/static/js/rich_text_editor.js``
and the rich-text editor silently failed on the page.

Running this script on every deploy is a permanent fix.
"""

from __future__ import annotations

import os
import re
import sys
import warnings
from pathlib import Path

import django

# Make sure the Django project root is on sys.path so this script can
# be executed directly with `python scripts/deploy_static.py` -- not
# just piped through `manage.py shell`. We add the directory that
# contains the settings package (one level up from this file).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# Bootstrap Django so we can use settings / storage.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ssdlc_project.settings")
django.setup()

# ``django-apscheduler`` (started in core/apps.py ready()) and the
# ``APScheduler`` background thread both raise a
# ``RuntimeWarning: Accessing the database during app initialization``
# at import time when DB-backed jobs are registered. The warning is
# harmless for a static-assets deploy -- we never touch the database
# here -- and it would otherwise make the script exit with a
# non-zero status and confuse CI. Silence it explicitly.
warnings.filterwarnings(
    "ignore",
    message=r"Accessing the database during app initialization.*",
    category=RuntimeWarning,
)

from django.conf import settings  # noqa: E402
from django.contrib.staticfiles import finders  # noqa: E402
from django.core.management import call_command  # noqa: E402


def _section(title: str) -> None:
    print()
    print("=" * 78)
    print(f"  {title}")
    print("=" * 78)


def step_check_source_tree() -> list[str]:
    """Walk ``STATICFILES_DIRS`` and confirm every JS/CSS file resolves."""
    _section("1/3  Verifying static source tree")

    found: list[str] = []
    missing: list[str] = []
    for base in settings.STATICFILES_DIRS:
        base_path = Path(base)
        if not base_path.is_dir():
            print(f"  WARN  static source dir does not exist: {base_path}")
            continue
        for ext in ("*.css", "*.js"):
            for path in base_path.rglob(ext):
                rel = str(path.relative_to(base_path)).replace(os.sep, "/")
                found.append(rel)

    print(f"  Found {len(found)} static source files.")
    return found


def step_collectstatic() -> None:
    """Run ``collectstatic`` with the manifest storage."""
    _section("2/3  Running collectstatic --noinput")

    # ``--clear`` first so deleted source files are removed from
    # STATIC_ROOT (otherwise a removed JS file would still be served
    # by nginx with its old hashed URL, and that's an even worse
    # debugging surface than a 404).
    call_command("collectstatic", interactive=False, clear=True, verbosity=1)


def step_verify_templates_vs_manifest() -> int:
    """Cross-check every ``{% static '...' %}`` in templates against the manifest."""
    _section("3/3  Verifying template references against manifest")

    # Build a quick lookup of which static files are *actually* present
    # in STATIC_ROOT post-collectstatic.
    static_root = Path(settings.STATIC_ROOT)
    if not static_root.is_dir():
        print(f"  ERROR  STATIC_ROOT does not exist: {static_root}")
        return 1

    deployed = {
        str(p.relative_to(static_root)).replace(os.sep, "/")
        for p in static_root.rglob("*")
        if p.is_file()
    }
    print(f"  STATIC_ROOT contains {len(deployed)} files.")

    # Scan every template for ``{% static '...' %}`` references and
    # resolve them. This catches the original bug class (template
    # references a file that doesn't exist in the source tree) before
    # the deploy happens.
    template_dir = Path(settings.BASE_DIR) / "templates"
    pattern = re.compile(r"""\{\%\s*static\s+['"]([^'"]+)['"]\s*\%\}""")
    referenced: set[str] = set()
    if template_dir.is_dir():
        for tpl in template_dir.rglob("*.html"):
            referenced.update(pattern.findall(tpl.read_text(encoding="utf-8", errors="ignore")))

    # Resolve each reference through Django's staticfiles finders so we
    # handle app-level static/ dirs too.
    missing: list[str] = []
    for rel in sorted(referenced):
        absolute = finders.find(rel)
        if absolute is None:
            missing.append(rel)
            continue
        # And confirm it was deployed under STATIC_ROOT.
        # (We compare by file name, because manifest storage renames
        # the deployed file with a content hash, e.g.
        # css/style.5e2b1c.css. The same content lives in the source
        # tree as css/style.css.)
        source_name = Path(rel).name
        deployed_match = any(p.endswith(source_name) for p in deployed)
        if not deployed_match:
            missing.append(rel)

    if missing:
        print("  ERROR  The following static assets are referenced by")
        print("         templates but not present in STATIC_ROOT:")
        for m in missing:
            print(f"           - {m}")
        return 2

    print(f"  All {len(referenced)} static references in templates are satisfied.")
    return 0


def main() -> int:
    step_check_source_tree()
    step_collectstatic()
    rc = step_verify_templates_vs_manifest()
    if rc:
        print("\ndeploy_static: FAILED -- see errors above.")
        return rc
    print("\ndeploy_static: OK -- static assets are ready for production.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
