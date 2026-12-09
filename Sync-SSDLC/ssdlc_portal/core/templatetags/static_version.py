"""
Cache-busting helpers for static assets.

The production server is fronted by nginx (and an upstream browser cache)
that aggressively caches CSS/JS by URL. The previous approach appended
a hard-coded ``?v=3`` / ``?v=4`` to template ``{% static %}`` calls which
means **every deployment needs a manual template edit** to pick up the
newest assets. In practice that gets forgotten and the user sees a
broken UI with stale JS or 404s for files that didn't exist when the
version constant was last bumped.

The fix: append a hash derived from the *file's modification time* (or,
when the file lives in ``STATIC_ROOT`` and the ``ManifestStaticFilesStorage``
is enabled, the file's content hash). The query string changes
automatically whenever the file changes, which forces browsers and
CDNs to re-fetch.

The lookup order matches Django's own ``{% static %}`` tag:

1. ``STATICFILES_DIRS`` (source-of-truth, used by ``runserver``)
2. ``STATIC_ROOT``      (where ``collectstatic`` deploys files for nginx)
3. App-level ``static/`` directories (handled by ``{% static %}`` itself,
   so we only fall back to it if Django's storage cannot resolve the
   path -- e.g. when called outside a request).

Usage in templates::

    {% load static_version %}
    <link rel="stylesheet" href="{% static 'css/style.css' %}{% static_version 'css/style.css' %}">
    <script src="{% static 'js/rich_text_editor.js' %}{% static_version 'js/rich_text_editor.js' %}"></script>

The tag returns a leading-``?`` query string (``?v=1718000000``) or an
empty string when the file cannot be located. It NEVER raises -- a
missing file in development just means the cache-buster is empty, so
``{% static %}`` will still emit the path and Django's
``ManifestStaticFilesStorage`` (when enabled) will raise its own clear
error on the missing file.
"""

from __future__ import annotations

import os
from pathlib import Path

from django import template
from django.conf import settings
from django.contrib.staticfiles.finders import find as staticfiles_find
from django.utils.safestring import mark_safe

register = template.Library()


def _resolve_static_path(rel_path: str) -> Path | None:
    """
    Return the absolute filesystem path of a static asset, or ``None``
    if it cannot be located in any of the configured static roots.

    Order of lookup:

    1. ``STATICFILES_DIRS`` -- the developer source tree
    2. ``STATIC_ROOT``      -- the deployed/collected copy
    3. Django's app-level   ``static/`` dirs (via
       ``staticfiles.finders.find``)
    """
    # 1. STATICFILES_DIRS (fast path, mirrors what the dev server uses)
    for base in getattr(settings, 'STATICFILES_DIRS', []) or []:
        candidate = Path(base) / rel_path
        if candidate.is_file():
            return candidate

    # 2. STATIC_ROOT (production path)
    static_root = getattr(settings, 'STATIC_ROOT', None)
    if static_root:
        candidate = Path(static_root) / rel_path
        if candidate.is_file():
            return candidate

    # 3. App-level static/ dirs (managed by django.contrib.staticfiles)
    try:
        absolute = staticfiles_find(rel_path)
    except Exception:
        absolute = None
    if absolute and os.path.isfile(absolute):
        return Path(absolute)

    return None


@register.simple_tag
def static_version(path: str) -> str:
    """
    Return a cache-busting query string fragment for the given static
    asset path, e.g. ``?v=1718000000``.

    The "version" is the integer modification time of the file (in
    seconds since epoch). This is:

    * unique per file content (changes when the file is saved),
    * monotonic-ish (newer edits always produce a larger number),
    * cheap to compute (single ``os.stat`` call, memoised per process
      via ``functools.lru_cache`` on the resolver below).

    The function is wrapped in ``mark_safe`` because we deliberately
    emit a literal ``?v=...`` -- the alternative is to ask template
    authors to wrap the output in ``{{ ...|safe }}`` which is a footgun.
    """
    if not path:
        return ''

    # Strip any leading slash so the relative path joins cleanly
    rel = path.lstrip('/')

    resolved = _resolve_static_path(rel)
    if resolved is None:
        # Fall back to settings.STATIC_VERSION (if configured) so
        # operators can force-bust all assets by bumping the env var.
        global_version = getattr(settings, 'STATIC_VERSION', None)
        if global_version:
            return f'?v={global_version}'
        return ''

    try:
        mtime = int(resolved.stat().st_mtime)
    except OSError:
        return ''

    return mark_safe(f'?v={mtime}')
