"""Django settings for the SORA ERP Python port."""

import os
import hashlib
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
EXTERNAL_CONFIG_DIR = Path(
    os.getenv("VELLDOT_CONFIG_DIR", r"C:\ProgramData\VELLDOT\config")
)
load_dotenv(EXTERNAL_CONFIG_DIR / ".env", override=True)
load_dotenv(BASE_DIR / ".env", override=False)


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


DEV_SECRET = "dev-only-change-me-sora-erp"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", DEV_SECRET)
SORA_SECRET_ENCRYPTION_KEY = os.getenv("SORA_SECRET_ENCRYPTION_KEY", "")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]")
# Custom tenant domains require an explicit opt-in. When enabled, the middleware
# validates customer hosts because Django's static allowlist cannot enumerate them.
SORA_CUSTOM_DOMAINS = env_bool("SORA_CUSTOM_DOMAINS", False)
if SORA_CUSTOM_DOMAINS:
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, "*"]
TRUST_PROXY_HEADERS = env_bool("TRUST_PROXY_HEADERS", False)
# Absolute origin used in client-facing helpdesk links (status, confirmation, CSAT).
# Leave blank to build links from the current request host.
SORA_PUBLIC_BASE_URL = os.getenv("SORA_PUBLIC_BASE_URL", "").rstrip("/")

if not DEBUG:
    if SECRET_KEY == DEV_SECRET or len(SECRET_KEY) < 50:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be set to a unique value of at least 50 characters."
        )
    if not SORA_SECRET_ENCRYPTION_KEY:
        raise ImproperlyConfigured(
            "SORA_SECRET_ENCRYPTION_KEY is required in production; it protects stored credentials."
        )
    if not os.getenv("DJANGO_ALLOWED_HOSTS", "").strip():
        raise ImproperlyConfigured(
            "DJANGO_ALLOWED_HOSTS must list the production hostname(s)."
        )
    if "*" in ALLOWED_HOSTS and not SORA_CUSTOM_DOMAINS:
        raise ImproperlyConfigured(
            "DJANGO_ALLOWED_HOSTS must not contain '*'; enable SORA_CUSTOM_DOMAINS "
            "only when custom tenant domains are configured."
        )

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # SORA modules
    "apps.core",
    "apps.sales",
    "apps.crm",
    "apps.invoices",
    "apps.accounts",
    "apps.inventory",
    "apps.purchasing",
    "apps.hr",
    "apps.settings_center",
    "apps.admin_console",
    "apps.project_management",
    "apps.helpdesk",
    "apps.assets",
    "apps.pos",
    "apps.signatures",
    "apps.saas",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "apps.core.middleware.StaticAssetVersionMiddleware",
    "apps.core.middleware.SecurityHeadersMiddleware",
    "apps.saas.middleware.HostValidationMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "apps.core.middleware.MFAEnforcementMiddleware",
    "apps.saas.middleware.TenantMiddleware",
    "apps.core.middleware.RequestAuditMiddleware",
    "apps.core.middleware.SubmoduleAccessMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.sora",
                "apps.saas.context_processors.platform",
                "apps.saas.context_processors.cloud_badges",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


def database_from_url(url: str) -> dict:
    parsed = urlparse(url)
    if parsed.scheme in {"sqlite", "sqlite3"}:
        raw_path = unquote(parsed.path)
        if parsed.netloc:
            raw_path = f"//{parsed.netloc}{raw_path}"
        if len(raw_path) >= 3 and raw_path[0] == "/" and raw_path[2] == ":":
            raw_path = raw_path[1:]
        name = Path(raw_path) if raw_path else BASE_DIR / "db.sqlite3"
        if isinstance(name, Path) and not name.is_absolute():
            name = BASE_DIR / name
        return {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / name,
        }
    if parsed.scheme in {"postgres", "postgresql"}:
        query_options = parse_qs(parsed.query)
        options = {
            "connect_timeout": int(os.getenv("DB_CONNECT_TIMEOUT", "5")),
        }
        for option in (
            "application_name",
            "sslcert",
            "sslkey",
            "sslmode",
            "sslrootcert",
            "target_session_attrs",
        ):
            values = query_options.get(option)
            if values:
                options[option] = values[-1]
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed.path.lstrip("/")) or "sora_erp",
            "USER": unquote(parsed.username or "sora"),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "127.0.0.1",
            "PORT": str(parsed.port or 5432),
            "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60")),
            "OPTIONS": options,
        }
    raise ValueError(f"Unsupported DATABASE_URL scheme: {parsed.scheme}")


DATABASES = {
    "default": database_from_url(
        os.getenv("DATABASE_URL", "sqlite:///db.sqlite3")
    )
}
if not DEBUG and DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":
    raise ImproperlyConfigured("Production deployments require PostgreSQL.")

AUTH_USER_MODEL = "core.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.getenv("TIME_ZONE", "Africa/Nairobi")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = Path(
    os.getenv("DJANGO_STATIC_ROOT", str(BASE_DIR / "staticfiles"))
).expanduser()
if not STATIC_ROOT.is_absolute():
    STATIC_ROOT = BASE_DIR / STATIC_ROOT
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}
WHITENOISE_MAX_AGE = int(
    os.getenv("DJANGO_WHITENOISE_MAX_AGE", "86400")
)
ASSET_VERSION = os.getenv("DJANGO_ASSET_VERSION", "").strip()
if not ASSET_VERSION:
    asset_parts = []
    for asset_root in (BASE_DIR / "static",):
        if asset_root.exists():
            for asset_path in sorted(asset_root.rglob("*")):
                if asset_path.is_file():
                    stat = asset_path.stat()
                    asset_parts.append(
                        f"{asset_path.relative_to(asset_root).as_posix()}:{stat.st_size}:{stat.st_mtime_ns}"
                    )
    ASSET_VERSION = hashlib.sha1(
        "\n".join(asset_parts).encode("utf-8")
    ).hexdigest()[:12]
MEDIA_URL = "/uploads/"
MEDIA_ROOT = Path(
    os.getenv("VELLDOT_MEDIA_ROOT", str(BASE_DIR / "uploads"))
).expanduser()
if not MEDIA_ROOT.is_absolute():
    MEDIA_ROOT = BASE_DIR / MEDIA_ROOT

DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

LOGIN_URL = "/login"
LOGIN_REDIRECT_URL = "/dashboard"
LOGOUT_REDIRECT_URL = "/login"

SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_AGE = int(os.getenv("SESSION_COOKIE_AGE", str(60 * 60 * 8)))
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000"
)
if not DEBUG and (
    not os.getenv("CSRF_TRUSTED_ORIGINS", "").strip()
    or any(not origin.startswith("https://") for origin in CSRF_TRUSTED_ORIGINS)
):
    raise ImproperlyConfigured(
        "CSRF_TRUSTED_ORIGINS must contain the HTTPS origin(s) for this deployment."
    )

MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"

EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "8"))
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "noreply@localhost")

DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024

X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", str(60 * 60 * 24 * 365)))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_HSTS_INCLUDE_SUBDOMAINS", True)
    SECURE_HSTS_PRELOAD = env_bool("DJANGO_HSTS_PRELOAD", True)
    if TRUST_PROXY_HEADERS:
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "{levelname} {asctime} {name} {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "root": {"handlers": ["console"], "level": os.getenv("LOG_LEVEL", "INFO")},
}
