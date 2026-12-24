from django.db.models import Exists, OuterRef, Subquery

from alerts.models import Alert
from herd.models import Animal
from telemetry.models import Measurement

LATEST_FIELDS = ("ts", "lat", "lon", "temp_c", "activity", "heart_rate", "battery_pct", "simulated")


def animals_with_latest():
    """Every animal with its most recent measurement values and whether it has an open alert."""
    latest = Measurement.objects.filter(animal=OuterRef("pk")).order_by("-ts")
    annotations = {f"last_{f}": Subquery(latest.values(f)[:1]) for f in LATEST_FIELDS}
    open_alert = Alert.objects.filter(animal=OuterRef("pk"), status__in=Alert.OPEN_STATUSES)
    return Animal.objects.annotate(**annotations, has_open_alert=Exists(open_alert)).select_related(
        "collar"
    )


def any_simulated_data():
    return (
        Animal.objects.filter(simulated=True).exists()
        or Measurement.objects.filter(simulated=True).exists()
    )
