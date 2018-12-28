"""
Base settings to build other settings files upon.
"""

import environ
import redis

ROOT_DIR = (
    environ.Path(__file__) - 3
)  # (atrade_backend/config/settings/base.py - 3 = atrade_backend/)
APPS_DIR = ROOT_DIR.path("atrade_backend")

env = environ.Env()

READ_DOT_ENV_FILE = env.bool("DJANGO_READ_DOT_ENV_FILE", default=True)
if READ_DOT_ENV_FILE:
    # OS environment variables take precedence over variables from .env
    env.read_env(str(ROOT_DIR.path(".env")))

# GENERAL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#debug
DEBUG = env.bool("DJANGO_DEBUG", False)
# Local time zone. Choices are
# http://en.wikipedia.org/wiki/List_of_tz_zones_by_name
# though not all of them may be available with every OS.
# In Windows, this must be set to your system time zone.
TIME_ZONE = "Africa/Johannesburg"
# https://docs.djangoproject.com/en/dev/ref/settings/#language-code
LANGUAGE_CODE = "en-za"
# https://docs.djangoproject.com/en/dev/ref/settings/#site-id
SITE_ID = 1
# https://docs.djangoproject.com/en/dev/ref/settings/#use-i18n
USE_I18N = True
# https://docs.djangoproject.com/en/dev/ref/settings/#use-l10n
USE_L10N = True
# https://docs.djangoproject.com/en/dev/ref/settings/#use-tz
USE_TZ = True

# DATABASES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#databases
# Use pgbouncer for connection pools - https://pgbouncer.github.io/usage.html
# DATABASES = {"default": env.db("DATABASE_URL", default="postgres:///atrade_backend")}
DATABASES = {
    "default": {
        "NAME": "atrade_backend",
        "USER": "postgres",
        "PASSWORD": "P05tgr35",
        "HOST": "localhost",
        "PORT": "6432"
    }
}
DATABASES["default"]["ATOMIC_REQUESTS"] = True
# https://django-tenants.readthedocs.io/en/latest/install.html#basic-settings
DATABASES["default"]["ENGINE"] = "django_tenants.postgresql_backend"

DATABASES["default"]["CONN_MAX_AGE"] = env.int("CONN_MAX_AGE", default=None)  # noqa F405

# https://django-tenants.readthedocs.io/en/latest/install.html#basic-settings
DATABASE_ROUTERS = ("django_tenants.routers.TenantSyncRouter",)

# SECURITY
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#session-cookie-httponly
SESSION_COOKIE_HTTPONLY = True
# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-cookie-httponly
CSRF_COOKIE_HTTPONLY = True
# https://docs.djangoproject.com/en/dev/ref/settings/#secure-browser-xss-filter
SECURE_BROWSER_XSS_FILTER = True
# https://docs.djangoproject.com/en/dev/ref/settings/#x-frame-options
X_FRAME_OPTIONS = "DENY"

# CACHALOT
# ------------------------------------------------------------------------------
# https://django-cachalot.readthedocs.io/en/latest/quickstart.html#cachalot-databases
CACHALOT_DATABASES = ["default"]
# https://django-cachalot.readthedocs.io/en/latest/quickstart.html#cachalot-table-keygen
CACHALOT_TABLE_KEYGEN = "cachalot.utils.get_multi_tenant_table_cache_key"
# https://django-cachalot.readthedocs.io/en/latest/quickstart.html#cachalot-uncachable-tables
CACHALOT_UNCACHABLE_TABLES = frozenset(("django_migrations", "django_apscheduler_djangojob"))

# CACHES
# ------------------------------------------------------------------------------
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": env("REDIS_URL"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            # Mimicing memcache behavior.
            # http://niwinz.github.io/django-redis/latest/#_memcached_exceptions_behavior
            "IGNORE_EXCEPTIONS": True,
        },
        # https://django-tenants.readthedocs.io/en/latest/install.html#caching
        "KEY_FUNCTION": "cachalot.cache.make_key",
        "REVERSE_KEY_FUNCTION": "cachalot.cache.reverse_key",
    }
}

# REDIS
# ------------------------------------------------------------------------------
# https://github.com/andymccurdy/redis-py
REDIS_URL = env("REDIS_URL")

# URLS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#root-urlconf
ROOT_URLCONF = "config.urls"
# https://docs.djangoproject.com/en/dev/ref/settings/#wsgi-application
WSGI_APPLICATION = "config.wsgi.application"

