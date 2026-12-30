"""Maps without internet (LoRa farm): the offline map file, its download area, moving the demo farm."""
import uuid

import pytest
from django.core.management import call_command
from django.utils import timezone

from alerts.models import Alert
from geofence.management.commands.download_offline_map import farm_bbox
from geofence.models import Pasture
from telemetry.models import Measurement


@pytest.fixture
def logged_in(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("f", password="pw-for-tests"))
    return client


@pytest.fixture
def map_file(settings, tmp_path):
    f = tmp_path / "farm.pmtiles"
    f.write_bytes(bytes(range(256)) * 4)          # 1024 bytes
    settings.OFFLINE_MAP_FILE = f
    return f


def test_maps_point_to_the_offline_file_only_when_it_exists(logged_in, settings, tmp_path, map_file):
    page = logged_in.get("/map/").content.decode()
    assert 'data-offline-map="/map/farm.pmtiles?v=' in page and "protomaps-leaflet.js" in page
    assert 'data-offline-map="/map/farm.pmtiles?v=' in logged_in.get("/outbreak/").content.decode()
    settings.OFFLINE_MAP_FILE = tmp_path / "missing.pmtiles"
    assert 'data-offline-map=""' in logged_in.get("/map/").content.decode()
    assert logged_in.get("/map/farm.pmtiles").status_code == 404


def test_offline_file_is_served_in_parts(logged_in, map_file):
    r = logged_in.get("/map/farm.pmtiles", HTTP_RANGE="bytes=0-15")
    assert r.status_code == 206 and r.content == bytes(range(16))
    assert r["Content-Range"] == "bytes 0-15/1024"
    r = logged_in.get("/map/farm.pmtiles", HTTP_RANGE="bytes=-4")        # last 4 bytes
    assert r.status_code == 206 and r.content == bytes([252, 253, 254, 255])
    r = logged_in.get("/map/farm.pmtiles", HTTP_RANGE="bytes=1000-5000")  # cut at the end
    assert r["Content-Range"] == "bytes 1000-1023/1024" and len(r.content) == 24
    assert logged_in.get("/map/farm.pmtiles", HTTP_RANGE="bytes=2000-").status_code == 416
    full = logged_in.get("/map/farm.pmtiles")
    assert full.status_code == 200 and b"".join(full.streaming_content) == map_file.read_bytes()


def test_offline_file_needs_login(client, map_file):
    assert client.get("/map/farm.pmtiles").status_code == 302


@pytest.mark.django_db
def test_download_area_covers_pastures_and_collars_with_margin(collar):
    Pasture.objects.create(name="Camp 1", polygon=[[-22.38, 18.68], [-22.38, 18.69], [-22.37, 18.69]])
    Measurement.objects.create(message_id=uuid.uuid4(), collar=collar, animal=collar.animal,
                               ts=timezone.now(), lat=-22.40, lon=18.70, simulated=True)
    min_lon, min_lat, max_lon, max_lat = farm_bbox(margin_km=0)
    assert (min_lon, min_lat, max_lon, max_lat) == (18.68, -22.40, 18.70, -22.37)
    min_lon, min_lat, _, _ = farm_bbox(margin_km=11.132)                 # 0.1 degree of latitude
    assert min_lat == pytest.approx(-22.50) and min_lon < 18.58


@pytest.mark.django_db
def test_download_area_needs_a_farm():
    from django.core.management.base import CommandError
    with pytest.raises(CommandError):
        farm_bbox(margin_km=5)


@pytest.mark.django_db
def test_move_simulated_farm_keeps_distances_and_real_data(collar):
    now = timezone.now()
    sim = Measurement.objects.create(message_id=uuid.uuid4(), collar=collar, animal=collar.animal, ts=now,
                                     lat=46.001, lon=2.0, simulated=True)
    real = Measurement.objects.create(message_id=uuid.uuid4(), collar=collar, animal=collar.animal, ts=now,
                                      lat=46.001, lon=2.0, simulated=False)
    alert = Alert.objects.create(animal=collar.animal, opened_at=now, last_anomaly_at=now, simulated=True,
                                 lat=46.0, lon=2.001)
    Pasture.objects.create(name="Demo pasture", polygon=[[46.0, 2.0], [46.0, 2.01], [46.01, 2.01]])
    call_command("move_simulated_farm", "--from-lat", "46.0", "--from-lon", "2.0",
                 "--lat", "-22.38", "--lon", "18.688")
    sim.refresh_from_db(); real.refresh_from_db(); alert.refresh_from_db()
    assert sim.lat == pytest.approx(-22.379) and sim.lon == pytest.approx(18.688)   # 111 m north kept
    assert (real.lat, real.lon) == (46.001, 2.0)                                     # real data untouched
    # 0.001 deg east at 46 N is 77 m; at 22 S it is 0.000750 deg
    assert alert.lon == pytest.approx(18.688 + 0.001 * 0.69466 / 0.92468, abs=1e-6)
    assert Pasture.objects.get().polygon[0] == [-22.38, 18.688]
