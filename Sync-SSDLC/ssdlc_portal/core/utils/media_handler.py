"""
Media handler utility for Scan Reports / Findings feature.

Folder hierarchy (relative to ``settings.MEDIA_ROOT``)::

    media/
    └── findings/
        └── {feature_uuid}/
            └── {scan_report_uuid}/
                └── {finding_uuid}/
                    └── images/
                        ├── 2026_07_01_143022_screenshot_1.png
                        └── 2026_07_01_143105_code_snippet.jpg

File naming convention: ``YYYY_MM_DD_HHMMSS_{description}.{ext}``

This module is import-safe on its own (no Django models are imported at module
load time); only ``django.conf.settings`` is referenced for the media root.
"""

import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from django.conf import settings


# ---------------------------------------------------------------------------
# Image validation
# ---------------------------------------------------------------------------

def _get_allowed_extensions():
    """Read the image-extension whitelist from settings (falls back to a sane default)."""
    return [
        ext.lower().lstrip('.')
        for ext in getattr(settings, 'ALLOWED_IMAGE_EXTENSIONS', [
            'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg'
        ])
    ]


def validate_image_file(image_file):
    """
    Validate that the supplied file-like object is an image with an allowed
    extension.

    Args:
        image_file: an uploaded file (Django's ``UploadedFile`` or any object
            exposing a ``name`` attribute / property).

    Returns:
        True if the file extension is in the whitelist, False otherwise.
    """
    if image_file is None:
        return False
    name = getattr(image_file, 'name', None) or ''
    if not name:
        return False
    ext = os.path.splitext(name)[1].lower().lstrip('.')
    return ext in _get_allowed_extensions()


# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------

def _media_root():
    """Return ``settings.MEDIA_ROOT`` as an absolute ``Path``."""
    return Path(settings.MEDIA_ROOT).resolve()


def get_feature_media_path(feature_uuid):
    """Return absolute path: ``media/findings/{feature_uuid}``."""
    return _media_root() / 'findings' / str(feature_uuid)


def get_report_media_path(feature_uuid, scan_report_uuid):
    """Return absolute path: ``media/findings/{feature_uuid}/{scan_report_uuid}``."""
    return get_feature_media_path(feature_uuid) / str(scan_report_uuid)


def get_finding_media_path(feature_uuid, scan_report_uuid, finding_uuid):
    """
    Return absolute path:
    ``media/findings/{feature_uuid}/{scan_report_uuid}/{finding_uuid}``
    """
    return get_report_media_path(feature_uuid, scan_report_uuid) / str(finding_uuid)


def get_finding_images_dir(feature_uuid, scan_report_uuid, finding_uuid):
    """
    Return absolute path to the ``images/`` subfolder for a finding:
    ``media/findings/{feature_uuid}/{scan_report_uuid}/{finding_uuid}/images``
    """
    return get_finding_media_path(feature_uuid, scan_report_uuid, finding_uuid) / 'images'


# ---------------------------------------------------------------------------
# Folder creation
# ---------------------------------------------------------------------------

def create_finding_media_folder(feature_uuid, scan_report_uuid, finding_uuid):
    """
    Create the folder hierarchy (including the ``images/`` subfolder) for a
    finding. Idempotent — no error is raised if the folders already exist.

    Returns:
        Path: absolute path to the finding media folder (the parent of
        ``images/``).
    """
    folder = get_finding_media_path(feature_uuid, scan_report_uuid, finding_uuid)
    images_dir = folder / 'images'
    folder.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)
    return folder


# ---------------------------------------------------------------------------
# File naming
# ---------------------------------------------------------------------------

def generate_image_filename(description=''):
    """
    Generate a timestamped image filename.

    Format: ``YYYY_MM_DD_HHMMSS_{description}.{ext}``
    The extension MUST be supplied by the caller via ``original_filename`` —
    this helper returns the filename stem only when ``description`` is given,
    or a full stem like ``2026_07_01_143022_screenshot`` ready to receive an
    extension.

    Args:
        description (str): optional human-friendly description; sanitised to
            ``[A-Za-z0-9_-]`` characters only. Defaults to ``image``.

    Returns:
        str: filename stem WITHOUT extension, e.g.
        ``2026_07_01_143022_database_error``.
    """
    stamp = datetime.now().strftime('%Y_%m_%d_%H%M%S')
    # Sanitise description: keep alphanumerics, underscore, hyphen only.
    safe_desc = ''.join(
        ch for ch in (description or '').strip().replace(' ', '_')
        if ch.isalnum() or ch in ('_', '-')
    )
    if not safe_desc:
        safe_desc = 'image'
    return f"{stamp}_{safe_desc}"


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------

