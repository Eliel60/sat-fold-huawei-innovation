"""Symptom AI trainer. The cases below are SYNTHETIC, made up in the test to check the code runs;
they say nothing about real performance."""
import csv

import numpy as np
import pytest

from ai import symptoms as S

SIGNS = ["mouth_vesicles", "fever", "diarrhoea"]


def synthetic(n_pos, n_neg, simulated=False, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for label, n in ((1, n_pos), (0, n_neg)):
        for _ in range(n):
            r = {"simulated": str(simulated), "farmer_level": "now" if label else "today"}
            for c in SIGNS:
                r[f"collar_{c}"] = "0"
                r[f"vet_{c}"] = ""
                r[f"farmer_{c}"] = ""
            r["farmer_mouth_vesicles"] = "1.0" if (label and rng.random() < 0.9) or (not label and rng.random() < 0.1) else "0.0"
            r["collar_fever"] = str(int(rng.random() < 0.5))
            r["vet_fmd"] = str(label)
            rows.append(r)
    return rows


def test_refuses_with_too_few_cases():
    with pytest.raises(S.NotEnoughData, match="Need at least 10 positive"):
        S.train(synthetic(5, 30))


def test_simulated_cases_are_left_out_by_default():
    with pytest.raises(S.NotEnoughData, match="0 labelled"):
        S.train(synthetic(30, 30, simulated=True))


def test_trains_and_reports_on_enough_cases(tmp_path):
    model, names, report = S.train(synthetic(30, 30))
    assert report["cases"] == 60 and report["folds"] == 5
    assert report["weights"][0]["sign"] == "mouth_vesicles" and report["weights"][0]["weight"] > 0
    assert report["model"]["auc"] > 0.8 and "farmer_rule" in report
    d = S.save(model, names, report, tmp_path)
    assert (d / "model.joblib").is_file() and (d / "report.json").is_file()


def test_cli_says_not_trained(tmp_path, capsys):
    rows = synthetic(3, 3)
    path = tmp_path / "cases.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    assert S.main([str(path), "--out", str(tmp_path)]) == 2
    assert "Not trained" in capsys.readouterr().out
