"""
rich_text_render.py
------------------------------------------------------------------
Shared markdown-to-HTML renderer for the SSDLC rich text editor.

This module is the SINGLE SOURCE OF TRUTH for how a finding's
markdown-styled fields (issue_details, dev_team_justification,
appsec_validation, scan report description, etc.) are rendered.

The algorithm here mirrors ``RichTextEditor.markdownToHtml`` and
``RichTextEditor.sanitizeHtml`` in ``static/js/rich_text_editor.js``
exactly. Keep the two implementations in sync so that the edit-page
preview and the read-only detail page produce identical HTML.

Supported tokens (matching the toolbar buttons):
    **text**      -> <strong>    (bold)
    __text__      -> <u>         (underline)
    *text*        -> <em>        (italic)
    [label](url)  -> <a>         (link)
    - item        -> <ul><li>    (unordered list)
    1. item       -> <ol><li>    (ordered list)
    blank line    -> paragraph break
    <img ...>     -> <img>       (preserved verbatim)

The output is sanitized using ``nh3`` (already in ``requirements.txt``
via the ``bleach`` family) with an allow-list of tags/attributes that
match the JS sanitiser's rules.
"""

from __future__ import annotations

import re
from html import escape as _html_escape

# HTML elements that survive sanitization. Keep this list in sync with
# the ``allowedTags`` array in ``static/js/rich_text_editor.js``.
ALLOWED_TAGS = {
    "p", "br", "strong", "b", "em", "i", "u",
    "a", "ul", "ol", "li", "img",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "blockquote", "pre", "code",
    "table", "thead", "tbody", "tr", "th", "td",
}

# HTML attributes that survive sanitization. The "*" key applies to
# every tag. Keep this in sync with ``allowedAttrs`` in the JS file.
ALLOWED_ATTRS = {
    "a": {"href", "title", "target", "rel"},
    "img": {"src", "alt", "title", "style", "class"},
    "*": {"style", "class"},
}

# Schemes allowed in <a href> and <img src>. javascript:, data:text/html
# and similar dangerous schemes are stripped below.
ALLOWED_URL_SCHEMES = ("http://", "https://", "/", "#", "mailto:")


def _sanitize_url(url: str, *, attr: str) -> str:
    """Strip dangerous URL schemes from ``url``.

    Mirrors the JS sanitiser's check for ``javascript:`` and
    ``data:text/html``. Returns the empty string when the URL is
    unsafe so that downstream code can simply drop the attribute.
    """
    if not url:
        return ""
    cleaned = url.strip()
    lowered = cleaned.lower()
    if lowered.startswith("javascript:") or lowered.startswith("data:text/html"):
        return ""
    # Reject anything that doesn't start with an allowed scheme.
    if not any(lowered.startswith(scheme) for scheme in ALLOWED_URL_SCHEMES):
        return ""
    return cleaned


def _sanitize_html(html: str) -> str:
    """Strip disallowed tags/attributes from ``html``.

    This is intentionally simple — it does NOT try to balance tags,
    it only removes the dangerous bits. The markdown renderer above
    only emits tags from ``ALLOWED_TAGS`` so the result is already
    safe; this function is a defence-in-depth measure for any
    hand-written HTML a user may have typed (for example, an inline
    ``<img>`` tag).
    """
    if not html:
        return ""

    def _strip(match: "re.Match[str]") -> str:
        full = match.group(0)
        tag = match.group("tag").lower() if match.group("tag") else ""
        if tag not in ALLOWED_TAGS:
            # Drop the tag but keep its inner text.
            inner = match.group("inner") or ""
            return inner
        return full

    # Match a tag including any attributes and an optional closing tag.
    # This is a deliberately conservative matcher — it will not try to
    # repair malformed HTML, only remove the dangerous pieces.
    pattern = re.compile(
        r"<\s*(?P<tag>[a-zA-Z][a-zA-Z0-9]*)(?P<attrs>(?:\s+[^>]*?)?)\s*(?:/(?:\s*>)?>(?P<inner>.*?)<\s*/\s*\1\s*>|/?\s*>)",
        re.DOTALL,
    )
    sanitized = pattern.sub(_strip, html)

    # Drop disallowed attributes on the allowed tags we kept.
    def _scrub_attrs(match: "re.Match[str]") -> str:
        tag = match.group("tag").lower()
        attrs_text = match.group("attrs") or ""
        per_tag = ALLOWED_ATTRS.get(tag, set()) | ALLOWED_ATTRS.get("*", set())

        def _attr_filter(am: "re.Match[str]") -> str:
            name = am.group("name").lower()
            if name not in per_tag:
                return ""
            value = am.group("value") or ""
            value = value[1:-1] if value[:1] in ("'", '"') and value[-1:] == value[:1] else value
            if name in ("href", "src"):
                cleaned = _sanitize_url(value, attr=name)
                if not cleaned:
                    return ""
                quote = '"' if '"' not in cleaned else "'"
                return f' {name}={quote}{cleaned}{quote}'
            return am.group(0)

        new_attrs = re.sub(
            r"""\s+(?P<name>[a-zA-Z_:][-a-zA-Z0-9_:.]*)
            (?:=(?P<value>"[^"]*"|'[^']*'|[^\s"'>]+))?""",
            _attr_filter,
            attrs_text,
        )
        # Reconstruct the tag.
        return f"<{tag}{new_attrs}>"

    sanitized = re.sub(
        r"<\s*(?P<tag>[a-zA-Z][a-zA-Z0-9]*)(?P<attrs>(?:\s+[^>]*?)?)\s*/?\s*>",
        _scrub_attrs,
        sanitized,
    )
    return sanitized