def upload_finding_image(finding_uuid, feature_uuid, scan_report_uuid,
                        image_file, description=''):
    """
    Save an uploaded image to the finding's media folder.

    The folder hierarchy (and the ``images/`` subfolder) are created on demand.
    The file is renamed using ``generate_image_filename(description)`` plus the
    original extension so file names are unique, sortable, and human-readable.

    Args:
        finding_uuid (str|UUID): UUID of the Finding.
        feature_uuid (str|UUID): UUID of the parent Feature.
        scan_report_uuid (str|UUID): UUID of the parent ScanReport.
        image_file: file-like object (Django ``UploadedFile``) with a ``name``.
        description (str): optional label appended to the filename stem.

    Returns:
        str: the URL path (relative to ``MEDIA_URL``) where the image is served,
        e.g. ``/media/findings/<feature>/<report>/<finding>/images/2026_...png``.

    Raises:
        ValueError: if the file is not a valid image (extension denied).
    """
    if not validate_image_file(image_file):
        raise ValueError('Invalid file type')

    # Ensure folders exist first so we always have a destination.
    create_finding_media_folder(feature_uuid, scan_report_uuid, finding_uuid)

    ext = os.path.splitext(image_file.name)[1].lower().lstrip('.')
    stem = generate_image_filename(description)
    filename = f"{stem}.{ext}"

    images_dir = get_finding_images_dir(feature_uuid, scan_report_uuid, finding_uuid)
    dest_path = images_dir / filename

    # Guard against duplicate-name collisions: append a short UUID suffix.
    if dest_path.exists():
        suffix = str(uuid.uuid4())[:8]
        filename = f"{stem}_{suffix}.{ext}"
        dest_path = images_dir / filename

    # Stream-save the uploaded file to disk in chunks to support large files.
    image_file.seek(0)
    with open(dest_path, 'wb') as out:
        for chunk in image_file.chunks():
            out.write(chunk)

    # URL path from MEDIA_URL.
    rel = dest_path.relative_to(_media_root()).as_posix()
    return f"{settings.MEDIA_URL}{rel}"


# ---------------------------------------------------------------------------
# Cascade deletion
# ---------------------------------------------------------------------------

def delete_finding_media_folder(finding_uuid, feature_uuid, scan_report_uuid):
    """
    Remove the entire ``media/findings/{feature}/{report}/{finding}/`` folder.
    Silently succeeds if the folder doesn't exist.
    """
    folder = get_finding_media_path(feature_uuid, scan_report_uuid, finding_uuid)
    if folder.exists():
        shutil.rmtree(folder, ignore_errors=True)


def delete_report_media_folder(scan_report_uuid, feature_uuid):
    """
    Remove the entire ``media/findings/{feature}/{report}/`` folder
    (used by ScanReport cascade deletion).
    Silently succeeds if the folder doesn't exist.
    """
    folder = get_report_media_path(feature_uuid, scan_report_uuid)
    if folder.exists():
        shutil.rmtree(folder, ignore_errors=True)


def delete_feature_findings_media(feature_uuid):
    """
    Remove the entire ``media/findings/{feature}/`` folder
    (used by Feature cascade deletion).
    Silently succeeds if the folder doesn't exist.
    """
    folder = get_feature_media_path(feature_uuid)
    if folder.exists():
        shutil.rmtree(folder, ignore_errors=True)


# ---------------------------------------------------------------------------
# Listing (used by Finding detail view in Task 4)
# ---------------------------------------------------------------------------

def list_finding_images(feature_uuid, scan_report_uuid, finding_uuid):
    """
    Return a list of public URLs for every image stored in a finding's
    ``images/`` folder. The list is sorted by filename (which sorts by
    timestamp thanks to the naming convention).

    Returns an empty list when the folder does not exist.
    """
    images_dir = get_finding_images_dir(feature_uuid, scan_report_uuid, finding_uuid)
    if not images_dir.exists():
        return []

    urls = []
    valid_exts = set(_get_allowed_extensions())
    for entry in sorted(os.listdir(images_dir)):
        full = images_dir / entry
        if not full.is_file():
            continue
        ext = os.path.splitext(entry)[1].lower().lstrip('.')
        if ext not in valid_exts:
            continue
        rel = full.relative_to(_media_root()).as_posix()
        urls.append(f"{settings.MEDIA_URL}{rel}")
    return urls


