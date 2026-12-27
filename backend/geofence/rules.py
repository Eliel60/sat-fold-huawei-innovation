"""Fence rule (DATA_CONTRACT §11), applied to newly stored measurements.

- No active pasture -> nothing is checked.
- GEOFENCE_CONSECUTIVE (default 2) readings in a row outside every active pasture -> one fence
  alert and one SMS. One GPS jump outside is ignored.
- While open, further outside readings update its position. The same number of readings in a
  row back inside closes it automatically.
"""
import logging

from django.conf import settings
from django.db import IntegrityError, transaction

from services.notify.send import send_sms
from telemetry.models import Measurement

from .models import FenceBreach, Pasture

logger = logging.getLogger("alerts")


def _inside(pastures, lat, lon):
    return any(p.contains(lat, lon) for p in pastures)


def check_measurements(measurement_ids):
    pastures = list(Pasture.objects.filter(active=True))
    if not pastures:
        return []
    n = settings.GEOFENCE_CONSECUTIVE
    new = (Measurement.objects.filter(id__in=list(measurement_ids), animal__isnull=False,
                                      lat__isnull=False, lon__isnull=False)
           .select_related("animal").order_by("ts"))
    changed = []
    for m in new:
        recent = list(Measurement.objects.filter(animal_id=m.animal_id, ts__lte=m.ts,
                                                 lat__isnull=False, lon__isnull=False)
                      .order_by("-ts")[:n])
        if len(recent) < n:
            continue
        outside = [not _inside(pastures, r.lat, r.lon) for r in recent]
        breach = FenceBreach.objects.filter(animal_id=m.animal_id, closed_at__isnull=True).first()
        if breach and outside[0]:
            if m.ts > breach.last_outside_at:
                FenceBreach.objects.filter(pk=breach.pk).update(last_outside_at=m.ts,
                                                                lat=m.lat, lon=m.lon)
        elif breach and not any(outside):
            FenceBreach.objects.filter(pk=breach.pk, closed_at__isnull=True).update(closed_at=m.ts)
            logger.info("fence alert #%s closed: animal #%s back inside", breach.pk, m.animal.tag)
            changed.append(breach)
        elif not breach and all(outside):
            is_sim = any(r.simulated for r in recent)
            try:
                with transaction.atomic():
                    breach = FenceBreach.objects.create(
                        animal=m.animal, opened_at=min(r.ts for r in recent), last_outside_at=m.ts,
                        lat=m.lat, lon=m.lon, simulated=is_sim,
                        sms_text=fence_sms_text(m.animal, m.lat, m.lon, is_sim),
                    )
                    transaction.on_commit(lambda pk=breach.pk: notify_breach(pk))
            except IntegrityError:
                continue
            logger.info("fence alert #%s opened: animal #%s outside every pasture",
                        breach.pk, m.animal.tag)
            changed.append(breach)
    return changed


def fence_sms_text(animal, lat, lon, simulated):
    prefix = "[SIMULATED] " if simulated else ""
    who = f"#{animal.tag} ({animal.name})" if animal.name else f"#{animal.tag}"
    text = f"{prefix}Fence alert: animal {who} is outside the pasture at {lat:.5f},{lon:.5f}."
    if len(text) > 160:
        text = f"{prefix}Fence alert: animal #{animal.tag} is outside the pasture at {lat:.5f},{lon:.5f}."
    return text[:160]


def notify_breach(breach_id):
    claimed = FenceBreach.objects.filter(pk=breach_id, sms_sent_at__isnull=True, sms_error="") \
        .update(sms_error="sending")
    if not claimed:
        return False
    breach = FenceBreach.objects.get(pk=breach_id)
    sent_at, error = send_sms(breach.sms_text, f"fence alert #{breach.pk}")
    FenceBreach.objects.filter(pk=breach_id).update(sms_sent_at=sent_at, sms_error=error)
    return sent_at is not None
