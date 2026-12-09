"""Validate the export modal renders with the right URLs."""
import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ssdlc_project.settings')
django.setup()

from django.template import Template, Context
from django.test import RequestFactory

rf = RequestFactory()
req = rf.get('/features/?type=release_priority&status=open')
ctx = Context({'request': req, 'paginator': type('P', (), {'count': 42, 'per_page': 20})()})

src = (
    "{% load custom_filters %}"
    "<a href=\"{% url 'web:feature-export-csv' %}?"
    "{% if request.GET.urlencode %}{% current_querystring 'page,scope' %}&{% endif %}"
    "scope=page\">PAGE</a>"
    "<a href=\"{% url 'web:feature-export-csv' %}?"
    "{% if request.GET.urlencode %}{% current_querystring 'page,scope' %}&{% endif %}"
    "scope=all\">ALL</a>"
)
out = Template(src).render(ctx)
print("WITH-FILTERS:", out)

# No filters at all
req2 = rf.get('/features/')
ctx2 = Context({'request': req2, 'paginator': type('P', (), {'count': 0, 'per_page': 20})()})
out2 = Template(src).render(ctx2)
print("NO-FILTERS:", out2)

# URL with a page param that should be dropped
req3 = rf.get('/features/?type=release_priority&page=2&scope=page')
ctx3 = Context({'request': req3, 'paginator': type('P', (), {'count': 42, 'per_page': 20})()})
out3 = Template(src).render(ctx3)
print("DROP-PAGE-AND-SCOPE:", out3)
