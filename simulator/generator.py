"""Generates DATA_CONTRACT §1 messages for a fictional herd, with optional injected anomalies."""
import math
import random
import uuid
from datetime import timedelta, timezone

ANOMALY_TYPES = ("fever", "inactivity", "isolation", "spike")
COLLAR_FAULTS = ("low-battery", "offline")  # collar problems, not animal anomalies
RAMP_TICKS = 3
METERS_PER_DEG_LAT = 111_320.0


def iso_z(dt):
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


class HerdGenerator:
    """Keeps per-animal state (position, battery, anomaly progress) across ticks."""

    def __init__(self, animals, farm_lat, farm_lon, seed=42):
        self.animals = animals
        self.farm_lat, self.farm_lon = farm_lat, farm_lon
        self.rng = random.Random(seed)
        self.herd_dx = self.herd_dy = 0.0  # herd centre offset from farm centre, metres
        self.state = {
            a["tag"]: {
                "dx": self.rng.uniform(-80, 80),
                "dy": self.rng.uniform(-80, 80),
                "battery": self.rng.uniform(70, 100),
                "anomaly_ticks": 0,
                "last_kind": None,
            }
            for a in animals
        }

    def _uuid(self):
        return str(uuid.UUID(int=self.rng.getrandbits(128), version=4))

    def _move(self):
        r = self.rng
        self.herd_dx = max(-250, min(250, self.herd_dx + r.gauss(0, 8)))
        self.herd_dy = max(-250, min(250, self.herd_dy + r.gauss(0, 8)))
        for s in self.state.values():
            s["dx"] = max(-150, min(150, s["dx"] + r.gauss(0, 6)))
            s["dy"] = max(-150, min(150, s["dy"] + r.gauss(0, 6)))

    def _position(self, dx, dy):
        lat = max(-90.0, min(90.0, self.farm_lat + (self.herd_dy + dy) / METERS_PER_DEG_LAT))
        cos_lat = max(math.cos(math.radians(self.farm_lat)), 1e-6)
        lon = self.farm_lon + (self.herd_dx + dx) / (METERS_PER_DEG_LAT * cos_lat)
        lon = ((lon + 180.0) % 360.0) - 180.0
        return round(lat, 6), round(lon, 6)

    def tick(self, ts, anomalies=None):
        """One message per animal at time `ts` (aware UTC datetime).

        `anomalies` maps tag -> anomaly type. Returns the list of messages.
        """
        anomalies = anomalies or {}
        self._move()
        hour = ts.hour + ts.minute / 60
        messages = []
        for a in self.animals:
            p, s, r = a["profile"], self.state[a["tag"]], self.rng
            daily = math.sin(2 * math.pi * (hour - 6 - p["activity_phase_h"]) / 24)
            temp = p["temp_c"] + 0.15 * daily + r.gauss(0, 0.08)
            activity = max(0.0, p["activity"] * (1 + 0.4 * daily) * r.lognormvariate(0, 0.15))
            hr = p["heart_rate"] + r.gauss(0, 3)
            dx, dy = s["dx"], s["dy"]

            kind = anomalies.get(a["tag"])
            if kind != s["last_kind"]:
                if s["last_kind"] == "low-battery" and "saved_battery" in s:
                    s["battery"] = s.pop("saved_battery")
                s["anomaly_ticks"] = 0
                s["away"] = 0.0
                s["last_kind"] = kind
            if kind:
                s["anomaly_ticks"] += 1
                k = min(1.0, s["anomaly_ticks"] / RAMP_TICKS)
                if kind == "fever":
                    temp += k * (1.5 + (p["temp_c"] - 38.2) / 0.6)  # +1.5 to +2.5 degC
                    activity *= 1 - 0.4 * k
                    hr *= 1 + 0.2 * k
                elif kind == "inactivity":
                    activity *= 1 - 0.6 * k
                elif kind == "isolation":
                    # walks away from the herd: > 500 m after about 10 ticks
                    s["away"] = min(s.get("away", 0.0) + k * 60, 900)
                    dx += s["away"]
                elif kind == "spike":
                    temp += 3.0  # one single abnormal reading
                elif kind == "low-battery":
                    s.setdefault("saved_battery", s["battery"])
                    s["battery"] = min(s["battery"], 12.0)
                elif kind == "offline":
                    continue  # the collar sends nothing

            s["battery"] = s["battery"] - 0.01 if s["battery"] > 5 else 100.0
            lat, lon = self._position(dx, dy)
            messages.append(
                {
                    "schema_version": 1,
                    "message_id": self._uuid(),
                    "device_id": a["device_id"],
                    "ts": iso_z(ts),
                    "lat": lat,
                    "lon": lon,
                    "temp_c": round(min(max(temp, 30.0), 45.0), 2),
                    "activity": round(min(activity, 4.0), 4),
                    "heart_rate": int(round(min(max(hr, 20), 250))),
                    "battery_pct": int(s["battery"]),
                    "simulated": True,
                }
            )
        return messages

    def history(self, end, days=14, step=timedelta(minutes=10)):
        """Yield ticks (lists of messages) from end - days to end, normal behaviour only."""
        t = end - timedelta(days=days)
        while t <= end:
            yield self.tick(t)
            t += step
