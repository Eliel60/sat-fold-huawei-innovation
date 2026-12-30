"""Alerts (DATA_CONTRACT §6). An alert says "this animal should be examined" — never a diagnosis.

Created by the consecutive-anomaly rule in `alerts/rules.py`, called after scoring.
"""
import re

from django.conf import settings
from django.db import models
from django.db.models import Q

from herd.models import Animal

# Text that names foot-and-mouth disease (English or French, the usual abbreviations, and
# common misspellings such as "foot and moth"). Used to sort what the vet found and to offer the
# 3D view of that virus, never to decide anything.
FMD_RE = re.compile(r"\bfoot[\s-]*(and|&|n)?[\s-]*m[ou]{1,2}th?\b|\bfmdv?\b|aph?th?euse",
                    re.IGNORECASE)


def mentions_fmd(text):
    return bool(FMD_RE.search(text or ""))


class Alert(models.Model):
    NEW = "new"
    EXAMINING = "examining"
    RESOLVED = "resolved"
    FALSE_ALARM = "false_alarm"
    VET_FOUND = "vet_found"
    STATUSES = [
        (NEW, "New"),
        (EXAMINING, "Being examined"),
        (RESOLVED, "Resolved"),
        (FALSE_ALARM, "False alarm"),
        (VET_FOUND, "The vet found an illness"),
    ]
    OPEN_STATUSES = (NEW, EXAMINING)
    # Allowed transitions; resolved, false_alarm and vet_found are final.
    # vet_found also needs what the vet found (`vet_finding`, written by the farmer from what the
    # vet said): the vet decides, the system only records it.
    TRANSITIONS = {
        NEW: (EXAMINING, RESOLVED, FALSE_ALARM, VET_FOUND),
        EXAMINING: (RESOLVED, FALSE_ALARM, VET_FOUND),
        RESOLVED: (),
        FALSE_ALARM: (),
        VET_FOUND: (),
    }

    animal = models.ForeignKey(Animal, on_delete=models.PROTECT, related_name="alerts")
    status = models.CharField(max_length=13, choices=STATUSES, default=NEW)
    opened_at = models.DateTimeField()
    last_anomaly_at = models.DateTimeField()
    anomaly_count = models.PositiveIntegerField(default=1)
    lat = models.FloatField(null=True)
    lon = models.FloatField(null=True)
    score = models.FloatField(null=True)  # highest anomaly score seen in this alert
    reasons = models.JSONField(default=list, blank=True)  # e.g. ["temperature high"]; not a diagnosis
    simulated = models.BooleanField()
    closed_at = models.DateTimeField(null=True, blank=True)
    # What the vet said she has, as the farmer wrote it ("foot-and-mouth disease", "BVD").
    vet_finding = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-opened_at"]
        permissions = [
            ("examine_alert", "Can start examining an alert"),
            ("close_alert", "Can close an alert (fine, false alarm, the vet found an illness)"),
        ]
        constraints = [
            # At most one open alert per animal.
            models.UniqueConstraint(
                fields=["animal"],
                condition=Q(status__in=["new", "examining"]),
                name="one_open_alert_per_animal",
            )
        ]

    def __str__(self):
        return f"Alert #{self.pk} animal #{self.animal.tag} ({self.status})"

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    @property
    def vet_found_fmd(self):
        return self.status == self.VET_FOUND and mentions_fmd(self.vet_finding)

    def allowed_next(self, user=None):
        """Next statuses (value, label); with `user`, only those this user may choose."""
        allowed = [(s, label) for s, label in self.STATUSES if s in self.TRANSITIONS[self.status]]
        if user is not None:
            from accounts.roles import status_permission

            allowed = [(s, label) for s, label in allowed if user.has_perm(status_permission(s))]
        return allowed


class AlertEvent(models.Model):
    alert = models.ForeignKey(Alert, on_delete=models.CASCADE, related_name="events")
    from_status = models.CharField(max_length=13, choices=Alert.STATUSES)
    to_status = models.CharField(max_length=13, choices=Alert.STATUSES)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["at"]


class Notification(models.Model):
    """An SMS sent for an alert. Unique per alert and channel: the SMS is sent once."""

    alert = models.ForeignKey(Alert, on_delete=models.CASCADE, related_name="notifications")
    channel = models.CharField(max_length=8, default="sms")
    backend = models.CharField(max_length=16)  # console | huawei
    recipients = models.JSONField(default=list)
    text = models.CharField(max_length=160)
    sent_at = models.DateTimeField(null=True)
    error = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["alert", "channel"], name="one_notification_per_alert")
        ]

    def __str__(self):
        return f"{self.channel} for alert #{self.alert_id}: {self.text}"


class HerdAlert(models.Model):
    """Several animals abnormal within a short time: a possible spread to check with the vet.

    Opened by `alerts/herd.py` when HERD_ALERT_MIN_ANIMALS animals get an alert within
    HERD_ALERT_WINDOW_HOURS. Not a diagnosis and not an outbreak declaration."""

    OPEN, CLOSED = "open", "closed"
    STATUSES = [(OPEN, "Open"), (CLOSED, "Closed")]

    status = models.CharField(max_length=8, choices=STATUSES, default=OPEN)
    opened_at = models.DateTimeField()
    window_hours = models.PositiveIntegerField()
    alerts = models.ManyToManyField(Alert, related_name="herd_alerts")
    simulated = models.BooleanField()
    sms_text = models.CharField(max_length=160, blank=True)
    sms_sent_at = models.DateTimeField(null=True, blank=True)
    sms_error = models.CharField(max_length=300, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")
    close_note = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-opened_at"]
        permissions = [("close_herdalert", "Can close a herd alert")]
        constraints = [
            models.UniqueConstraint(fields=["status"], condition=Q(status="open"),
                                    name="one_open_herd_alert")
        ]

    def __str__(self):
        return f"Herd alert #{self.pk} ({self.status})"

    @property
    def animal_count(self):
        return len({a.animal_id for a in self.alerts.all()})