# APPS
# ------------------------------------------------------------------------------
# https://django-tenants.readthedocs.io/en/latest/install.html#configure-tenant-and-shared-applications
SHARED_APPS = (
    "django_dramatiq",
    "django_tenants",  # Mandatory
    "atrade_backend.brokers",  # The app that the tenant model resides in
    # Django apps
    # -------------------------------------------------------------------------
    # https://github.com/Corvia/django-tenant-users#basic-settings
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.sites",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",  # Handy template tags
    "dal",  # This, and the below dal_select2, needs to appear before django.contrib.admin
    "dal_select2",  # See: https://django-autocomplete-light.readthedocs.io/en/master/install.html#configuration
    "django.contrib.admin",
    # 3rd party apps
    # -------------------------------------------------------------------------
    "crispy_forms",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "rest_framework",
    "django_countries",
    "phonenumber_field",
    "django_tables2",
    "admin_honeypot",
    "django_comments",
    "explorer",
    "chartjs",
    "django_apscheduler",
    "django_filters",
    "cachalot",
    # Local apps
    # -------------------------------------------------------------------------
    "atrade_backend.taskapp",
    "atrade_backend.core",
    "atrade_backend.zanibal",
    "atrade_backend.dashboards",
    "atrade_backend.clickatell",
    "atrade_backend.users",
    "atrade_backend.clients",
    "atrade_backend.comments",
    "atrade_backend.registry",
    "atrade_backend.market",
)

TENANT_APPS = (
    # Django apps
    # -------------------------------------------------------------------------
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.sites",
    "django.contrib.admin",
    # 3rd party apps
    # -------------------------------------------------------------------------
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "admin_honeypot",
    "django_comments",
    "explorer",
    # Local apps
    # -------------------------------------------------------------------------
    "atrade_backend.users",
    "atrade_backend.clients",
    "atrade_backend.comments",
    "atrade_backend.registry",
)
# https://docs.djangoproject.com/en/dev/ref/settings/#installed-apps
INSTALLED_APPS = list(SHARED_APPS) + [
    app for app in TENANT_APPS if app not in SHARED_APPS
]

TENANT_MODEL = "brokers.Broker"
TENANT_DOMAIN_MODEL = "brokers.Domain"

# https://django-contrib-comments.readthedocs.io/en/latest/custom.html#customizing-the-comments-framework
COMMENTS_APP = "atrade_backend.comments"

# MIGRATIONS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#migration-modules
MIGRATION_MODULES = {"sites": "atrade_backend.contrib.sites.migrations"}

# AUTHENTICATION
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#authentication-backends
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
# https://docs.djangoproject.com/en/dev/ref/settings/#auth-user-model
AUTH_USER_MODEL = "users.User"
# https://docs.djangoproject.com/en/dev/ref/settings/#login-redirect-url
LOGIN_REDIRECT_URL = "users:redirect"
# https://docs.djangoproject.com/en/dev/ref/settings/#login-url
LOGIN_URL = "account_login"

# PASSWORDS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#password-hashers
PASSWORD_HASHERS = [
    # https://docs.djangoproject.com/en/dev/topics/auth/passwords/#using-argon2-with-django
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.BCryptPasswordHasher",
]
# https://docs.djangoproject.com/en/dev/ref/settings/#auth-password-validators
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# MIDDLEWARE
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#middleware
MIDDLEWARE = [
    "django_tenants.middleware.main.TenantMainMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "sundial.middleware.TimezoneMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_currentuser.middleware.ThreadLocalUserMiddleware",
]

# STATIC
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#static-root
# https://django-tenants.readthedocs.io/en/latest/static.html#static-files-aware-tenant
STATIC_ROOT = str(ROOT_DIR("staticfiles"))
# https://docs.djangoproject.com/en/dev/ref/settings/#static-url
STATIC_URL = "/static/"
# https://docs.djangoproject.com/en/dev/ref/contrib/staticfiles/#std:setting-STATICFILES_DIRS
STATICFILES_DIRS = [str(APPS_DIR.path("static"))]

MULTITENANT_STATICFILES_DIRS = [
    str(APPS_DIR.path("tenants/%s/static")),
]

# https://docs.djangoproject.com/en/dev/ref/contrib/staticfiles/#staticfiles-finders
STATICFILES_FINDERS = [
    # https://django-tenants.readthedocs.io/en/latest/static.html#static-files-finders-aware-tenant
    "django_tenants.staticfiles.finders.TenantFileSystemFinder",  # Must be first
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]
STATICFILES_STORAGE = "django_tenants.staticfiles.storage.TenantStaticFilesStorage"
DEFAULT_FILE_STORAGE = "django_tenants.files.storage.TenantFileSystemStorage"

