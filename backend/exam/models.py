"""A clinical examination recorded by the vet on an alert, with the guide's suggestions.

Decision support only. A vet examination keeps the list of compatible diseases the guide
showed, to compare later with the lab result. A farmer check keeps the farmer's answers and how
urgent the guide said it was to call the vet. The vet makes the diagnosis.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from alerts.models import Alert


class ClinicalExam(models.Model):
    VET, FARMER = "vet", "farmer"
    KINDS = [(VET, "Vet examination"), (FARMER, "Farmer check")]

    alert = models.ForeignKey(Alert, on_delete=models.CASCADE, related_name="exams")
    examined_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                    related_name="+")
    examined_at = models.DateTimeField(default=timezone.now)
    kind = models.CharField(max_length=8, choices=KINDS, default=VET)
    signs = models.JSONField(default=list, help_text="sign codes ticked by the vet (exam/knowledge.py)")
    measured = models.JSONField(default=list, help_text="sign codes the collar had already measured")
    unsure = models.JSONField(default=list, blank=True,
                              help_text="farmer check: sign codes answered 'not sure'")
    absent = models.JSONField(default=list, blank=True,
                              help_text="farmer check: sign codes answered 'no' (not seen), kept "
                              "apart from questions left unanswered, for learning")
    notes = models.CharField(max_length=1000, blank=True)
    result = models.JSONField(default=dict, help_text="what the guide showed: the compatible "
                              "diseases (vet) or how urgent it is to call the vet (farmer)")
    simulated = models.BooleanField(default=False)

    class Meta:
        ordering = ["-examined_at"]
        permissions = [("record_farmer_check", "Can record a farmer check")]

    def __str__(self):
        return f"{self.get_kind_display()} #{self.pk} on alert #{self.alert_id}"


class VetNotification(models.Model):
    """The vet told automatically after a farmer check: one SMS and one e-mail per alert and level.

    A check at the same level again does not notify a second time; a more urgent level does
    ("today" then "now"). Nothing is sent for "today" once "now" was sent."""
    SMS, EMAIL = "sms", "email"
    CHANNELS = [(SMS, "SMS"), (EMAIL, "E-mail")]

    alert = models.ForeignKey(Alert, on_delete=models.CASCADE, related_name="vet_notifications")
    exam = models.ForeignKey(ClinicalExam, null=True, on_delete=models.SET_NULL, related_name="notifications")
    channel = models.CharField(max_length=8, choices=CHANNELS)
    level = models.CharField(max_length=8)          # farmer-check level: now | today | watch
    backend = models.CharField(max_length=16)       # console | huawei | smtp
    recipients = models.JSONField(default=list)
    subject = models.CharField(max_length=200, blank=True)
    text = models.TextField()
    sent_at = models.DateTimeField(null=True)
    error = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    simulated = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["alert", "channel", "level"],
                                               name="one_vet_notice_per_alert_channel_level")]

    def __str__(self):
        return f"{self.channel} to the vet for alert #{self.alert_id} ({self.level})"
