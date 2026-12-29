"""Lab follow-up of an alert: samples taken by the vet, lab results, lab images and reports.

The system only records what the vet and the lab report. It never interprets an image and
never makes a diagnosis: a result is entered by a person.
"""
import re
import uuid
from pathlib import PurePosixPath

from django.conf import settings
from django.db import models

from alerts.models import Alert

# "Tested for" text that names foot-and-mouth disease (English or French, the usual
# abbreviations, and common misspellings such as "foot and moth"). Used only to offer the 3D
# view of that virus, never to decide anything.
FMD_RE = re.compile(r"\bfoot[\s-]*(and|&|n)?[\s-]*m[ou]{1,2}th?\b|\bfmdv?\b|aph?th?euse",
                    re.IGNORECASE)


def mentions_fmd(text):
    return bool(FMD_RE.search(text or ""))


class LabSample(models.Model):
    BLOOD, SERUM, SWAB, TISSUE, OTHER = "blood", "serum", "swab", "tissue", "other"
    SAMPLE_TYPES = [(BLOOD, "Blood"), (SERUM, "Serum"), (SWAB, "Swab (saliva, vesicle)"),
                    (TISSUE, "Tissue / vesicle epithelium"), (OTHER, "Other")]
    ELISA, PCR, MICROSCOPY, CULTURE, OTHER_TEST = "elisa", "pcr", "microscopy", "culture", "other"
    TESTS = [(ELISA, "ELISA"), (PCR, "PCR / RT-PCR"), (MICROSCOPY, "Microscopy"),
             (CULTURE, "Culture / virus isolation"), (OTHER_TEST, "Other")]
    PENDING, POSITIVE, NEGATIVE, INCONCLUSIVE = "pending", "positive", "negative", "inconclusive"
    RESULTS = [(PENDING, "Pending"), (POSITIVE, "Positive"), (NEGATIVE, "Negative"),
               (INCONCLUSIVE, "Inconclusive")]

    alert = models.ForeignKey(Alert, on_delete=models.CASCADE, related_name="lab_samples")
    sample_type = models.CharField(max_length=10, choices=SAMPLE_TYPES, default=BLOOD)
    test = models.CharField(max_length=12, choices=TESTS)
    tested_for = models.CharField(max_length=120, blank=True,
                                  help_text="What the lab looks for, e.g. foot-and-mouth disease")
    lab_name = models.CharField(max_length=120, blank=True)
    taken_at = models.DateTimeField()
    taken_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                 related_name="+")
    note = models.CharField(max_length=500, blank=True)
    result = models.CharField(max_length=12, choices=RESULTS, default=PENDING)
    result_at = models.DateTimeField(null=True, blank=True)
    result_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")
    result_note = models.CharField(max_length=500, blank=True)
    simulated = models.BooleanField(default=False)  # copied from the alert (demo data)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["taken_at", "id"]
        permissions = [("record_lab_result", "Can record a lab result")]

    def __str__(self):
        return f"{self.get_test_display()} sample for alert #{self.alert_id} ({self.result})"


def _upload_to(instance, filename):
    # Stored under a random name: the original name is kept in the database only.
    suffix = PurePosixPath(filename).suffix.lower()
    return f"lab/{instance.uploaded_at:%Y/%m}/{uuid.uuid4().hex}{suffix}"


class LabFile(models.Model):
    IMAGE, PDF = "image", "pdf"
    KINDS = [(IMAGE, "Image"), (PDF, "PDF report")]

    sample = models.ForeignKey(LabSample, on_delete=models.CASCADE, related_name="files")
    file = models.FileField(upload_to=_upload_to)
    kind = models.CharField(max_length=5, choices=KINDS)
    content_type = models.CharField(max_length=40)
    original_name = models.CharField(max_length=200)
    size = models.PositiveIntegerField()
    caption = models.CharField(max_length=200, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                    related_name="+")
    uploaded_at = models.DateTimeField()

    class Meta:
        ordering = ["uploaded_at", "id"]

    def __str__(self):
        return f"{self.original_name} ({self.kind})"