# ---------------------------------------------------------------------------
# Staged uploads for not-yet-saved Findings
# ---------------------------------------------------------------------------
#
# When a user pastes/drops an image into a Finding form before the Finding
# row has been saved (i.e. no UUID yet), we cannot write to
# ``media/findings/{feature}/{report}/{finding_uuid}/images/`` because the
# finding_uuid does not exist. Instead we store the image in a per-user
# staging area and rewrite the URL in the rich-text fields when the
# Finding is finally saved.
#
# Layout::
#
#     media/findings/_staging/
#     └── {user_id}/
#         └── {staging_id}/
#             └── images/
#                 └── 2026_07_01_143022_screenshot.png
#
# The URL returned to the browser is
# ``/media/findings/_staging/{user_id}/{staging_id}/images/{filename}``.
# On Finding save we scan the rich-text fields for any such URL and move
# the file to the proper finding media folder, rewriting the URL in-place.

STAGING_ROOT = '_staging'
STAGING_URL_PREFIX = f'findings/{STAGING_ROOT}'


def get_staging_dir(user_id, staging_id):
    """Return absolute path to a user's staging directory."""
    return _media_root() / STAGING_URL_PREFIX / str(user_id) / str(staging_id)


def get_staging_images_dir(user_id, staging_id):
    """Return absolute path to a user's staging ``images/`` directory."""
    return get_staging_dir(user_id, staging_id) / 'images'


def create_staging_folder(user_id, staging_id):
    """
    Create (idempotent) the per-user/per-staging folder and its
    ``images/`` subfolder. Returns the absolute path to the images dir.
    """
    images_dir = get_staging_images_dir(user_id, staging_id)
    images_dir.mkdir(parents=True, exist_ok=True)
    return images_dir


def upload_staged_finding_image(user_id, staging_id, image_file, description=''):
    """
    Save an uploaded image to the per-user staging area.

    Args:
        user_id (int|str): the uploading user's id.
        staging_id (str|UUID): a stable id (e.g. the ScanReport UUID) that
            groups all images uploaded in the same form session.
        image_file: Django ``UploadedFile`` (or any file-like object).
        description (str): optional label appended to the filename stem.

    Returns:
        str: the URL path (relative to MEDIA_URL) of the saved image, e.g.
        ``/media/findings/_staging/12/<scan_report_uuid>/images/<file>.png``.

    Raises:
        ValueError: if the file extension is not in the whitelist.
    """
    if not validate_image_file(image_file):
        raise ValueError('Invalid file type')

    create_staging_folder(user_id, staging_id)

    ext = os.path.splitext(image_file.name)[1].lower().lstrip('.')
    stem = generate_image_filename(description)
    filename = f"{stem}.{ext}"

    images_dir = get_staging_images_dir(user_id, staging_id)
    dest_path = images_dir / filename

    if dest_path.exists():
        suffix = str(uuid.uuid4())[:8]
        filename = f"{stem}_{suffix}.{ext}"
        dest_path = images_dir / filename

    image_file.seek(0)
    with open(dest_path, 'wb') as out:
        for chunk in image_file.chunks():
            out.write(chunk)

    rel = dest_path.relative_to(_media_root()).as_posix()
    return f"{settings.MEDIA_URL}{rel}"


def get_staging_url_prefix(user_id, staging_id):
    """
    Return the URL prefix that identifies a user's staging session, e.g.
    ``/media/findings/_staging/12/<scan_report_uuid>``.

    Used by callers that need to scan rich-text content for staged URLs
    belonging to a specific session.
    """
    return f"{settings.MEDIA_URL}{STAGING_URL_PREFIX}/{user_id}/{staging_id}"


