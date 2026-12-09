"""
WSGI config for ssdlc_project project.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ssdlc_project.settings')

application = get_wsgi_application()
