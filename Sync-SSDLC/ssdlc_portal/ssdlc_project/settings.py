"""
SSDLC Project Settings
Main Django configuration file
"""

import os
from pathlib import Path
from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
DEBUG = config('DEBUG', default=False, cast=bool)
SECRET_KEY = config(
    'SECRET_KEY',
    default='dev-only-insecure-key' if DEBUG else '',
)
if not SECRET_KEY or (not DEBUG and SECRET_KEY.startswith('django-insecure-')):
    raise ImproperlyConfigured('Set a production SECRET_KEY through the environment.')

ALLOWED_HOSTS = config(
    'ALLOWED_HOSTS',
    default='sd01.syncfusion.com,127.0.0.1,localhost',
    cast=Csv(),
)

DEFECTDOJO_BASE_URL = config('DEFECTDOJO_BASE_URL', default='https://sfdo.syncfusion.com/')
DEFECTDOJO_API_TOKEN = config('DEFECTDOJO_API_TOKEN', default='')

# Allow embedding pages in frames from the same origin (required for Unified Dashboard tabs)
X_FRAME_OPTIONS = 'SAMEORIGIN'

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True






# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party apps
    'rest_framework',
    'corsheaders',
    'simple_history',
    'guardian',
    'django_filters',
    'ckeditor',

    # Local apps
    'core',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'simple_history.middleware.HistoryRequestMiddleware',
]

ROOT_URLCONF = 'ssdlc_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'ssdlc_project.wsgi.application'


# Database configuration
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config('DB_NAME', default='ssdlc_portal' if DEBUG else ''),
        'USER': config('DB_USER', default='postgres' if DEBUG else ''),
        'PASSWORD': config('DB_PASSWORD', default=''),
        'HOST': config('DB_HOST', default='localhost' if DEBUG else ''),
        'PORT': config('DB_PORT', default='5432'),
        'CONN_MAX_AGE': 60,          # Keep DB connections alive for 60 s (persistent connection pooling)
        'CONN_HEALTH_CHECKS': True,  # Validate connections before reuse (Django 4.1+)
        'OPTIONS': {
            'connect_timeout': 10,   # Fail fast if DB is unreachable
            'sslmode': config('DB_SSLMODE', default='prefer' if DEBUG else 'require'),
        },
    }
}
if not DEBUG:
    missing_database_settings = [
        name
        for name in ('NAME', 'USER', 'PASSWORD', 'HOST')
        if not DATABASES['default'][name]
    ]
    if missing_database_settings:
        raise ImproperlyConfigured(
            'Production database settings are required: '
            + ', '.join(f'DB_{name}' for name in missing_database_settings)
        )

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'  # IST (UTC+5:30)
USE_I18N = True
USE_L10N = True
USE_TZ = True
DATETIME_FORMAT = '%d-%m-%Y %I:%M %p'
DATE_FORMAT = '%d-%m-%Y'

# Authentication
LOGIN_URL = 'web:login'
LOGIN_REDIRECT_URL = 'web:home'
LOGOUT_REDIRECT_URL = 'web:login'

# Static files (CSS, JavaScript, Images)
#
# Production cache-busting strategy (permanent fix for stale CSS/JS):
#   1. `ManifestStaticFilesStorage` is enabled below. When
#      `collectstatic` is run, every static file is copied to
#      `STATIC_ROOT` with a content hash appended to the filename
#      (e.g. `style.5e2b1c9a3b1f.css`). The original name is also
#      written to `staticfiles/staticfiles.json` so Django's `{% static %}`
#      tag can rewrite the URL to the hashed version automatically.
#      This means a file's URL changes whenever its content changes,
#      so browsers and CDNs MUST re-fetch the new version -- there is
#      no way to serve a stale file without a content match.
#   2. The `static_version` template tag (see
#      `core/templatetags/static_version.py`) appends a `?v=<mtime>`
#      query string for assets that are NOT yet hashed by
#      `ManifestStaticFilesStorage` (e.g. third-party assets served
#      via `{% load static %}` from `STATICFILES_DIRS` during dev).
#   3. `STATIC_VERSION` is a last-resort manual override. Bumping this
#      value (or setting the env var) busts every asset in one shot --
#      useful when nginx/Cloudflare is caching the manifest itself.
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]
STATIC_VERSION = config('STATIC_VERSION', default='')

# Use the manifest storage in production for automatic content-hashed
# filenames. In DEBUG we fall back to the regular storage so the dev
# server can pick up file edits without re-running `collectstatic`.
if not DEBUG:
    STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Image upload settings for Scan Reports feature
ALLOWED_IMAGE_EXTENSIONS = ['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg']
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10 MB - raise from default 2.5MB

