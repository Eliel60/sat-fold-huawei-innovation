from datetime import timedelta

from django.conf import settings
from django.db.models import Exists, OuterRef, Subquery
from django.utils import timezone

from alerts.models import Alert
from herd.models import Animal
from telemetry.models import Measurement

LATEST_FIELDS = ("ts", "lat", "lon", "temp_c", "activity", "heart_rate", "battery_pct", "simulated")


def animals_with_latest():
    """Every animal with its most recent measurement values and whether it has an open alert."""
    latest = Measurement.objects.filter(animal=OuterRef("pk")).order_by("-ts", "-id")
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


def collar_problems(animal, now=None):
    """Plain-word problems of an animal's collar (DATA_CONTRACT §10): [] when all is well.
    `animal` comes from animals_with_latest()."""
    now = now or timezone.now()
    problems = []
    if getattr(animal, "collar", None) is None:
        return ["no collar"]
    if animal.last_ts is None:
        problems.append("never sent data")
    elif now - animal.last_ts > timedelta(minutes=settings.COLLAR_OFFLINE_MINUTES):
        problems.append("offline")
    if animal.last_battery_pct is not None and animal.last_battery_pct < settings.COLLAR_BATTERY_LOW_PCT:
        problems.append("battery low")
    return problems


def with_collar_status(animals, now=None):
    now = now or timezone.now()
    for a in animals:
        a.collar_problems = collar_problems(a, now)
    return animals
