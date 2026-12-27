"""Tests of the ai package alone (no Django). Data come from the simulator (marked simulated)."""
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from ai import features as F
from ai import evaluate as E
from ai.autoencoder import AutoencoderModel
from ai.iforest import IsolationForestModel
from ai.registry import latest_version, load_latest, new_model, save_as_latest
from simulator.generator import HerdGenerator
from simulator.herd import generate_herd

END = datetime(2026, 12, 1, tzinfo=timezone.utc)
HISTORY_DAYS = 7
HERD = generate_herd(size=10)
TAG = {a["device_id"]: a["tag"] for a in HERD}


def to_rows(messages):
    return [{"animal": TAG[m["device_id"]], "ts": m["ts"], "lat": m["lat"], "lon": m["lon"],
             "temp_c": m["temp_c"], "activity": m["activity"], "heart_rate": m["heart_rate"],
             "simulated": m["simulated"]} for m in messages]


def fresh_generator():
    g = HerdGenerator(HERD, 46.0, 2.0, seed=3)
    history = [r for tick in g.history(END, days=HISTORY_DAYS) for r in to_rows(tick)]
    return g, pd.DataFrame(history)


@pytest.fixture(scope="module", params=[IsolationForestModel, AutoencoderModel],
                ids=["iforest", "autoencoder"])
def trained(request):
    _g, history = fresh_generator()
    model = request.param()
    model.fit(history, threshold_quantile=0.995)
    return model, history


def run(model, kind, ticks, only_at=None):
    """Continue the history with `ticks` new ticks; animal 0007 gets anomaly `kind`
    (at every tick, or only at tick index `only_at`). Returns 0007's flags and reasons."""
    g, ctx = fresh_generator()
    ts, flags, reasons = END, [], []
    for i in range(ticks):
        ts += timedelta(minutes=10)
        active = kind if kind and (only_at is None or i == only_at) else None
        new = pd.DataFrame(to_rows(g.tick(ts, {"0007": active} if active else {})))
        ctx = pd.concat([ctx.tail(400), new], ignore_index=True)
        result = model.score(ctx)
        pos = list(result.index).index(ctx.index[ctx["animal"].eq("0007")][-1])
        flags.append(bool(result.is_anomaly[pos]))
        reasons.append(result.reasons[pos])
    return flags, reasons


def test_rolling_median_ignores_one_isolated_peak():
    ts = pd.date_range(END, periods=5, freq="10min")
    df = pd.DataFrame({"animal": "0007", "ts": ts, "lat": 46.0, "lon": 2.0,
                       "temp_c": [38.5, 38.5, 41.5, 38.5, 38.5],
                       "activity": 0.15, "heart_rate": 60})
    med = F.rolling_medians(df)["med_temp_c"].tolist()
    assert max(med) == 38.5


def test_baselines_are_per_animal_and_day_block_with_mad_floor(trained):
    model, _ = trained
    b = model.baselines["0007"]
    assert set(b) == {"0", "1", "2", "3"}  # four 6-hour blocks
    for block in b.values():
        assert block["temp_c"]["mad"] >= F.MAD_FLOOR["temp_c"]
        assert block["temp_c"]["n"] >= F.MIN_BASELINE_ROWS


def test_distance_to_herd_in_metres():
    ts = pd.Timestamp(END)
    df = pd.DataFrame({"animal": ["a", "b", "c", "d"], "ts": [ts] * 4,
                       "lat": [46.0, 46.0, 46.0, 46.009], "lon": [2.0] * 4,
                       "temp_c": 38.5, "activity": 0.15, "heart_rate": 60})
    d = F.distance_to_herd(df)
    assert d.iloc[3] == pytest.approx(1000.8, abs=2)  # 0.009 deg of latitude
    assert d.iloc[0] == pytest.approx(0, abs=1e-6)


def test_animal_without_baseline_is_not_scored(trained):
    model, history = trained
    df = pd.concat([history.tail(50), history.tail(3).assign(animal="9999")], ignore_index=True)
    result = model.score(df)
    assert sorted(result.skipped) == [50, 51, 52]
    assert not set(result.skipped) & set(result.index)


def test_normal_data_is_rarely_flagged(trained):
    flags, _ = run(trained[0], None, 30)
    assert sum(flags) <= 1


def test_fever_is_flagged_on_consecutive_readings_with_reason(trained):
    flags, reasons = run(trained[0], "fever", 8)
    assert all(flags[3:])  # ramp is complete after 3 ticks
    assert "temperature high" in reasons[-1]


