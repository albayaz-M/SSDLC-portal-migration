"""Smoke test: verify the feature-level findings aggregation works on real data."""
import os
import sys

# Make sure the project root (where manage.py lives) is on sys.path so
# ``import ssdlc_project.settings`` resolves when this script is run
# from the scripts/ folder.
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ssdlc_project.settings')

import django  # noqa: E402
django.setup()

from core.models import Feature, Review, SDLCPhase  # noqa: E402
from django.db.models import Sum, Count  # noqa: E402

features = Feature.objects.all()[:5]
for f in features:
    reviews = Review.objects.filter(feature=f)
    agg = reviews.aggregate(
        total_suspected=Sum('suspected_threats'),
        total_tested=Sum('tested_threats'),
        total_findings=Sum('findings_count'),
        total_critical=Sum('finding_critical'),
        total_high=Sum('finding_high'),
        total_medium=Sum('finding_medium'),
        total_low=Sum('finding_low'),
        total_info=Sum('finding_info'),
    )
    sus = agg['total_suspected'] or 0
    tst = agg['total_tested'] or 0
    fns = agg['total_findings'] or 0
    crt = agg['total_critical'] or 0
    hi = agg['total_high'] or 0
    me = agg['total_medium'] or 0
    lo = agg['total_low'] or 0
    inf = agg['total_info'] or 0
    print('Feature:', f.name, '| reviews:', reviews.count())
    print('  Suspected:', sus, '| Tested:', tst, '| Findings:', fns)
    print('  Critical:', crt, 'High:', hi, 'Med:', me, 'Low:', lo, 'Info:', inf)
    phase_breakdown = reviews.values('sdlc_phase__name').annotate(
        c=Count('id'),
        t=Sum('tested_threats'),
        f=Sum('findings_count'),
    )
    for row in phase_breakdown:
        print('  Phase', row['sdlc_phase__name'], ':', row['c'], 'reviews, tested=', row['t'] or 0, ', findings=', row['f'] or 0)

print()
print('All SDLC phases currently in DB:')
for p in SDLCPhase.objects.all().order_by('order_index'):
    print('  -', repr(p.name))
