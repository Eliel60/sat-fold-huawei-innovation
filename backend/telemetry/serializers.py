import math
from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from herd.models import DEVICE_ID_VALIDATOR


class MeasurementMessageSerializer(serializers.Serializer):
    """Validates one collar message exactly as defined in DATA_CONTRACT §1."""

    schema_version = serializers.IntegerField()
    message_id = serializers.UUIDField(format="hex_verbose")
    device_id = serializers.CharField(max_length=16, validators=[DEVICE_ID_VALIDATOR])
    ts = serializers.DateTimeField()
    # Required keys that may be null: a missing sensor is null, never 0.
    lat = serializers.FloatField(min_value=-90, max_value=90, allow_null=True)
    lon = serializers.FloatField(min_value=-180, max_value=180, allow_null=True)
    temp_c = serializers.FloatField(min_value=30.0, max_value=45.0, allow_null=True)
    activity = serializers.FloatField(min_value=0.0, max_value=4.0, allow_null=True)
    heart_rate = serializers.IntegerField(min_value=20, max_value=250, allow_null=True)
    battery_pct = serializers.IntegerField(min_value=0, max_value=100, allow_null=True)
    simulated = serializers.BooleanField()

    def validate_schema_version(self, value):
        if value != 1:
            raise serializers.ValidationError("Only schema_version 1 is supported.")
        return value

    def validate_ts(self, value):
        if value > timezone.now() + timedelta(minutes=5):
            raise serializers.ValidationError("Timestamp is more than 5 minutes in the future.")
        return value

    def validate(self, attrs):
        for field in ("lat", "lon", "temp_c", "activity"):
            val = attrs[field]
            if val is not None and not math.isfinite(val):
                raise serializers.ValidationError({field: "Must be a finite number."})
        if (attrs["lat"] is None) != (attrs["lon"] is None):
            raise serializers.ValidationError("lat and lon must both be set or both be null.")
        return attrs
