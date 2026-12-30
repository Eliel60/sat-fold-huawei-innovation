"""Move the SIMULATED farm to another place, keeping every distance (for demos).

Only simulated records move: measurements, alerts and fence breaches with simulated=True, and
the demo pasture. Real data is never touched. Example (a cattle farm west of Gobabis, Namibia):

    python backend\\manage.py move_simulated_farm --from-lat 46.0 --from-lon 2.0 --lat -22.380 --lon 18.688
"""
import math

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import F

from alerts.models import Alert
from geofence.models import FenceBreach, Pasture
from telemetry.models import Measurement


class Command(BaseCommand):
    help = "Move simulated data and the demo pasture from one farm centre to another (distances kept)."

    def add_arguments(self, parser):
        parser.add_argument("--from-lat", type=float, required=True)
        parser.add_argument("--from-lon", type=float, required=True)
        parser.add_argument("--lat", type=float, required=True, help="new farm centre latitude")
        parser.add_argument("--lon", type=float, required=True, help="new farm centre longitude")
        parser.add_argument("--pasture", default="Demo pasture", help="pasture to move with the herd")

    def handle(self, from_lat, from_lon, lat, lon, pasture, **options):
        # metres east of the old centre = metres east of the new one
        k = math.cos(math.radians(from_lat)) / math.cos(math.radians(lat))

        def moved(model, **flt):
            return model.objects.filter(simulated=True, lat__isnull=False, lon__isnull=False, **flt).update(
                lat=F("lat") - from_lat + lat, lon=(F("lon") - from_lon) * k + lon)

        with transaction.atomic():
            counts = {m.__name__: moved(m) for m in (Measurement, Alert, FenceBreach)}
            p = Pasture.objects.filter(name=pasture).first()
            if p:
                p.polygon = [[round(a - from_lat + lat, 6), round((b - from_lon) * k + lon, 6)]
                             for a, b in p.polygon]
                p.save(update_fields=["polygon"])
        self.stdout.write(f"[SIMULATED] moved to {lat}, {lon}: "
                          + ", ".join(f"{n} {c}" for n, c in counts.items())
                          + (f", pasture '{pasture}'" if p else ", no pasture named '" + pasture + "'"))