# MEDIA
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#media-root
# https://django-tenants.readthedocs.io/en/latest/static.html#media-files-aware-tenant
MEDIA_ROOT = str(APPS_DIR("media"))
# https://docs.djangoproject.com/en/dev/ref/settings/#media-url
MEDIA_URL = "/media/"

# TEMPLATES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#templates
TEMPLATES = [
    {
        # https://docs.djangoproject.com/en/dev/ref/settings/#std:setting-TEMPLATES-BACKEND
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # https://docs.djangoproject.com/en/dev/ref/settings/#template-dirs
        "DIRS": [str(APPS_DIR.path("templates"))],
        "OPTIONS": {
            # https://docs.djangoproject.com/en/dev/ref/settings/#template-debug
            "debug": DEBUG,
            # https://docs.djangoproject.com/en/dev/ref/settings/#template-loaders
            # https://docs.djangoproject.com/en/dev/ref/templates/api/#loader-types
            # https://django-tenants.readthedocs.io/en/latest/templates.html?highlight=templates#multitenant-aware-filesystem-template-loader
            "loaders": [
                "django_tenants.template.loaders.filesystem.Loader",
                "django.template.loaders.filesystem.Loader",
                "django.template.loaders.app_directories.Loader",
            ],
            # https://docs.djangoproject.com/en/dev/ref/settings/#template-context-processors
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.template.context_processors.i18n",
                "django.template.context_processors.media",
                "django.template.context_processors.static",
                "django.template.context_processors.tz",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

# https://django-tenants.readthedocs.io/en/latest/templates.html?highlight=templates#specializing-templates-based-on-tenants
MULTITENANT_TEMPLATE_DIRS = [
    str(APPS_DIR.path("tenants/%s/templates")),
]

# http://django-crispy-forms.readthedocs.io/en/latest/install.html#template-packs
CRISPY_TEMPLATE_PACK = "bootstrap4"

# FIXTURES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#fixture-dirs
FIXTURE_DIRS = (str(APPS_DIR.path("fixtures")),)

# EMAIL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#email-backend
EMAIL_BACKEND = env(
    "DJANGO_EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend"
)

# ADMIN
# ------------------------------------------------------------------------------
# Django Admin URL.
ADMIN_URL = "django-admin/"
# https://docs.djangoproject.com/en/dev/ref/settings/#admins
ADMINS = [("""John Cass""", "john.cass@pallidus.co.za")]
# https://docs.djangoproject.com/en/dev/ref/settings/#managers
MANAGERS = ADMINS

# Celery
# ------------------------------------------------------------------------------
# INSTALLED_APPS += ["atrade_backend.taskapp.celery.CeleryAppConfig"]
# if USE_TZ:
#     # http://docs.celeryproject.org/en/latest/userguide/configuration.html#std:setting-timezone
#     CELERY_TIMEZONE = TIME_ZONE
# # http://docs.celeryproject.org/en/latest/userguide/configuration.html#std:setting-broker_url
# CELERY_BROKER_URL = REDIS_URL
# # http://docs.celeryproject.org/en/latest/userguide/configuration.html#std:setting-result_backend
# CELERY_RESULT_BACKEND = CELERY_BROKER_URL
# # http://docs.celeryproject.org/en/latest/userguide/configuration.html#std:setting-accept_content
# CELERY_ACCEPT_CONTENT = ["json"]
# # http://docs.celeryproject.org/en/latest/userguide/configuration.html#std:setting-task_serializer
# CELERY_TASK_SERIALIZER = "json"
# # http://docs.celeryproject.org/en/latest/userguide/configuration.html#std:setting-result_serializer
# CELERY_RESULT_SERIALIZER = "json"
# # http://docs.celeryproject.org/en/latest/userguide/configuration.html#task-time-limit
# # TODO: set to whatever value is adequate in your circumstances
# CELERYD_TASK_TIME_LIMIT = 5 * 60
# # http://docs.celeryproject.org/en/latest/userguide/configuration.html#task-soft-time-limit
# # TODO: set to whatever value is adequate in your circumstances
# CELERYD_TASK_SOFT_TIME_LIMIT = 60
# django-allauth
# ------------------------------------------------------------------------------
ACCOUNT_ALLOW_REGISTRATION = env.bool("DJANGO_ACCOUNT_ALLOW_REGISTRATION", True)
# https://django-allauth.readthedocs.io/en/latest/configuration.html
ACCOUNT_AUTHENTICATION_METHOD = "username"
# https://django-allauth.readthedocs.io/en/latest/configuration.html
ACCOUNT_EMAIL_REQUIRED = True
# https://django-allauth.readthedocs.io/en/latest/configuration.html
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
# https://django-allauth.readthedocs.io/en/latest/configuration.html
ACCOUNT_ADAPTER = "atrade_backend.users.adapters.AccountAdapter"
# https://django-allauth.readthedocs.io/en/latest/configuration.html
SOCIALACCOUNT_ADAPTER = "atrade_backend.users.adapters.SocialAccountAdapter"

# django-compressor
# ------------------------------------------------------------------------------
# https://django-compressor.readthedocs.io/en/latest/quickstart/#installation
INSTALLED_APPS += ["compressor"]
STATICFILES_FINDERS += ["compressor.finders.CompressorFinder"]


# django-rest-framework
# ------------------------------------------------------------------------------
# https://www.django-rest-framework.org/api-guide/permissions/#permissions
# https://www.django-rest-framework.org/api-guide/filtering/#setting-filter-backends
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": (
        "atrade_backend.core.api.permissions.IsAuthenticatedSuperUser",
    ),
    "DEFAULT_FILTER_BACKENDS": ("django_filters.rest_framework.DjangoFilterBackend",),
}

# Your stuff...
# ------------------------------------------------------------------------------
ZANIBAL_BACKEND_URL = env("ZANIBAL_BACKEND_URL")
ZANIBAL_API_USERNAME = env("ZANIBAL_API_USERNAME")
ZANIBAL_API_PASSWORD = env("ZANIBAL_API_PASSWORD")
ZANIBAL_API_ENDPOINT = env("ZANIBAL_API_ENDPOINT")
ZANIBAL_DATA_SCRAMBLE = True

REGISTRY_API_HOST = env("REGISTRY_API_HOST")
REGISTRY_API_PORT = env("REGISTRY_API_PORT")
REGISTRY_API_ENDPOINT = env("REGISTRY_API_ENDPOINT")
REGISTRY_API_USERNAME = env("REGISTRY_API_USERNAME")
REGISTRY_API_PASSWORD = env("REGISTRY_API_PASSWORD")

DJANGO_TABLES2_TEMPLATE = "django_tables2/bootstrap4-responsive.html"

DATE_FORMAT = "D, N j, Y, G:i"
SHORT_DATE_FORMAT = "d/m/y"

REDIS_LOGGER = "redis_logger"

# Clickatell SMS integration
# https://www.clickatell.com/developers/platform/
CLICKATELL_API_ENDPOINT = env("CLICKATELL_API_ENDPOINT")
CLICKATELL_API_KEY = env("CLICKATELL_API_KEY")

# Explorer
# https://github.com/groveco/django-sql-explorer#settings
EXPLORER_CONNECTIONS = {"Default": "default"}
EXPLORER_DEFAULT_CONNECTION = "default"
EXPLORER_TOKEN_AUTH_ENABLED = True
EXPLORER_TOKEN = "4f06da499af608fa22de620c54963ba1cbed245fcdb0fe72"

# https://github.com/Bogdanp/django_dramatiq
DRAMATIQ_BROKER = {
    "BROKER": "dramatiq.brokers.redis.RedisBroker",
    "OPTIONS": {"connection_pool": redis.ConnectionPool.from_url(REDIS_URL)},
    "MIDDLEWARE": [
        "atrade_backend.taskapp.middleware.LoggingMiddleware",
        "dramatiq.middleware.AgeLimit",
        "dramatiq.middleware.TimeLimit",
        "dramatiq.middleware.Retries",
        # "dramatiq.middleware.Callbacks",
        "django_dramatiq.middleware.AdminMiddleware",
        "django_dramatiq.middleware.DbConnectionsMiddleware",
    ],
}

# Dramatic uses JSON encoder by default, which cannot encode custom Python objects.
# Switch to pickled encoder instead - see: https://github.com/Bogdanp/dramatiq/issues/17
DRAMATIQ_ENCODER = "dramatiq.encoder.PickleEncoder"

MARKET_OPEN = env("MARKET_OPEN")
MARKET_CLOSE = env("MARKET_CLOSE")

# Make django_countries' flag URL tenant-aware. Hard-coded to always use 'public'.
COUNTRIES_FLAG_URL = 'public/flags/{code}.gif'