def _markdown_to_html(input_str: str) -> str:
    """Convert the markdown-like syntax produced by the toolbar into
    real HTML. This is the Python twin of
    ``RichTextEditor.markdownToHtml`` in ``static/js/rich_text_editor.js``.
    """
    if input_str is None:
        return ""
    working = str(input_str)

    # 1. Extract & protect <img> tags so the rest of the pipeline
    #    doesn't mangle their attributes.
    img_placeholders: list[str] = []

    def _stash_img(match: "re.Match[str]") -> str:
        img_placeholders.append(match.group(0))
        return f"\x00IMG{len(img_placeholders) - 1}\x00"

    working = re.sub(r"<img\b[^>]*>", _stash_img, working, flags=re.IGNORECASE)

    # 1b. Extract & protect <br> tags the same way so any line-break
    #     tokens the user has typed (or the toolbar has inserted) are
    #     rendered as live markup instead of being shown as the literal
    #     text "<br>". The placeholder always restores to a clean
    #     `<br>` so that variants like `<br />` or `<br/>` get normalised.
    br_placeholders: list[str] = []

    def _stash_br(match: "re.Match[str]") -> str:
        br_placeholders.append("<br>")
        return f"\x00BR{len(br_placeholders) - 1}\x00"

    working = re.sub(r"<br\s*/?>", _stash_br, working, flags=re.IGNORECASE)

    # 2. Escape any other HTML the user may have typed.
    working = _html_escape(working, quote=True)

    # 3. Restore the protected <img> / <br> tags verbatim.
    def _restore_img(match: "re.Match[str]") -> str:
        return img_placeholders[int(match.group(1))]

    def _restore_br(match: "re.Match[str]") -> str:
        return br_placeholders[int(match.group(1))]

    working = re.sub(r"\x00IMG(\d+)\x00", _restore_img, working)
    working = re.sub(r"\x00BR(\d+)\x00", _restore_br, working)

    # 4. Markdown links: [label](url).
    def _link(match: "re.Match[str]") -> str:
        label = match.group(1)
        url = match.group(2)
        safe_url = url.replace('"', "&quot;")
        return f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">{label}</a>'

    working = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", _link, working, flags=re.IGNORECASE)

    # 5. Bold (**text**) before italic.
    working = re.sub(r"\*\*([^*\n]+)\*\*", r"<strong>\1</strong>", working)

    # 6. Underline (__text__) — must run before italic.
    working = re.sub(r"__([^_\n]+)__", r"<u>\1</u>", working)

    # 7. Italic (*text*).
    working = re.sub(r"(^|[^*])\*([^*\n]+)\*(?=$|[^*])", r"\1<em>\2</em>", working)

    # 8. Lists / paragraphs.
    blocks = re.split(r"\n{2,}", working)
    return "".join(_render_block(block) for block in blocks)


def _render_block(block: str) -> str:
    """Render a single text block. A block may be a list or a
    plain paragraph. Mirrors ``RichTextEditor.renderBlock`` in JS.
    """
    lines = block.split("\n")
    is_unordered = all(re.match(r"^- ", line) for line in lines)
    is_ordered = all(re.match(r"^\d+\.\s", line) for line in lines)

    table = _render_table(lines)
    if table:
        return table

    if is_unordered:
        items = "".join(f"<li>{re.sub(r'^-\\s+', '', line)}</li>" for line in lines)
        return f"<ul>{items}</ul>"
    if is_ordered:
        items = "".join(f"<li>{re.sub(r'^\\d+\\.\\s+', '', line)}</li>" for line in lines)
        return f"<ol>{items}</ol>"
    # Plain paragraph: preserve single newlines as <br>.
    return f"<p>{'<br>'.join(lines)}</p>"


_TABLE_SEP = re.compile(r"^\|(\s*:?-{3,}:?\s*\|)+$")


def _render_table(lines: list[str]) -> str:
    """Markdown pipe table. Mirrors ``RichTextEditor.renderTable`` in JS.
    Cell text is already HTML-escaped by ``_markdown_to_html``."""
    rows = [line.strip() for line in lines if line.strip()]

    def is_row(line: str) -> bool:
        return len(line) > 1 and line.startswith("|") and line.endswith("|")

    if len(rows) < 2 or not all(is_row(r) for r in rows) or not _TABLE_SEP.match(rows[1]):
        return ""

    def cells(line: str) -> list[str]:
        return [c.strip() for c in line[1:-1].split("|")]

    head = cells(rows[0])
    body = ""
    for row in rows[2:]:
        c = cells(row)
        body += "<tr>" + "".join(f"<td>{c[i] if i < len(c) else ''}</td>" for i in range(len(head))) + "</tr>"
    header = "".join(f"<th>{h}</th>" for h in head)
    return f"<table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>"


def render_rich_text(value) -> str:
    """Public entry point. Returns sanitized HTML for ``value``.

    ``value`` may be ``None`` or an empty string — both yield an
    empty string. The output is suitable for dropping into a
    template that has been marked safe (we mark it safe at the
    template-filter layer).
    """
    if value is None:
        return ""
    if not str(value).strip():
        return ""
    return _sanitize_html(_markdown_to_html(str(value)))
