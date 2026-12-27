import uuid
from datetime import datetime, timedelta, timezone

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command

from geofence.models import FenceBreach, Pasture, validate_polygon
from geofence.rules import check_measurements
from telemetry.models import Measurement

T0 = datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc)
SQUARE = [[46.0, 2.0], [46.0, 2.01], [46.01, 2.01], [46.01, 2.0]]
INSIDE, OUTSIDE = (46.005, 2.005), (46.02, 2.005)


def reading(collar, minute, pos):
    return Measurement.objects.create(
        message_id=uuid.uuid4(), collar=collar, animal=collar.animal, ts=T0 + timedelta(minutes=minute),
        lat=pos[0], lon=pos[1], temp_c=38.5, activity=0.1, heart_rate=60, battery_pct=80, simulated=True)


def feed(collar, positions, start=0):
    ids = [reading(collar, start + 10 * i, p).pk for i, p in enumerate(positions)]
    return check_measurements(ids)


def test_point_in_polygon():
    p = Pasture(name="p", polygon=SQUARE)
    assert p.contains(*INSIDE) and not p.contains(*OUTSIDE)
    with pytest.raises(ValidationError):
        validate_polygon([[46, 2], [46, 3]])
    with pytest.raises(ValidationError):
        validate_polygon([[46, 2], [46, 3], [99, 2]])


@pytest.mark.django_db
def test_no_pasture_no_check(collar):
    assert feed(collar, [OUTSIDE] * 3) == []


@pytest.mark.django_db
def test_one_gps_jump_is_ignored(collar):
    Pasture.objects.create(name="North", polygon=SQUARE)
    feed(collar, [INSIDE, OUTSIDE, INSIDE, INSIDE])
    assert not FenceBreach.objects.exists()


@pytest.mark.django_db
def test_two_outside_open_one_breach_one_sms_then_close_when_back(collar, capsys, django_capture_on_commit_callbacks):
    Pasture.objects.create(name="North", polygon=SQUARE)
    with django_capture_on_commit_callbacks(execute=True):
        feed(collar, [INSIDE, OUTSIDE, OUTSIDE, OUTSIDE])
    breach = FenceBreach.objects.get()
    assert breach.is_open and breach.opened_at == T0 + timedelta(minutes=10)
    assert breach.last_outside_at == T0 + timedelta(minutes=30) and breach.sms_sent_at
    assert "[SIMULATED] Fence alert: animal #0007 (Daisy) is outside the pasture" in capsys.readouterr().out
    feed(collar, [INSIDE], start=40)          # one reading back inside: still open
    assert FenceBreach.objects.get().is_open
    feed(collar, [INSIDE], start=50)          # two in a row: closed automatically
    assert not FenceBreach.objects.get().is_open


@pytest.mark.django_db
def test_ingest_runs_the_fence_check(api, collar, make_message):
    Pasture.objects.create(name="North", polygon=SQUARE)
    for minutes in (3, 2):
        ts = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
        api.post("/api/telemetry/", make_message(ts=ts, lat=OUTSIDE[0], lon=OUTSIDE[1]), format="json")
    assert FenceBreach.objects.filter(closed_at__isnull=True).count() == 1


@pytest.mark.django_db
def test_demo_pasture_command():
    call_command("create_demo_pasture", "--lat", "46.0", "--lon", "2.0", "--half-size-m", "450")
    p = Pasture.objects.get(name="Demo pasture")
    assert p.contains(46.0, 2.0) and not p.contains(46.006, 2.0)  # 667 m north: outside
    call_command("create_demo_pasture", "--lat", "46.0", "--lon", "2.0")
    assert Pasture.objects.count() == 1  # updated, not duplicated


@pytest.mark.django_db
def test_polygon_rejects_booleans_and_sms_uses_breach_simulated_and_blank_name(collar):
    with pytest.raises(ValidationError):
        validate_polygon([[True, 2.0], [46.0, 2.0], [46.01, 2.01]])
    Pasture.objects.create(name="North", polygon=SQUARE)
    collar.animal.name = ""
    collar.animal.save(update_fields=["name"])
    m1 = reading(collar, 0, OUTSIDE)
    m2 = Measurement.objects.create(
        message_id=uuid.uuid4(), collar=collar, animal=collar.animal, ts=T0 + timedelta(minutes=10),
        lat=OUTSIDE[0], lon=OUTSIDE[1], temp_c=38.5, activity=0.1, heart_rate=60, battery_pct=80, simulated=False)
    check_measurements([m1.pk, m2.pk])
    breach = FenceBreach.objects.get()
    assert breach.simulated is True
    assert breach.sms_text.startswith("[SIMULATED] Fence alert: animal #0007 is outside")
    assert "()" not in breach.sms_text
