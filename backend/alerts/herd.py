"""Herd warning: several animals of the herd abnormal within a short time (DATA_CONTRACT §9).

Foot-and-mouth disease and other infections spread from animal to animal, so many alerts at
once matter more than each alert alone. This rule only counts alerts: it is not a diagnosis
and not an outbreak declaration. The vet decides.

- Counted: alerts opened in the last HERD_ALERT_WINDOW_HOURS, except those closed as false
  alarms, one per animal.
- HERD_ALERT_MIN_ANIMALS (default 3) such animals -> one herd alert, SMS sent once.
- While a herd alert is open, new alerts are added to it (no new SMS).
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from services.notify.send import send_sms

from .models import Alert, HerdAlert

logger = logging.getLogger("alerts")


def check_herd(alert_id):
    """Call after an alert is created. Returns the herd alert opened or updated, or None."""
    alert = Alert.objects.get(pk=alert_id)
    with transaction.atomic():
        current = HerdAlert.objects.select_for_update().filter(status=HerdAlert.OPEN).first()
        if current:
            current.alerts.add(alert)
            return current
        window = timedelta(hours=settings.HERD_ALERT_WINDOW_HOURS)
        recent = list(Alert.objects.filter(opened_at__gt=alert.opened_at - window,
                                           opened_at__lte=alert.opened_at + window)
                      .exclude(status=Alert.FALSE_ALARM).order_by("opened_at"))
        animals = {a.animal_id for a in recent}
        if len(animals) < settings.HERD_ALERT_MIN_ANIMALS:
            return None
        try:
            with transaction.atomic():
                herd = HerdAlert.objects.create(
                    opened_at=max(a.opened_at for a in recent),
                    window_hours=settings.HERD_ALERT_WINDOW_HOURS,
                    simulated=any(a.simulated for a in recent),
                )
        except IntegrityError:
            return None  # opened at the same moment by another request
        herd.alerts.add(*recent)
        herd.sms_text = herd_sms_text(len(animals), herd.window_hours, herd.simulated)
        herd.save(update_fields=["sms_text"])
        logger.info("herd alert #%s opened: %d animals within %d h", herd.pk, len(animals),
                    herd.window_hours)
        transaction.on_commit(lambda: notify_herd(herd.pk))
        return herd


def herd_sms_text(n_animals, hours, simulated):
    prefix = "[SIMULATED] " if simulated else ""
    return (f"{prefix}Herd warning: {n_animals} animals abnormal within {hours} h. "
            "Possible spread: call your vet, limit animal movements. Not a diagnosis.")[:160]


def notify_herd(herd_id):
    """Send the herd SMS once: only the call that claims the herd alert sends it."""
    claimed = HerdAlert.objects.filter(pk=herd_id, sms_sent_at__isnull=True, sms_error="") \
        .update(sms_error="sending")
    if not claimed:
        return False
    herd = HerdAlert.objects.get(pk=herd_id)
    sent_at, error = send_sms(herd.sms_text, f"herd alert #{herd.pk}")
    HerdAlert.objects.filter(pk=herd_id).update(sms_sent_at=sent_at, sms_error=error)
    return sent_at is not None


def close_herd_alert(herd_id, user, note=""):
    with transaction.atomic():
        herd = HerdAlert.objects.select_for_update().get(pk=herd_id)
        if herd.status == HerdAlert.CLOSED:
            return herd
        herd.status, herd.closed_at = HerdAlert.CLOSED, timezone.now()
        herd.closed_by, herd.close_note = user, note[:500]
        herd.save(update_fields=["status", "closed_at", "closed_by", "close_note"])
    return herd
