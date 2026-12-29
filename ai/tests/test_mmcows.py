"""MmCows adapter and real-data evaluation, on tiny made-up files in the MmCows layout
(the real dataset is not in the repository)."""
import numpy as np
import pandas as pd
import pytest

from ai import evaluate_mmcows as EM
from ai import mmcows

T0 = 1_690_000_200  # 2023-07-22 04:30 UTC, a multiple of 10 min


def write_cow(root, cow, minutes=60, walk_cm_per_15s=20.0, temp=38.5):
    cbt = root / "main_data" / "cbt"
    uwb = root / "main_data" / "uwb" / f"T{cow}"
    cbt.mkdir(parents=True, exist_ok=True)
    uwb.mkdir(parents=True, exist_ok=True)
    ts = T0 + 60 * np.arange(minutes + 1)
    pd.DataFrame({"timestamp": ts.astype(float), "temperature_C": temp}).to_csv(cbt / f"C{cow}.csv", index=False)
    ts15 = T0 + 15 * np.arange(4 * minutes + 1)
    x = 100.0 + walk_cm_per_15s * np.arange(len(ts15))  # walks in a straight line
    pd.DataFrame({"timestamp": ts15.astype(float), "coord_x_cm": x, "coord_y_cm": 50.0,
                  "coord_z_cm": 120.0}).to_csv(uwb / f"T{cow}_0722.csv", index=False)


def test_load_builds_ten_minute_rows_in_project_format(tmp_path):
    write_cow(tmp_path, "01", walk_cm_per_15s=20.0, temp=38.5)
    write_cow(tmp_path, "02", walk_cm_per_15s=0.0, temp=39.0)
    df = mmcows.load(tmp_path, cows=("01", "02"))
    assert list(df.columns) == ["animal", "ts", "lat", "lon", "temp_c", "activity", "heart_rate", "simulated"]
    assert set(df["animal"]) == {"C01", "C02"} and not df["simulated"].any()
    assert df["heart_rate"].isna().all()                    # not in the dataset
    assert (df["ts"].dt.minute % 10 == 0).all()             # 10-minute steps
    c1 = df[df["animal"] == "C01"].dropna(subset=["activity"])
    assert c1["activity"].iloc[-1] == pytest.approx(8.0, rel=0.05)  # 0.8 m/min x 10 min
    c2 = df[df["animal"] == "C02"]
    assert (c2["temp_c"] == 39.0).all() and (c2["activity"].dropna() == 0).all()


def test_uwb_glitch_is_not_counted_as_walking(tmp_path):
    write_cow(tmp_path, "01", walk_cm_per_15s=0.0)
    f = tmp_path / "main_data" / "uwb" / "T01" / "T01_0722.csv"
    d = pd.read_csv(f)
    d.loc[100, "coord_x_cm"] = 5000.0                       # one 49 m jump and back
    d.to_csv(f, index=False)
    df = mmcows.load(tmp_path, cows=("01",))
    assert df["activity"].dropna().max() < 1.0


def test_added_illness_changes_only_that_cow_during_its_episode():
    ts = pd.date_range("2023-07-22", periods=400, freq="10min", tz="UTC")
    test = pd.concat([pd.DataFrame({"animal": a, "ts": ts, "lat": 40.0, "lon": -86.0, "temp_c": 38.5,
                                    "activity": 2.0, "heart_rate": np.nan, "simulated": False})
                      for a in ("C01", "C02")], ignore_index=True)
    sick, episodes = EM.add_illness(test, "C01", "fever", ts[0])
    assert [e[2] for e in episodes] == [30, 180, 330]       # each fits with its grace period
    start = episodes[0][0]
    c1 = sick[(sick["animal"] == "C01") & (sick["ts"] >= start)].iloc[: EM.EPISODE_TICKS]
    assert c1["temp_c"].iloc[-1] == pytest.approx(40.0) and c1["activity"].iloc[-1] == pytest.approx(1.2)
    assert (sick[sick["animal"] == "C02"]["temp_c"] == 38.5).all()
    assert sick[(sick["animal"] == "C01") & (sick["ts"] < start)]["temp_c"].eq(38.5).all()
