"""Django settings. Every value that differs between machines comes from the root .env."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
REPO_ROOT = BASE_DIR.parent
FRONTEND_DIR = REPO_ROOT / "frontend"  # templates + static (CSS, JS, vendored libraries)
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))  # makes the `ai` package importable

load_dotenv(REPO_ROOT / ".env")


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    return env(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "")
DEBUG = env_bool("DJANGO_DEBUG", False)
if not SECRET_KEY:
    if DEBUG or "pytest" in sys.modules:
        SECRET_KEY = "insecure-dev-only-key"
    else:
        raise RuntimeError("DJANGO_SECRET_KEY is not set (see .env.example)")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "herd",
    "telemetry",
    "scoring",
    "alerts",
    "lab",
    "geofence",
    "exam",
    "accounts",
    "dashboard",
    "viewer3d",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [FRONTEND_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

if env("DB_ENGINE", "sqlite") == "mysql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "HOST": env("MYSQL_HOST", "127.0.0.1"),
            "PORT": env("MYSQL_PORT", "3306"),
            "NAME": env("MYSQL_DATABASE", "livestock"),
            "USER": env("MYSQL_USER", "livestock"),
            "PASSWORD": env("MYSQL_PASSWORD", ""),
            "OPTIONS": {"charset": "utf8mb4", "isolation_level": "read committed"},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "en-us"
# Times shown on pages; stored times stay UTC. e.g. Africa/Lubumbashi
TIME_ZONE = env("TIME_ZONE") or "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [FRONTEND_DIR / "static"]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard:index"
LOGOUT_REDIRECT_URL = "login"

# Lab files uploaded by vets (images, PDF reports). Private: served only through a login-required
# view, never as public static files. Not in Git.
MEDIA_ROOT = REPO_ROOT / env("MEDIA_DIR", "media")
MEDIA_URL = "/media-not-public/"  # never routed; lab files go through lab:file
LAB_MAX_UPLOAD_MB = int(env("LAB_MAX_UPLOAD_MB", "10"))
DATA_UPLOAD_MAX_NUMBER_FILES = 10

# Images and .glb models shown on /3d/, listed in catalog.json.
ASSETS_3D_DIR = REPO_ROOT / "assets" / "3d"

# Behind a TLS-terminating tunnel or proxy (needed for the IoTDA HTTPS push).
_behind_tls = env_bool("DJANGO_BEHIND_TLS_PROXY", False)
if _behind_tls:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if _behind_tls or env_bool("DJANGO_SECURE_COOKIES", False):
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(env("DJANGO_SECURE_HSTS_SECONDS", "31536000"))
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
}

# --- Project settings ---
INGEST_TOKEN = env("INGEST_TOKEN", "")
IOT_BACKEND = env("IOT_BACKEND", "local")  # local | huawei
# Token configured in the IoTDA forwarding rule (HTTP push, signature enabled).
IOTDA_PUSH_TOKEN = env("IOTDA_PUSH_TOKEN", "")
# Reject pushes whose `timestamp` header is older/newer than this many seconds (0 = no check).
IOTDA_PUSH_MAX_SKEW_S = int(env("IOTDA_PUSH_MAX_SKEW_S", "300"))

# AI and scoring (DATA_CONTRACT §4-§5)
SCORING_BACKEND = env("SCORING_BACKEND", "local")  # local | huawei (ModelArts, Phase 3)
AI_MODEL = env("AI_MODEL", "iforest")  # iforest | autoencoder (scikit-learn MLP)
AI_MODEL_DIR = REPO_ROOT / env("AI_MODEL_DIR", "models")  # relative to the repository root
AI_THRESHOLD_QUANTILE = float(env("AI_THRESHOLD_QUANTILE", "0.995"))

# Alerts (DATA_CONTRACT §6)
NOTIFY_BACKEND = env("NOTIFY_BACKEND", "console")  # console | huawei (SMN, Phase 3)
ALERT_CONSECUTIVE = int(env("ALERT_CONSECUTIVE", "3"))
ALERT_SMS_RECIPIENTS = env_list("ALERT_SMS_RECIPIENTS", "")
# Herd warning (DATA_CONTRACT §9): this many animals with an alert within this many hours.
HERD_ALERT_MIN_ANIMALS = int(env("HERD_ALERT_MIN_ANIMALS", "3"))
HERD_ALERT_WINDOW_HOURS = int(env("HERD_ALERT_WINDOW_HOURS", "24"))
# Collar status (DATA_CONTRACT §10)
COLLAR_OFFLINE_MINUTES = int(env("COLLAR_OFFLINE_MINUTES", "30"))
COLLAR_BATTERY_LOW_PCT = int(env("COLLAR_BATTERY_LOW_PCT", "20"))
# Geofence (DATA_CONTRACT §11): readings in a row outside every pasture before a fence alert.
GEOFENCE_CONSECUTIVE = int(env("GEOFENCE_CONSECUTIVE", "2"))
# Optional: shows a "Call the vet" button on the farmer pages. Empty = no button.
VET_PHONE = env("VET_PHONE", "")

# Vet notified automatically after a farmer check (DATA_CONTRACT §13): by SMS and by e-mail.
# SMS go through NOTIFY_BACKEND (console | huawei SMN); e-mails through EMAIL_MODE.
VET_SMS_RECIPIENTS = env_list("VET_SMS_RECIPIENTS", VET_PHONE)
VET_EMAIL_RECIPIENTS = env_list("VET_EMAIL_RECIPIENTS", "")
VET_NOTIFY_LEVELS = env_list("VET_NOTIFY_LEVELS", "now,today")   # farmer-check levels that notify
# Address of this site in e-mails (link to the alert), e.g. https://farm.example.org; empty = no link
SITE_URL = env("SITE_URL", "").rstrip("/")
# console: e-mails printed in the server window (nothing sent) | smtp: sent by an SMTP server
EMAIL_MODE = env("EMAIL_MODE", "console")
EMAIL_BACKEND = ("django.core.mail.backends.smtp.EmailBackend" if EMAIL_MODE == "smtp"
                 else "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "localhost")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")   # secret: only in .env
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "Livestock Monitor <noreply@localhost>")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {
        "telemetry": {"handlers": ["console"], "level": "INFO"},
        "services": {"handlers": ["console"], "level": "INFO"},
        "scoring": {"handlers": ["console"], "level": "INFO"},
        "alerts": {"handlers": ["console"], "level": "INFO"},
    },
}