# django-ckeditor configuration
# Used by Finding rich-text fields: issue_details, dev_team_justification,
# appsec_validation.
#
# NOTE: image upload routing is finding-scoped (uploads go to
#   media/findings/{feature_uuid}/{scan_report_uuid}/{finding_uuid}/images/),
# so the per-instance `filebrowserUploadUrl` is injected at editor-init time
# by static/js/ckeditor_integration.js (it fills in the finding UUID).
# The `uploadimage` plugin is enabled here so paste/drag-drop of images is
# handled; uploads are routed through the finding-scoped endpoint above.
CKEDITOR_CONFIGS = {
    'default': {
        'toolbar': 'full',
        'height': 300,
        'width': '100%',
        # Extra plugins bundled with django-ckeditor
        'extraPlugins': ','.join([
            'uploadimage',   # paste / drag-drop image directly into the editor
            'image2',        # enhanced image widget
            'codesnippet',   # syntax-highlighted code blocks
            'link',
        ]),
        # Allow <img src="/media/findings/..."> tags pasted back by our JS
        'allowedContent': True,
        'autoParagraph': False,
        'removeDialogTabs': 'image:advanced;link:target;link:advanced',
    },
}

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# REST Framework Configuration
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
}

# CORS Configuration

CORS_ALLOWED_ORIGINS = [
    "http://localhost:8000",
    "http://sd01.syncfusion.com",
    "https://sd01.syncfusion.com",
    "http://127.0.0.1:8000",
]




CSRF_TRUSTED_ORIGINS = config(
    'CSRF_TRUSTED_ORIGINS',
    default='https://sd01.syncfusion.com,http://127.0.0.1:8000',
    cast=Csv(),
)
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = config('SECURE_SSL_REDIRECT', default=not DEBUG, cast=bool)


# Microsoft Authentication Configuration
MICROSOFT_AUTH = {
    'CLIENT_ID': config('MICROSOFT_CLIENT_ID', default=''),
    'CLIENT_SECRET': config('MICROSOFT_CLIENT_SECRET', default=''),
    'AUTHORITY': config('MICROSOFT_AUTHORITY', default='https://login.microsoftonline.com/common'),
    'REDIRECT_URI': config('MICROSOFT_REDIRECT_URI', default='http://localhost:8000/auth/callback/'),
}

# BoldDesk Configuration
BOLDDESK_API_KEY = config('BOLDDESK_API_KEY', default='')
BOLDDESK_API_ENDPOINT = config('BOLDDESK_API_ENDPOINT', default='')
BOLDDESK_DOMAIN = config('BOLDDESK_DOMAIN', default='vapt.bolddesk.com')

# ADO Configuration
ADO_ORGANIZATION = config('ADO_ORGANIZATION', default='')
ADO_PROJECT = config('ADO_PROJECT', default='')
ADO_PAT = config('ADO_PAT', default='')

# Bridge to os.environ for parts of the app using os.getenv
if BOLDDESK_API_KEY:
    os.environ['BOLDDESK_API_KEY'] = BOLDDESK_API_KEY
if BOLDDESK_API_ENDPOINT:
    os.environ['BOLDDESK_API_ENDPOINT'] = BOLDDESK_API_ENDPOINT

# Microsoft Teams Workflow Webhook Configuration
# ---------------------------------------------------------------------------
# These settings drive the Adaptive-Card notifier implemented in
# ``core/services/teams_webhook.py``. The ``TEAMS_WEBHOOK_URL`` is the
# default incoming-webhook URL; per-event overrides
# (``TEAMS_WEBHOOK_URL_RELEASE_CREATED`` etc.) take precedence when set,
# so a deployment can route individual events to different Teams
# channels without changing code. See the docstring in
# ``teams_webhook.py`` for the full list of supported events and how to
# add new ones.
# ---------------------------------------------------------------------------
TEAMS_ENABLED = config('TEAMS_ENABLED', default=True, cast=bool)
TEAMS_WEBHOOK_URL = config('TEAMS_WEBHOOK_URL', default='')
TEAMS_WEBHOOK_URL_RELEASE_CREATED = config('TEAMS_WEBHOOK_URL_RELEASE_CREATED', default='')
TEAMS_WEBHOOK_URL_FEATURE_CREATED = config('TEAMS_WEBHOOK_URL_FEATURE_CREATED', default='')
TEAMS_WEBHOOK_URL_FEATURE_CLOSED = config('TEAMS_WEBHOOK_URL_FEATURE_CLOSED', default='')
TEAMS_TIMEOUT_SECONDS = config('TEAMS_TIMEOUT_SECONDS', default=10, cast=int)
TEAMS_BASE_URL = config('TEAMS_BASE_URL', default='')

# Authentication Backends
AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'guardian.backends.ObjectPermissionBackend',
]

# Logging Configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'file': {
            'class': 'logging.FileHandler',
            'filename': os.path.join(BASE_DIR, 'logs/debug.log'),
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console', 'file'],
        'level': 'INFO',
    },
}

# Ensure logs directory exists
os.makedirs(os.path.join(BASE_DIR, 'logs'), exist_ok=True)
