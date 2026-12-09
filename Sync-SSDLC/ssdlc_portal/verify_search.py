"""Simulate the Tom Select alias-haystack search."""
import re
import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ssdlc_project.settings')
django.setup()

from core.models import Finding, VULNERABILITY_TYPE_CHOICES

# Extract the alias map from the template
with open('templates/scan_reports/finding_form.html', 'r', encoding='utf-8') as f:
    html = f.read()
m = re.search(r'vulnAliasMap\s*=\s*\{(.*?)\};', html, re.DOTALL)
block = m.group(1)
# Each line is:  'key': 'alias1 alias2 ...',
vuln_alias_map = {}
for line in block.splitlines():
    line = line.strip().rstrip(',')
    km = re.match(r"'([^']+)'\s*:\s*'([^']*)'", line)
    if km:
        vuln_alias_map[km.group(1)] = km.group(2)

print('Alias map size:', len(vuln_alias_map))
print()

def get_haystack(text):
    text_low = (text or '').lower().strip()
    aliases = ''
    for k, v in vuln_alias_map.items():
        if text_low.find(k) != -1:
            aliases += ' ' + v
    return (text_low + ' ' + aliases).strip()

def search(query):
    q = (query or '').lower().strip()
    import re as _re
    results = []
    for code, _ in VULNERABILITY_TYPE_CHOICES:
        haystack = get_haystack(code)
        if not q:
            results.append(code)
            continue
        # Whole-word match first
        try:
            word_re = _re.compile(r'\b' + _re.escape(q) + r'\b')
            if word_re.search(haystack):
                results.append(code)
                continue
        except Exception:
            pass
        # Fallback to substring
        if haystack.find(q) != -1:
            results.append(code)
    return results

# Run the user-mentioned queries
for q in ['xss', 'csrf', 'rce', 'dos', 'sqli', 'ssrf', 'xxe', 'bola', 'idor', 'injection']:
    matches = search(q)
    print(f'  search {q!r:8} -> {len(matches)} match(es): {matches}')
