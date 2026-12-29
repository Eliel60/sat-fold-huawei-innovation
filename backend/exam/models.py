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
    notes = models.CharField(max_length=1000, blank=True)
    result = models.JSONField(default=dict, help_text="what the guide showed: the compatible "
                              "diseases (vet) or how urgent it is to call the vet (farmer)")
    simulated = models.BooleanField(default=False)

    class Meta:
        ordering = ["-examined_at"]
        permissions = [("record_farmer_check", "Can record a farmer check")]

    def __str__(self):
        return f"{self.get_kind_display()} #{self.pk} on alert #{self.alert_id}"
