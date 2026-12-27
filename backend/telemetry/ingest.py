"""Validation and storage of collar messages, shared by every ingestion path."""
import logging
from dataclasses import dataclass, field

from django.db import IntegrityError, transaction
from rest_framework import serializers

from herd.models import Collar

from .models import Measurement
from .serializers import MeasurementMessageSerializer

MAX_BATCH = 500
logger = logging.getLogger("telemetry")


@dataclass
class IngestResult:
    stored: int = 0
    duplicates: int = 0
    ids: list = field(default_factory=list, repr=False)  # new Measurement ids

    def as_dict(self):
        return {"stored": self.stored, "duplicates": self.duplicates}


def validate_messages(messages):
    """Validate a list of raw message dicts. Raises ValidationError; nothing is stored."""
    if not isinstance(messages, list) or not messages:
        raise serializers.ValidationError("Expected a message object or a non-empty list.")
    if len(messages) > MAX_BATCH:
        raise serializers.ValidationError(f"At most {MAX_BATCH} messages per request.")
    ser = MeasurementMessageSerializer(data=messages, many=True)
    ser.is_valid(raise_exception=True)
    data = ser.validated_data

    device_ids = {m["device_id"] for m in data}
    collars = {c.device_id: c for c in Collar.objects.filter(device_id__in=device_ids)}
    unknown = sorted(device_ids - collars.keys())
    if unknown:
        raise serializers.ValidationError({"device_id": [f"Unknown device: {', '.join(unknown)}"]})
    return data, collars


def store_messages(messages, source=Measurement.SOURCE_HTTP, score=True):
    """Validate then store. A message whose message_id already exists is counted as duplicate.

    Then score the new measurements and apply the alert rule (if a model is trained), and check
    the pastures (fence rule). Both run after the commit: a problem there never loses a
    measurement."""
    data, collars = validate_messages(messages)
    result = IngestResult()
    with transaction.atomic():
        for m in data:
            collar = collars[m["device_id"]]
            try:
                with transaction.atomic():  # savepoint: a duplicate must not abort the batch
                    created = Measurement.objects.create(
                        message_id=m["message_id"],
                        collar=collar,
                        animal_id=collar.animal_id,
                        ts=m["ts"],
                        lat=m["lat"],
                        lon=m["lon"],
                        temp_c=m["temp_c"],
                        activity=m["activity"],
                        heart_rate=m["heart_rate"],
                        battery_pct=m["battery_pct"],
                        simulated=m["simulated"],
                        source=source,
                    )
                result.stored += 1
                result.ids.append(created.pk)
            except IntegrityError:
                if not Measurement.objects.filter(message_id=m["message_id"]).exists():
                    raise
                result.duplicates += 1
    if score and result.ids:
        try:
            from scoring.pipeline import score_measurements

            score_measurements(result.ids)
        except Exception:
            logger.exception("scoring failed for %d new measurement(s); they are stored", len(result.ids))
        try:
            from geofence.rules import check_measurements

            check_measurements(result.ids)
        except Exception:
            logger.exception("fence check failed for %d new measurement(s); they are stored", len(result.ids))
    return result
