"""Quick test of the rich text renderer."""
from core.utils.rich_text_render import render_rich_text

tests = [
    ("bold", "This is **bold** text"),
    ("italic", "This is *italic* text"),
    ("underline", "This is __underlined__ text"),
    ("unordered list", "- item 1\n- item 2\n- item 3"),
    ("ordered list", "1. first\n2. second\n3. third"),
    ("link", "Click [here](https://example.com) please"),
    (
        "combined",
        "This is **bold** and *italic* and __underlined__.\n\n"
        "- list item\n- another item\n\n"
        "1. ordered\n2. list\n\n"
        "And a [link](https://example.com).",
    ),
    ("empty None", None),
    ("empty string", ""),
    ("whitespace", "   "),
    ("XSS script", "<script>alert(1)</script>**safe**"),
    ("XSS javascript url", "[bad](javascript:alert(1))"),
    (
        "img preserved",
        'See <img src="/media/findings/test.png" alt="test" class="finding-image" style="display:block" /> below.',
    ),
]

for name, value in tests:
    print(f"=== {name} ===")
    print(" IN :", repr(value))
    print(" OUT:", render_rich_text(value))
    print()
