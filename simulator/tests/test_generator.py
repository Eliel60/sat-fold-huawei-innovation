import math
from datetime import datetime, timedelta, timezone

from simulator.generator import HerdGenerator
from simulator.herd import generate_herd

T0 = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)


def make(seed=42, size=5):
    return HerdGenerator(generate_herd(size, seed), 46.0, 2.0, seed=seed)


def distance_m(a, b):
    dy = (a["lat"] - b["lat"]) * 111_320
    dx = (a["lon"] - b["lon"]) * 111_320 * math.cos(math.radians(46.0))
    return math.hypot(dx, dy)


def test_same_seed_same_history():
    h1 = [m for tick in make().history(T0, days=1) for m in tick]
    h2 = [m for tick in make().history(T0, days=1) for m in tick]
    assert h1 == h2
    assert len(h1) == 5 * (144 + 1)


def test_messages_are_simulated_and_in_range():
    for tick in make().history(T0, days=2):
        for m in tick:
            assert m["simulated"] is True and m["schema_version"] == 1
            assert 30 <= m["temp_c"] <= 45 and 0 <= m["activity"] <= 4
            assert 20 <= m["heart_rate"] <= 250 and 0 <= m["battery_pct"] <= 100


def test_message_ids_are_unique():
    ids = [m["message_id"] for tick in make().history(T0, days=1) for m in tick]
    assert len(ids) == len(set(ids))


def test_fever_raises_temperature_after_ramp():
    gen = make()
    normal = [gen.tick(T0 + timedelta(minutes=10 * i))[0]["temp_c"] for i in range(20)]
    fever = [gen.tick(T0 + timedelta(minutes=10 * i), {"0001": "fever"})[0]["temp_c"] for i in range(20, 26)]
    assert min(fever[3:]) > max(normal) + 0.8


def test_spike_affects_one_reading_only_once_removed():
    gen = make()
    base = gen.tick(T0)[0]["temp_c"]
    spiked = gen.tick(T0 + timedelta(minutes=10), {"0001": "spike"})[0]["temp_c"]
    after = gen.tick(T0 + timedelta(minutes=20))[0]["temp_c"]
    assert spiked > base + 2 and abs(after - base) < 1


def test_isolation_moves_animal_away_from_herd():
    gen = make()
    for i in range(15):
        msgs = gen.tick(T0 + timedelta(minutes=10 * i), {"0001": "isolation"})
    others = msgs[1:]
    centre = {"lat": sum(m["lat"] for m in others) / 4, "lon": sum(m["lon"] for m in others) / 4}
    assert distance_m(msgs[0], centre) > 500


def test_collar_faults_low_battery_and_offline():
    gen = make()
    msgs = gen.tick(T0, {"0001": "low-battery", "0002": "offline"})
    by_device = {m["device_id"]: m for m in msgs}
    assert by_device["COL-0001"]["battery_pct"] <= 12
    assert "COL-0002" not in by_device and len(msgs) == 4
    cleared = gen.tick(T0 + timedelta(minutes=10), {})
    by_device_after = {m["device_id"]: m for m in cleared}
    assert by_device_after["COL-0001"]["battery_pct"] > 50


def test_switching_anomaly_resets_isolation_and_iso_z_normalizes_timezone():
    gen = make()
    for i in range(10):
        gen.tick(T0 + timedelta(minutes=10 * i), {"0001": "isolation"})
    msgs = gen.tick(T0 + timedelta(minutes=100), {"0001": "fever"})
    others = msgs[1:]
    centre = {"lat": sum(m["lat"] for m in others) / 4, "lon": sum(m["lon"] for m in others) / 4}
    assert distance_m(msgs[0], centre) < 300
    tz_plus2 = timezone(timedelta(hours=2))
    msg = gen.tick(datetime(2026, 12, 24, 14, 0, tzinfo=tz_plus2))[0]
    assert msg["ts"] == "2026-12-24T12:00:00Z"
