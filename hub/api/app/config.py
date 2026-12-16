"""Hub settings, read once from environment variables. Missing secrets stop the service at startup."""
import os


def _required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value or value.startswith("change-me"):
        raise RuntimeError(f"Environment variable {name} must be set to a real value")
    return value


DATABASE_URL = _required("DATABASE_URL")
MQTT_HOST = os.environ.get("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_USER = _required("MQTT_USER")
MQTT_PASSWORD = _required("MQTT_PASSWORD")
JWT_SECRET = _required("JWT_SECRET")
JWT_HOURS = int(os.environ.get("JWT_HOURS", "12"))
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
LOG_LEVEL = os.environ.get("LOG_LEVEL", "info").upper()

HUB_HOST = os.environ.get("HUB_HOST", "")
SMTP_HOST = os.environ.get("SMTP_HOST", "").strip()
SMTP_PORT = int(os.environ.get("SMTP_PORT") or 587)
SMTP_USER = os.environ.get("SMTP_USER", "").strip()
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM = os.environ.get("SMTP_FROM", "").strip()

ASSISTANT_URL = os.environ.get("ASSISTANT_URL", "").strip()   # empty: no AI assistant, rules text only
# Companion lock/unlock (Auto-mode demo, handover 12.9). OFF unless set to on after the wheels-off test.
LOCK_ENABLED = os.environ.get("LOCK_ENABLED", "off").strip().lower() in ("1", "on", "yes", "true")
LOCK_MAX_SPEED_KMH = float(os.environ.get("LOCK_MAX_SPEED_KMH", "0.2"))
DBW_FRESH_MS = 5000

TOPIC_ROOT = "sdv/fleet"
HISTORY_DAYS = int(os.environ.get("HISTORY_DAYS", "7"))
DIAG_TIMEOUT_S = float(os.environ.get("DIAG_TIMEOUT_S", "5"))