def test_single_spike_is_not_flagged(trained):
    flags, _ = run(trained[0], "spike", 8, only_at=3)
    assert not any(flags)


def test_isolation_far_from_herd_is_flagged(trained):
    flags, reasons = run(trained[0], "isolation", 15)
    assert all(flags[-5:])  # 600-900 m from the herd
    assert "distance to herd high" in reasons[-1]


def test_sustained_inactivity_is_flagged_with_reason(trained):
    flags, reasons = run(trained[0], "inactivity", 10)
    assert all(flags[-5:])
    assert "activity low" in reasons[-1]


def test_save_load_and_latest_pointer(trained, tmp_path):
    model, history = trained
    path = save_as_latest(model, tmp_path)
    assert latest_version(tmp_path) == model.version == path.name
    loaded = load_latest(tmp_path)
    a, b = model.score(history.tail(60)), loaded.score(history.tail(60))
    assert np.allclose(a.score, b.score)
    assert loaded.meta["trained_on_simulated"] is True


def test_not_enough_data_to_train():
    _g, history = fresh_generator()
    with pytest.raises(ValueError, match="not enough data"):
        IsolationForestModel().fit(history.head(30))


def test_unknown_model_name():
    with pytest.raises(ValueError, match="unknown AI_MODEL"):
        new_model("magic")


def test_models_saved_before_the_inactivity_check_still_load(trained, tmp_path):
    model, history = trained
    save_as_latest(model, tmp_path)
    meta_path = tmp_path / model.version / "meta.json"
    import json
    meta = json.loads(meta_path.read_text())
    del meta["inactivity_margin"]
    meta_path.write_text(json.dumps(meta))
    assert load_latest(tmp_path).score(history.tail(30)).score.size > 0


def test_evaluation_alert_rule_replay():
    # 3 in a row -> alert; further anomalies within 6 h belong to the same alert
    flags = [True, True, False, True, True, True, True] + [False] * 10 + [True] * 3
    assert E._alerts(flags) == [5]
    flags = [True] * 3 + [False] * (E.MERGE_GAP_TICKS + 2) + [True] * 3
    assert E._alerts(flags) == [2, len(flags) - 1]


def test_evaluation_schedule_one_illness_per_animal():
    episodes = E._schedule(generate_herd(E.HERD_SIZE))
    illness = [e for e in episodes if e.kind != "spike"]
    assert len({e.tag for e in illness}) == len(illness) == 15
    assert max(e.end for e in episodes) < E.TEST_DAYS * E.TICKS_PER_DAY


def test_missing_gps_does_not_emit_distance_low_reason(trained):
    model, history = trained
    sample = history.tail(40).copy()
    last_idx = sample[sample["animal"] == "0007"].index[-1]
    sample.loc[last_idx, ["lat", "lon"]] = [np.nan, np.nan]
    res = model.score(sample)
    pos = list(res.index).index(last_idx)
    assert "distance to herd low" not in res.reasons[pos]


def test_missing_sensor_reading_stays_nan_not_carried_forward():
    ts = pd.date_range(END, periods=4, freq="10min")
    df = pd.DataFrame({"animal": "0007", "ts": ts, "lat": 46.0, "lon": 2.0,
                       "temp_c": [38.5, 38.5, np.nan, 38.5],
                       "activity": 0.15, "heart_rate": 60})
    med = F.rolling_medians(df)["med_temp_c"]
    assert pd.isna(med.iloc[2]) and med.iloc[3] == 38.5


def test_distance_to_herd_handles_duplicate_index():
    ts = pd.Timestamp(END)
    df = pd.DataFrame({"animal": ["a", "b"], "ts": [ts, ts],
                       "lat": [46.0, 46.009], "lon": [2.0, 2.0],
                       "temp_c": 38.5, "activity": 0.15, "heart_rate": 60}, index=[0, 0])
    d = F.distance_to_herd(df)
    assert len(d) == 2 and d.notna().all()


def test_constant_training_feature_does_not_cause_false_anomalies():
    _g, history = fresh_generator()
    history = history.assign(heart_rate=np.nan)
    for cls in (IsolationForestModel, AutoencoderModel):
        model = cls()
        model.fit(history, threshold_quantile=0.995)
        test_df = history.tail(40).copy()
        test_df["heart_rate"] = 65.0
        res = model.score(test_df)
        assert not all(res.is_anomaly)
