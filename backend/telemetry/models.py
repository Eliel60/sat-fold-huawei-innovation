from django.db import models

from herd.models import Animal, Collar


class Measurement(models.Model):
    SOURCE_HTTP = "http"
    SOURCE_IOTDA = "iotda"
    SOURCES = [(SOURCE_HTTP, "Local HTTP"), (SOURCE_IOTDA, "Huawei IoTDA push")]

    # Idempotency key from the sender. The unique constraint is what guarantees
    # that a message received twice is stored once, even under concurrency.
    message_id = models.UUIDField(unique=True)
    collar = models.ForeignKey(Collar, on_delete=models.PROTECT, related_name="measurements")
    animal = models.ForeignKey(
        Animal, null=True, on_delete=models.PROTECT, related_name="measurements"
    )
    ts = models.DateTimeField(db_index=True)
    lat = models.FloatField(null=True)
    lon = models.FloatField(null=True)
    temp_c = models.FloatField(null=True)
    activity = models.FloatField(null=True)
    heart_rate = models.IntegerField(null=True)
    battery_pct = models.IntegerField(null=True)
    simulated = models.BooleanField()
    source = models.CharField(max_length=8, choices=SOURCES, default=SOURCE_HTTP)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-ts"]
        indexes = [models.Index(fields=["animal", "ts"])]

    def __str__(self):
        return f"{self.collar_id} {self.ts:%Y-%m-%d %H:%M}" + (" [SIMULATED]" if self.simulated else "")
