"""
Custom template filters for SSDLC Portal
"""

from django import template
from django.utils.safestring import mark_safe

from core.utils.rich_text_render import render_rich_text as _render_rich_text

register = template.Library()


@register.filter
def get_item(dictionary, key):
    """Get item from dictionary by key"""
    if dictionary is None:
        return None
    return dictionary.get(key)


@register.filter
def calc_percentage(value, total):
    """Calculate percentage of value from total"""
    if total == 0:
        return 0
    return int((value / total) * 100)


@register.filter
def confidence_percent(value):
    """
    Convert a 0-1 confidence float (as stored on
    ``Finding.confidence``) into a 0-100 integer percentage so it can
    drive a Bootstrap progress bar's ``width`` and label.

    Returns ``None`` when the input is ``None`` so the template's own
    ``is not None`` check stays the single source of truth.
    """
    if value is None:
        return None
    try:
        pct = float(value) * 100
    except (TypeError, ValueError):
        return None
    # Clamp to [0, 100] in case a future import feeds us a value
    # outside the model validator's range.
    if pct < 0:
        return 0
    if pct > 100:
        return 100
    return int(round(pct))


@register.filter
def split(value, arg):
    """Split string by delimiter"""
    if value is None:
        return []
    return value.split(arg)


@register.filter
def strip(value):
    """Strip whitespace from string"""
    if value is None:
        return ''
    return str(value).strip()


@register.filter
def format_time(hours):
    """
    Format hours as either 'X.X hrs' (if <= 8) or 'X.X days' (if > 8).
    1 day = 8 hours.
    """
    try:
        hours = float(hours)
    except (TypeError, ValueError):
        return "N/A"
    if hours <= 8:
        return f"{hours:.1f} hrs"
    days = hours / 8
    return f"{days:.1f} days"


@register.filter
def status_class(status):
    """Return Bootstrap badge class based on status"""
    status = str(status).lower()
    mapping = {
        'open': 'secondary',
        'started': 'primary',
        'in_progress': 'info',
        'review': 'warning',
        'approved': 'success',
        'declined': 'danger',
        'closed': 'dark',
        'on hold': 'secondary',
        'released': 'success',
        'pending': 'warning',
        'draft': 'light'
    }
    return mapping.get(status, 'secondary')


@register.filter
def is_team_lead_or_admin(user):
    """
    Check if user is a team lead or admin (including superusers)
    """
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    
    # Check UserProfile role
    try:
        profile = user.profile
        return profile.role in ['admin', 'team_lead']
    except Exception:
        return False


@register.filter
def render_rich_text(value):
    """
    Render a markdown-styled rich text field as sanitized HTML.

    This filter uses the exact same conversion algorithm as the
    JavaScript preview in ``static/js/rich_text_editor.js`` (see
    ``core/utils/rich_text_render.py`` for the shared spec), so the
    read-only detail page renders identically to the edit page's
    preview.

    Usage:
        {{ finding.issue_details|render_rich_text }}

    The output is marked safe because the underlying ``render_rich_text``
    function sanitizes the HTML through an allow-list (see
    ``core.utils.rich_text_render._sanitize_html``).
    """
    return mark_safe(_render_rich_text(value))


@register.filter
def display_type_of_change(value):
    """
    Resolve a BoldDesk ``cf_type_of_change`` numeric id (e.g. ``'79'``)
    to its human-friendly label (e.g. ``"Code Changes"``).

    Returns the original value unchanged when no mapping is found so
    the template can still render unknown ids without raising.
    """
    if value is None:
        return ''
    from core.models import FEATURE_TYPE_OF_CHANGE_CHOICES
    code = str(value).strip()
    for cid, label in FEATURE_TYPE_OF_CHANGE_CHOICES:
        if cid == code:
            return label
    return code


@register.simple_tag(takes_context=True)
def page_link(context, page_number):
    """
    Render an ``?page=N&...`` querystring that preserves every
    current GET parameter except ``page``. Used by the list-page
    pagination so the filter selection survives across page changes.

    Usage::

        <a href="{% page_link page_obj.next_page_number %}">Next</a>

    The result already includes the leading ``?`` (e.g.
    ``"?status=open&page=2"``), so it can be dropped into an ``href``
    directly. When no parameters remain, an empty string is returned
    and the template should fall back to ``?page=N`` (handled by the
    template's default text).
    """
    request = context.get('request')
    if request is None:
        return f'?page={page_number}'

    # urlencode handles all the URL-encoding for us; we strip the
    # ``page`` key first so the new value replaces the old one cleanly.
    params = request.GET.copy()
    params['page'] = str(page_number)
    # Drop any explicitly-empty values to keep the URL clean.
    cleaned = {k: v for k, v in params.lists() if any(val != '' for val in v)}
    from urllib.parse import urlencode
    return '?' + urlencode(cleaned, doseq=True) if cleaned else f'?page={page_number}'


@register.simple_tag(takes_context=True)
def current_querystring(context, exclude_keys=None):
    """
    Render the current querystring minus the given keys (comma-separated
    string or iterable of strings). Returns a leading-``?`` string or
    an empty string when no parameters remain.

    Used by export buttons that need to forward the active filter
    selection to the export endpoint, e.g.::

        <a href="{% url 'web:feature-export-csv' %}?{% current_querystring 'page' %}&scope=all">
    """
    request = context.get('request')
    if request is None:
        return ''

    if exclude_keys is None:
        drop = set()
    elif isinstance(exclude_keys, str):
        drop = {k.strip() for k in exclude_keys.split(',') if k.strip()}
    else:
        drop = {str(k) for k in exclude_keys if k}

    from urllib.parse import urlencode
    cleaned = {}
    for k, v in request.GET.lists():
        if k in drop:
            continue
        non_empty = [val for val in v if val != '']
        if non_empty:
            cleaned[k] = non_empty
    if not cleaned:
        return ''
    return urlencode(cleaned, doseq=True)