def move_staged_to_finding(user_id, staging_id, finding, rich_text_fields):
    """
    Move every staged image referenced from ``rich_text_fields`` into the
    Finding's permanent media folder and rewrite the URL in the supplied
    text values (in place).

    Args:
        user_id (int|str): the uploading user's id.
        staging_id (str|UUID): the staging session id.
        finding: a saved ``Finding`` instance (must have a UUID and
            ``feature_uuid`` / ``scan_report_uuid`` properties).
        rich_text_fields (dict[str, str]): mapping of field-name -> text
            value. Each value is scanned for staged URLs, files are
            moved, and the value is replaced in the dict.

    Returns:
        dict: ``{field_name: (moved_count, [staged_url, ...])}`` for
        diagnostics and logging.
    """
    if not finding or not getattr(finding, 'id', None):
        return {name: (0, []) for name in rich_text_fields}

    feature_uuid = finding.feature_uuid
    scan_report_uuid = finding.scan_report_uuid
    if not feature_uuid or not scan_report_uuid:
        return {name: (0, []) for name in rich_text_fields}

    staging_prefix = get_staging_url_prefix(user_id, staging_id)
    staging_prefix_slash = staging_prefix.rstrip('/') + '/'

    # Make sure the permanent images folder exists before we move anything.
    create_finding_media_folder(feature_uuid, scan_report_uuid, str(finding.id))

    target_images_dir = get_finding_images_dir(
        feature_uuid, scan_report_uuid, str(finding.id)
    )

    summary = {}

    import re
    # Match `<img ... src="<staging_prefix>/.../<file>" ...>` so we only
    # rewrite URLs that are actually staging references and avoid
    # touching other parts of the HTML.
    img_pattern = re.compile(
        r'(<img\b[^>]*\bsrc=")(' + re.escape(staging_prefix_slash) + r'[^"]+)("[^>]*>)',
        re.IGNORECASE,
    )

    for field_name, text in rich_text_fields.items():
        if not text:
            summary[field_name] = (0, [])
            continue

        moved = []
        # de-dup in case the same image is referenced more than once
        unique_urls = sorted(set(img_pattern.findall(text)), key=lambda x: x[1])

        for _prefix, staged_url, suffix in unique_urls:
            # Convert URL to a filesystem path
            try:
                rel = staged_url[len(settings.MEDIA_URL):]
            except Exception:
                continue
            src_path = _media_root() / Path(rel)
            if not src_path.is_file():
                # Staged file already moved or never existed — skip.
                continue

            # Choose a unique destination filename. Reuse the original
            # filename if it doesn't collide, else add a short suffix.
            original_name = src_path.name
            dest_path = target_images_dir / original_name
            if dest_path.exists():
                stem_part, ext_part = os.path.splitext(original_name)
                dest_path = target_images_dir / f"{stem_part}_{uuid.uuid4().hex[:6]}{ext_part}"

            try:
                shutil.move(str(src_path), str(dest_path))
            except Exception:
                # If move fails for any reason, leave the staged URL alone
                # so the original file is still served.
                continue

            new_rel = dest_path.relative_to(_media_root()).as_posix()
            new_url = f"{settings.MEDIA_URL}{new_rel}"
            text = text.replace(staged_url, new_url)
            moved.append((staged_url, new_url))

        rich_text_fields[field_name] = text
        summary[field_name] = (len(moved), [src for src, _ in moved])

    return summary


def delete_staging_folder(user_id, staging_id):
    """
    Remove a user's staging folder. Called after a Finding has been saved
    and all staged images moved into the permanent location. Silently
    succeeds if the folder does not exist.
    """
    folder = get_staging_dir(user_id, staging_id)
    if folder.exists():
        shutil.rmtree(folder, ignore_errors=True)


def cleanup_old_staging(max_age_days=7):
    """
    Remove any staging folders older than ``max_age_days``. Used by the
    ``cleanup_staged_images`` management command to prevent the staging
    area from growing unbounded when users abandon new-finding forms.
    """
    staging_root = _media_root() / STAGING_URL_PREFIX
    if not staging_root.exists():
        return 0

    import time
    now = time.time()
    cutoff = now - (max_age_days * 86400)
    removed = 0
    for user_dir in staging_root.iterdir():
        if not user_dir.is_dir():
            continue
        for sess_dir in user_dir.iterdir():
            if not sess_dir.is_dir():
                continue
            try:
                mtime = sess_dir.stat().st_mtime
            except OSError:
                continue
            if mtime < cutoff:
                shutil.rmtree(sess_dir, ignore_errors=True)
                removed += 1
    return removed
