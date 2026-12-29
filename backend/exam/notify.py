"""Tell the vet automatically after a farmer check, by SMS and by e-mail (DATA_CONTRACT §13).

The farmer's answers are observations, not a diagnosis: the messages say what the collar measured
and what the farmer saw, and the vet decides. SMS go through NOTIFY_BACKEND (console | huawei
SMN), e-mails through EMAIL_MODE (console | smtp). Sending never raises: errors are stored."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from dashboard.plain import reasons_sentence
from services.notify import get_backend

from .models import VetNotification

logger = logging.getLogger("alerts")
SMS_MAX = 160
RANK = {"watch": 0, "today": 1, "now": 2}
SMS_LEVEL = {"now": "CALL THE VET NOW", "today": "see her today", "watch": "watch her"}


def _name(alert):
    a = alert.animal
    return f"#{a.tag}" + (f" ({a.name})" if a.name else "")


def _where(alert):
    return f"{alert.lat:.5f},{alert.lon:.5f}" if alert.lat is not None and alert.lon is not None else ""


def sms_text(alert, t):
    """At most 160 characters. The level, the place and "Not a diagnosis" always stay; the
    list of signs is shortened to fit (the e-mail has them all)."""
    prefix = "[SIMULATED] " if alert.simulated else ""
    where = _where(alert)
    tail = (f"At {where}. " if where else "") + "Not a diagnosis."
    for name in (_name(alert), f"#{alert.animal.tag}"):
        head = f"{prefix}Farmer check, cow {name}: {SMS_LEVEL[t['level']]}. "
        room = SMS_MAX - len(head) - len(tail)
        if room >= 30 or not t["seen"]:
            break
    seen = "; ".join(t["seen"])
    if not seen:
        return (head + tail)[:SMS_MAX]
    seen = f"Seen: {seen}. "
    if len(seen) > room:
        seen = seen[:max(0, room - 4)].rstrip(" ;,") + "... "
    return (head + seen + tail)[:SMS_MAX]


def email_text(alert, check, t):
    prefix = "[SIMULATED] " if alert.simulated else ""
    subject = f"{prefix}Cow {_name(alert)}: farmer check — {t['title']}"
    lines = [f"The farmer checked cow {_name(alert)} on {timezone.localtime(check.examined_at):%d %b %Y %H:%M}"
             + (f" ({check.examined_by.get_username()})" if check.examined_by else "") + ".",
             "", f"Guide's advice to the farmer: {t['title']}."]
    lines += [f"  - {w}" for w in t["why"]]
    if alert.reasons:
        lines += ["", "What the collar measured: " + reasons_sentence(alert.reasons)]
    lines += ["", "The farmer saw:"] + ([f"  - {s}" for s in t["seen"]] or ["  (nothing)"])
    if t["unsure_labels"]:
        lines += ["Not sure:"] + [f"  - {s}" for s in t["unsure_labels"]]
    if check.notes:
        lines += ["", f'Farmer\'s note: "{check.notes}"']
    if _where(alert):
        lines += ["", f"Position: {_where(alert)} "
                  f"(https://www.openstreetmap.org/?mlat={alert.lat}&mlon={alert.lon}#map=17/{alert.lat}/{alert.lon})"]
    if settings.SITE_URL:
        lines += ["", "Open the alert and the examination guide: "
                  + settings.SITE_URL + reverse("dashboard:alert", args=[alert.id])]
    lines += ["", "These are the farmer's observations, not a diagnosis: the vet decides."]
    if alert.simulated:
        lines += ["SIMULATED data (simulator or fake-data collar), not a real animal."]
    return subject[:200], "\n".join(lines)


def _send_sms(recipients, text):
    try:
        backend = get_backend()
        backend.send_sms(recipients, text)
        return backend.name, timezone.now(), ""
    except Exception as exc:   # stored and shown, never raised to the farmer
        return settings.NOTIFY_BACKEND, None, f"{type(exc).__name__}: {exc}"[:300]


def _send_email(recipients, subject, body):
    name = settings.EMAIL_MODE
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=False)
        return name, timezone.now(), ""
    except Exception as exc:
        return name, None, f"{type(exc).__name__}: {exc}"[:300]


def notify_vet(check):
    """Send the SMS and the e-mail for this farmer check if its level asks for it.
    Returns the VetNotification rows created now (none if already sent or not needed)."""
    t = check.result or {}
    level = t.get("level")
    if level not in settings.VET_NOTIFY_LEVELS or level not in RANK:
        return []
    alert = check.alert
    sent = []
    for channel, recipients in ((VetNotification.SMS, list(settings.VET_SMS_RECIPIENTS)),
                                (VetNotification.EMAIL, list(settings.VET_EMAIL_RECIPIENTS))):
        done = alert.vet_notifications.filter(channel=channel).values_list("level", flat=True)
        if any(RANK.get(lv, -1) >= RANK[level] for lv in done):
            continue   # the vet already got this level or a more urgent one
        if channel == VetNotification.SMS:
            subject, text = "", sms_text(alert, t)
        else:
            subject, text = email_text(alert, check, t)
        try:
            with transaction.atomic():
                note = VetNotification.objects.create(
                    alert=alert, exam=check, channel=channel, level=level, recipients=recipients,
                    subject=subject, text=text, simulated=alert.simulated,
                    backend=settings.NOTIFY_BACKEND if channel == "sms" else settings.EMAIL_MODE)
        except IntegrityError:
            continue   # sent meanwhile by another request
        if not recipients:
            note.error = ("VET_SMS_RECIPIENTS and VET_PHONE are empty" if channel == "sms"
                          else "VET_EMAIL_RECIPIENTS is empty") + ": nothing sent"
        elif channel == VetNotification.SMS:
            note.backend, note.sent_at, note.error = _send_sms(recipients, text)
        else:
            note.backend, note.sent_at, note.error = _send_email(recipients, subject, text)
        if note.error:
            logger.warning("vet %s for alert #%s: %s", channel, alert.pk, note.error)
        note.save(update_fields=["backend", "sent_at", "error"])
        sent.append(note)
    return sent
