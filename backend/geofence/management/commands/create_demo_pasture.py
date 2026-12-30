import math

from django.core.management.base import BaseCommand

from geofence.models import Pasture

M_PER_DEG_LAT = 111_320.0


class Command(BaseCommand):
    help = ("Create a square pasture around a point (default: the simulator's farm, "
            "SIM_FARM_LAT/SIM_FARM_LON). For demos; draw real pastures in the admin.")

    def add_arguments(self, parser):
        from django.conf import settings  # noqa: F401  (loads .env)
        import os

        parser.add_argument("--lat", type=float, default=float(os.environ.get("SIM_FARM_LAT", "-22.380")))
        parser.add_argument("--lon", type=float, default=float(os.environ.get("SIM_FARM_LON", "18.688")))
        parser.add_argument("--half-size-m", type=float, default=450.0)
        parser.add_argument("--name", default="Demo pasture")

    def handle(self, lat, lon, half_size_m, name, **options):
        dlat = half_size_m / M_PER_DEG_LAT
        dlon = half_size_m / (M_PER_DEG_LAT * math.cos(math.radians(lat)))
        polygon = [[round(lat - dlat, 6), round(lon - dlon, 6)], [round(lat - dlat, 6), round(lon + dlon, 6)],
                   [round(lat + dlat, 6), round(lon + dlon, 6)], [round(lat + dlat, 6), round(lon - dlon, 6)]]
        pasture, created = Pasture.objects.update_or_create(name=name, defaults={"polygon": polygon,
                                                                                  "active": True})
        verb = "created" if created else "updated"
        self.stdout.write(f"Pasture '{pasture.name}' {verb}: {2 * half_size_m:.0f} m square around {lat}, {lon}")
