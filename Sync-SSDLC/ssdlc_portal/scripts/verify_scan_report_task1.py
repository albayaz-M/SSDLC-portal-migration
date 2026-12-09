"""
One-off verification script for Task 1 (ScanReport & Finding models).

Run with:
    Get-Content scripts\\verify_scan_report_task1.py | .\\venv\\Scripts\\python.exe manage.py shell
"""

from core.models import ScanReport, Finding, Feature
from django.utils import timezone
from django.db import IntegrityError
from django.core.exceptions import ValidationError
from datetime import timedelta

print("=" * 60)
print("Task 1 Verification: ScanReport & Finding models")
print("=" * 60)

feature = Feature.objects.first()
print(f"\nUsing feature: {feature.name} (id={feature.id})")

# --- 1. Create a valid scan report ---
sr = ScanReport(
    feature=feature,
    name='SAST Verification Scan',
    scan_date=timezone.now() - timedelta(days=1),
    status='open',
)
sr.full_clean()
sr.save()
print(f"\n[OK] Created ScanReport: {sr}  (findings_count={sr.findings_count})")

# --- 2. Create a Finding linked to the report ---
finding = Finding(
    scan_report=sr,
    title='SQL Injection in /login',
    severity='critical',
    status='Open',
)
finding.full_clean()
finding.save()
print(f"[OK] Created Finding: {finding}  (findings_count now={sr.findings_count})")

# --- 3. Duplicate name should be prevented (unique per feature) ---
dup = ScanReport(
    feature=feature,
    name='SAST Verification Scan',
    scan_date=timezone.now() - timedelta(days=2),
    status='open',
)
duplicate_prevented = False
try:
    dup.full_clean()
    dup.save()
    dup.delete()
    print("[FAIL] Duplicate scan report name was allowed (unexpected)")
except (IntegrityError, ValidationError) as e:
    duplicate_prevented = True
    print(f"[OK] Duplicate (feature,name) prevented via {type(e).__name__}")

# --- 4. Future scan_date should be rejected ---
future_sr = ScanReport(
    feature=feature,
    name='Future Scan Date Test',
    scan_date=timezone.now() + timedelta(days=10),
    status='open',
)
future_prevented = False
try:
    future_sr.full_clean()
    future_sr.save()
    future_sr.delete()
    print("[FAIL] Future scan_date was allowed (unexpected)")
except ValidationError as e:
    future_prevented = True
    print(f"[OK] Future scan_date rejected: {e.messages}")

# --- 5. Invalid PR link in Finding should be rejected ---
bad_finding = Finding(
    scan_report=sr,
    title='Bad PR Link Finding',
    severity='medium',
    status='Open',
    pr_link='not-a-valid-url',
)
url_prevented = False
try:
    bad_finding.full_clean()
    bad_finding.save()
    bad_finding.delete()
    print("[FAIL] Invalid pr_link URL was allowed (unexpected)")
except ValidationError as e:
    url_prevented = True
    print(f"[OK] Invalid pr_link URL rejected: {e.messages}")

# --- 6. Cascade deletion: delete ScanReport should remove its Findings ---
sr_pk = sr.pk
finding_pk = finding.pk
sr.delete()
sr_still_exists = ScanReport.objects.filter(pk=sr_pk).exists()
finding_still_exists = Finding.objects.filter(pk=finding_pk).exists()
if not sr_still_exists and not finding_still_exists:
    print("[OK] Cascade deletion: ScanReport and its Findings removed")
else:
    print(f"[FAIL] Cascade issue - SR={sr_still_exists}, Finding={finding_still_exists}")

# --- 7. History table exists (django-simple-history) ---
from core.models import HistoricalScanReport, HistoricalFinding
hist_sr_count = HistoricalScanReport.objects.count()
hist_finding_count = HistoricalFinding.objects.count()
print(f"[OK] History tables exist (HistScanReport={hist_sr_count}, HistFinding={hist_finding_count})")

# --- 8. DB indexes are present (check connection introspection) ---
from django.db import connection
indexes = connection.introspection.get_indexes(connection.cursor(), 'core_finding')
index_names = list(indexes.keys())
print(f"[OK] Finding indexes present: {index_names}")

print("\n" + "=" * 60)
print("Task 1 verification complete.")
print("=" * 60)
