"""Quick smoke-test for the static_version template tag."""
import os
import django
os.environ["DJANGO_SETTINGS_MODULE"] = "ssdlc_project.settings"
django.setup()

from django.template import Context, Template

tpl = Template(
    "{% load static %}{% load static_version %}"
    "<link rel='stylesheet' href='{% static 'css/style.css' %}{% static_version 'css/style.css' %}'>"
    "<script src='{% static 'js/rich_text_editor.js' %}{% static_version 'js/rich_text_editor.js' %}'></script>"
    "<script src='{% static 'js/main.js' %}{% static_version 'js/main.js' %}'></script>"
    "<link rel='stylesheet' href='{% static 'css/scan_reports.css' %}{% static_version 'css/scan_reports.css' %}'>"
)

print(tpl.render(Context({})))
