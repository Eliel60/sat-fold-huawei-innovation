"""Score of one measurement (DATA_CONTRACT §5). An anomaly score, never a diagnosis."""
from django.db import models

from telemetry.models import Measurement


class Score(models.Model):
    measurement = models.OneToOneField(Measurement, on_delete=models.CASCADE, related_name="score")
    animal = models.ForeignKey("herd.Animal", on_delete=models.PROTECT, related_name="scores")
    ts = models.DateTimeField()  # copy of measurement.ts, for the consecutive-anomaly rule
    score = models.FloatField()  # higher = more anomalous
    threshold = models.FloatField()
    is_anomaly = models.BooleanField()
    model_version = models.CharField(max_length=64)
    features = models.JSONField()  # feature values (null = signal missing)
    reasons = models.JSONField(default=list)  # e.g. ["temperature high"]
    simulated = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-ts"]
        indexes = [models.Index(fields=["animal", "ts"])]

    def __str__(self):
        flag = "ANOMALY" if self.is_anomaly else "normal"
        return f"#{self.animal.tag} {self.ts:%Y-%m-%d %H:%M} {self.score:.3f} {flag}"
