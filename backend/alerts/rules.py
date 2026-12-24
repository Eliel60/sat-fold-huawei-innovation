"""Alert rule (DATA_CONTRACT §6) and the alert SMS.

- ALERT_CONSECUTIVE (default 3) consecutive anomalous scores of one animal -> one alert.
  A single isolated peak never creates an alert (rolling median + this rule).
- At most one open alert per animal: further anomalies update it.
- The SMS is sent once, when the alert is created (after the database commit).
- After an alert is closed, a NEW sequence of consecutive anomalies (all later than the last
  anomaly of the previous alert) can create a new alert.
"""
import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from services.notify import get_backend

from .models import Alert, Notification

logger = logging.getLogger("alerts")
SMS_MAX = 160


def _merge(a, b):
    return list(dict.fromkeys([*(a or []), *(b or [])]))


def apply_rule(score):
    """Apply the rule after one new Score. Returns the alert created or updated, or None."""
    if not score.is_anomaly:
        return None
    from scoring.models import Score

    m = score.measurement
    with transaction.atomic():
        open_alert = (Alert.objects.select_for_update()
                      .filter(animal_id=score.animal_id, status__in=Alert.OPEN_STATUSES).first())
        if open_alert:
            if score.ts > open_alert.last_anomaly_at:
                open_alert.last_anomaly_at = score.ts
                if m.lat is not None:
                    open_alert.lat, open_alert.lon = m.lat, m.lon
            open_alert.anomaly_count += 1
            open_alert.score = max(open_alert.score or score.score, score.score)
            open_alert.reasons = _merge(open_alert.reasons, score.reasons)
            open_alert.save(update_fields=["last_anomaly_at", "lat", "lon", "anomaly_count",
                                           "score", "reasons"])
            return open_alert

        n = settings.ALERT_CONSECUTIVE
        recent = list(Score.objects.filter(animal_id=score.animal_id, ts__lte=score.ts)
                      .order_by("-ts")[:n])
        if len(recent) < n or not all(s.is_anomaly for s in recent):
            return None
        previous = Alert.objects.filter(animal_id=score.animal_id).order_by("-last_anomaly_at").first()
        start = min(s.ts for s in recent)
        if previous and start <= previous.last_anomaly_at:
            return None  # these anomalies already belonged to a closed alert
        reasons = []
        for s in reversed(recent):
            reasons = _merge(reasons, s.reasons)
        try:
            with transaction.atomic():
                alert = Alert.objects.create(
                    animal_id=score.animal_id, status=Alert.NEW, opened_at=start,
                    last_anomaly_at=score.ts, anomaly_count=n, lat=m.lat, lon=m.lon,
                    score=max(s.score for s in recent), reasons=reasons,
                    simulated=any(s.simulated for s in recent),
                )
        except IntegrityError:
            return None  # another request opened the alert at the same moment
        logger.info("alert #%s opened for animal #%s (%d consecutive anomalies)",
                    alert.pk, alert.animal.tag, n)
        transaction.on_commit(lambda: notify(alert.pk))
        return alert


def sms_text(alert):
    """DATA_CONTRACT §6 text, at most 160 characters."""
    prefix = "[SIMULATED] " if alert.simulated else ""
    where = f"{alert.lat:.5f},{alert.lon:.5f}" if alert.lat is not None else "unknown position"
    animal = alert.animal
    text = (f"{prefix}Livestock alert: animal #{animal.tag} ({animal.name}) anomaly at {where}. "
            "Please examine. Not a diagnosis.")
    if len(text) > SMS_MAX:  # long name: drop it, the tag identifies the animal
        text = (f"{prefix}Livestock alert: animal #{animal.tag} anomaly at {where}. "
                "Please examine. Not a diagnosis.")
    return text[:SMS_MAX]


def notify(alert_id):
    """Send the alert SMS once. A second call for the same alert does nothing."""
    alert = Alert.objects.select_related("animal").get(pk=alert_id)
    backend = get_backend()
    recipients = list(settings.ALERT_SMS_RECIPIENTS)
    try:
        note = Notification.objects.create(alert=alert, channel="sms", backend=backend.name,
                                           recipients=recipients, text=sms_text(alert))
    except IntegrityError:
        return None  # already sent
    if not recipients:
        note.error = "ALERT_SMS_RECIPIENTS is empty: no SMS sent"
        logger.warning("alert #%s: %s", alert.pk, note.error)
    else:
        try:
            backend.send_sms(recipients, note.text)
            note.sent_at = timezone.now()
        except Exception as exc:  # the alert stays visible on the dashboard even if SMS fails
            note.error = f"{type(exc).__name__}: {exc}"[:300]
            logger.error("alert #%s: SMS failed: %s", alert.pk, note.error)
    note.save(update_fields=["sent_at", "error"])
    return note
