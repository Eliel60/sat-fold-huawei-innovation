"""Alerts (DATA_CONTRACT §6). An alert says "this animal should be examined" — never a diagnosis.

Created by the consecutive-anomaly rule in `alerts/rules.py`, called after scoring.
"""
from django.conf import settings
from django.db import models
from django.db.models import Q

from herd.models import Animal


class Alert(models.Model):
    NEW = "new"
    EXAMINING = "examining"
    RESOLVED = "resolved"
    FALSE_ALARM = "false_alarm"
    STATUSES = [
        (NEW, "New"),
        (EXAMINING, "Being examined"),
        (RESOLVED, "Resolved"),
        (FALSE_ALARM, "False alarm"),
    ]
    OPEN_STATUSES = (NEW, EXAMINING)
    # Allowed transitions; resolved and false_alarm are final.
    TRANSITIONS = {
        NEW: (EXAMINING, RESOLVED, FALSE_ALARM),
        EXAMINING: (RESOLVED, FALSE_ALARM),
        RESOLVED: (),
        FALSE_ALARM: (),
    }

    animal = models.ForeignKey(Animal, on_delete=models.PROTECT, related_name="alerts")
    status = models.CharField(max_length=12, choices=STATUSES, default=NEW)
    opened_at = models.DateTimeField()
    last_anomaly_at = models.DateTimeField()
    anomaly_count = models.PositiveIntegerField(default=1)
    lat = models.FloatField(null=True)
    lon = models.FloatField(null=True)
    score = models.FloatField(null=True)  # highest anomaly score seen in this alert
    reasons = models.JSONField(default=list, blank=True)  # e.g. ["temperature high"]; not a diagnosis
    simulated = models.BooleanField()
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-opened_at"]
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

    def allowed_next(self):
        return [(s, label) for s, label in self.STATUSES if s in self.TRANSITIONS[self.status]]


class AlertEvent(models.Model):
    alert = models.ForeignKey(Alert, on_delete=models.CASCADE, related_name="events")
    from_status = models.CharField(max_length=12, choices=Alert.STATUSES)
    to_status = models.CharField(max_length=12, choices=Alert.STATUSES)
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
