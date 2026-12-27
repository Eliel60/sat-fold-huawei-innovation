"""Send one SMS through the configured backend. Returns (sent_at, error); never raises."""
import logging

from django.conf import settings
from django.utils import timezone

from . import get_backend

logger = logging.getLogger("alerts")


def send_sms(text, what):
    recipients = list(settings.ALERT_SMS_RECIPIENTS)
    if not recipients:
        error = "ALERT_SMS_RECIPIENTS is empty: no SMS sent"
        logger.warning("%s: %s", what, error)
        return None, error
    try:
        get_backend().send_sms(recipients, text)
        return timezone.now(), ""
    except Exception as exc:  # the warning stays visible on the dashboard even if SMS fails
        error = f"{type(exc).__name__}: {exc}"[:300]
        logger.error("%s: SMS failed: %s", what, error)
        return None, error
