"""A clinical examination recorded by the vet on an alert, with the guide's suggestions.

Decision support only: `result` keeps the list of compatible diseases the guide showed at the
time, so it can later be compared with the lab result. The vet makes the diagnosis.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from alerts.models import Alert


class ClinicalExam(models.Model):
    alert = models.ForeignKey(Alert, on_delete=models.CASCADE, related_name="exams")
    examined_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                    related_name="+")
    examined_at = models.DateTimeField(default=timezone.now)
    signs = models.JSONField(default=list, help_text="sign codes ticked by the vet (exam/knowledge.py)")
    measured = models.JSONField(default=list, help_text="sign codes the collar had already measured")
    notes = models.CharField(max_length=1000, blank=True)
    result = models.JSONField(default=dict, help_text="the guide's suggestions, as shown")
    simulated = models.BooleanField(default=False)

    class Meta:
        ordering = ["-examined_at"]

    def __str__(self):
        return f"Exam #{self.pk} on alert #{self.alert_id}"
