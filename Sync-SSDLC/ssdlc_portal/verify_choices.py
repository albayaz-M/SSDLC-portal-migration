"""Quick smoke test for the new VULNERABILITY_TYPE_CHOICES additions."""
import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ssdlc_project.settings')
django.setup()

from core.models import Finding, VULNERABILITY_TYPE_CHOICES

codes = [c for c, _ in VULNERABILITY_TYPE_CHOICES]
print('Total choices:', len(codes))

# Verify the four user-mentioned values are now present
for val in [
    'Remote Code Execution (RCE)',
    'Cross-Site Request Forgery (CSRF)',
    'Denial of Service (DoS)',
    'Cross-Site Scripting (Stored, Reflected, DOM)',
    'Server-Side Request Forgery (SSRF)',
    'SQL Injection',
    'BOLA (Broken Object Level Authorization)',
]:
    ok = val in codes
    print('  ', val, '->', 'OK' if ok else 'MISSING')

# Verify the alias map keys we use in the template all match a real option
import re
with open('templates/scan_reports/finding_form.html', 'r', encoding='utf-8') as f:
    html = f.read()

# Extract keys from vulnAliasMap = { ... }
m = re.search(r'vulnAliasMap\s*=\s*\{(.*?)\};', html, re.DOTALL)
if not m:
    print('Could not find vulnAliasMap in template')
else:
    block = m.group(1)
    keys = re.findall(r"'([^']+)'\s*:", block)
    codes_lower = {c.lower() for c in codes}
    missing = [k for k in keys if k not in codes_lower]
    print('Alias map keys that do NOT match any real option:')
    for k in missing:
        print('  MISSING:', repr(k))
    if not missing:
        print('  All alias map keys match a real option.')

# Verify the form clean accepts the new values
from core.forms import FindingForm
form = FindingForm(data={
    'title': 'Sample finding',
    'vulnerability_type': 'Remote Code Execution (RCE)',
    'severity': 'medium',
    'status': 'Open',
    'issue_details': '',
    'dev_team_justification': '',
    'appsec_validation': '',
})
form.is_valid()  # we don't expect scan_report to be set, but clean_vulnerability_type must accept
print('  Form clean_vulnerability_type for RCE -> OK' if 'vulnerability_type' not in form.errors or not form.errors.get('vulnerability_type') else '  Form FAILED: ' + str(form.errors.get('vulnerability_type')))
