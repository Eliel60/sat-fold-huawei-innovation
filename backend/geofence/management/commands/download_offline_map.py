"""Download the map of the farm area once, so the maps work without internet.

The collars talk LoRa to a gateway on the farm and the farm server shows the pages; there may be
no internet at all. This cuts the farm area out of the daily OpenStreetMap world map built by
Protomaps (https://maps.protomaps.com/builds, OpenStreetMap data, ODbL: offline use allowed with
the credit "© OpenStreetMap contributors") into one file, settings.OFFLINE_MAP_FILE.

Needs internet once, and the `pmtiles` tool (https://github.com/protomaps/go-pmtiles/releases,
put pmtiles.exe in tools/bin/ or set PMTILES_BIN). Area: every pasture and every collar position,
plus --margin-km around them.
"""
import json
import math
import subprocess
import urllib.request

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Max, Min

from geofence.models import Pasture
from telemetry.models import Measurement

BUILDS = "https://build-metadata.protomaps.dev/builds.json"
BUILD_URL = "https://build.protomaps.com/{}"


def farm_bbox(margin_km):
    """(min_lon, min_lat, max_lon, max_lat) around the pastures and the collar positions."""
    lats, lons = [], []
    for p in Pasture.objects.filter(active=True):
        lats += [a for a, _ in p.polygon]
        lons += [b for _, b in p.polygon]
    r = Measurement.objects.exclude(lat=None).exclude(lon=None).aggregate(
        a=Min("lat"), b=Max("lat"), c=Min("lon"), d=Max("lon"))
    if r["a"] is not None:
        lats += [r["a"], r["b"]]
        lons += [r["c"], r["d"]]
    if not lats:
        raise CommandError("No pasture and no collar position yet: nothing tells where the farm is.")
    dlat = margin_km / 111.32
    dlon = margin_km / (111.32 * max(math.cos(math.radians(sum(lats) / len(lats))), 0.01))
    return (round(min(lons) - dlon, 5), round(min(lats) - dlat, 5),
            round(max(lons) + dlon, 5), round(max(lats) + dlat, 5))


def latest_build():
    req = urllib.request.Request(BUILDS, headers={"User-Agent": "livestock-monitor-offline-map/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)[-1]["key"]
    except OSError as exc:
        raise CommandError(f"Could not read the list of map builds ({exc}); is there internet? "
                           "Or give one with --build 20261230.pmtiles")


class Command(BaseCommand):
    help = "Download the OpenStreetMap map of the farm area into OFFLINE_MAP_FILE (maps without internet)."

    def add_arguments(self, parser):
        parser.add_argument("--margin-km", type=float, default=40.0, help="area around the farm (default 40 km)")
        parser.add_argument("--maxzoom", type=int, default=15, help="most detailed level (15 = streets, tracks, fences)")
        parser.add_argument("--build", default="", help="Protomaps build, e.g. 20261230.pmtiles (default: latest)")

    def handle(self, margin_km, maxzoom, build, **options):
        bbox = farm_bbox(margin_km)
        build = build or latest_build()
        out = settings.OFFLINE_MAP_FILE
        out.parent.mkdir(parents=True, exist_ok=True)
        cmd = [settings.PMTILES_BIN, "extract", BUILD_URL.format(build), str(out),
               "--bbox=" + ",".join(str(v) for v in bbox), f"--maxzoom={maxzoom}"]
        self.stdout.write(f"Area {bbox} (lon/lat), zoom 0-{maxzoom}, from {build} ...")
        try:
            subprocess.run(cmd, check=True)
        except FileNotFoundError:
            raise CommandError(f"pmtiles tool not found ({settings.PMTILES_BIN}). Download it from "
                               "https://github.com/protomaps/go-pmtiles/releases into tools/bin/ "
                               "or set PMTILES_BIN.")
        except subprocess.CalledProcessError as exc:
            raise CommandError(f"pmtiles failed (exit {exc.returncode}); is there internet?")
        self.stdout.write(f"Offline map saved: {out} ({out.stat().st_size / 1e6:.1f} MB). "
                          "The maps now work without internet.")
