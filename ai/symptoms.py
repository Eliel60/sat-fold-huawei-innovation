"""Symptom AI: learn, from REAL examined cases with a lab result, which signs point to a disease.

Input: the cases exported by `python backend\\manage.py export_cases --out cases.csv` (one row per
examined alert: collar_*, farmer_*, vet_* sign columns, lab_<disease> labels). No Django import.

The model is trained only when there are enough real lab results (MIN_POSITIVE positives AND
MIN_NEGATIVE negatives, MIN_CASES labelled cases; a rule of thumb for a small logistic model).
Below that, `train` refuses: the guide keeps using its rules (backend/exam/knowledge.py). A trained
model is a REPORT for a vet to read (which signs weigh, how it compares with the rules, measured
by cross-validation); it never replaces the guide automatically.

    python -m ai.symptoms cases.csv --label fmd
    python -m ai.symptoms cases.csv --label fmd --allow-simulated   # pipeline test only, NOT a result
"""
import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

MIN_POSITIVE = 10
MIN_NEGATIVE = 10
MIN_CASES = 50


class NotEnoughData(Exception):
    """Too few real lab-confirmed cases to train anything honest."""


def load_cases(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _num(v):
    if v in (None, "", "None"):
        return None
    if v in ("True", "False"):
        return 1.0 if v == "True" else 0.0
    return float(v)


def sign_codes(rows):
    return sorted({k[len("collar_"):] for k in rows[0] if k.startswith("collar_")}) if rows else []


def features(rows):
    """One value per sign: seen by the farmer or the vet (yes 1, not sure 0.5, no / not asked 0),
    or measured by the collar. Returns (X, names)."""
    codes = sign_codes(rows)
    X = np.zeros((len(rows), len(codes)))
    for i, r in enumerate(rows):
        for j, c in enumerate(codes):
            vals = [_num(r.get(f"{src}_{c}")) for src in ("collar", "farmer", "vet")]
            X[i, j] = max([v for v in vals if v is not None] or [0.0])
    return X, codes


def labelled(rows, label, allow_simulated=False):
    out = [r for r in rows if _num(r.get(f"lab_{label}")) is not None
           and (allow_simulated or _num(r.get("simulated")) != 1.0)]
    y = np.array([int(_num(r[f"lab_{label}"])) for r in out])
    return out, y


def check_ready(y):
    pos, neg = int((y == 1).sum()), int((y == 0).sum())
    if pos < MIN_POSITIVE or neg < MIN_NEGATIVE or len(y) < MIN_CASES:
        raise NotEnoughData(
            f"{len(y)} labelled case(s): {pos} positive, {neg} negative. Need at least "
            f"{MIN_POSITIVE} positive, {MIN_NEGATIVE} negative and {MIN_CASES} in all "
            "(real cases only). Keep using the guide's rules and keep recording exams and lab results.")
    return pos, neg


def train(rows, label="fmd", allow_simulated=False, seed=0):
    rows, y = labelled(rows, label, allow_simulated)
    pos, neg = check_ready(y)
    X, names = features(rows)
    model = LogisticRegression(class_weight="balanced", max_iter=2000)
    k = min(5, pos, neg)
    cv = StratifiedKFold(n_splits=k, shuffle=True, random_state=seed)
    prob = cross_val_predict(model, X, y, cv=cv, method="predict_proba")[:, 1]
    pred = prob >= 0.5
    report = {
        "label": label, "cases": len(y), "positive": pos, "negative": neg, "folds": k,
        "simulated_used": bool(allow_simulated and any(_num(r.get("simulated")) == 1.0 for r in rows)),
        "model": {"auc": float(roc_auc_score(y, prob)),
                  "sensitivity": float(pred[y == 1].mean()), "specificity": float(1 - pred[y == 0].mean())},
    }
    if label == "fmd":   # the farmer rule to beat: "Call the vet now"
        now = np.array([r.get("farmer_level") == "now" for r in rows])
        asked = np.array([bool(r.get("farmer_level")) for r in rows])
        if asked.any():
            yy, nn = y[asked], now[asked]
            report["farmer_rule"] = {
                "cases": int(asked.sum()),
                "sensitivity": float(nn[yy == 1].mean()) if (yy == 1).any() else None,
                "specificity": float(1 - nn[yy == 0].mean()) if (yy == 0).any() else None}
    model.fit(X, y)
    report["weights"] = sorted(({"sign": n, "weight": round(float(w), 3)}
                                for n, w in zip(names, model.coef_[0])), key=lambda d: -abs(d["weight"]))
    return model, names, report


def save(model, names, report, out_dir):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    d = Path(out_dir) / f"symptoms-{report['label']}-{stamp}"
    d.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "signs": names}, d / "model.joblib")
    (d / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cases")
    ap.add_argument("--label", default="fmd")
    ap.add_argument("--out", default="models/symptoms")
    ap.add_argument("--allow-simulated", action="store_true",
                    help="use simulated cases: to test the pipeline only, the numbers mean nothing")
    a = ap.parse_args(argv)
    try:
        model, names, report = train(load_cases(a.cases), a.label, a.allow_simulated)
    except NotEnoughData as exc:
        print(f"Not trained: {exc}")
        return 2
    d = save(model, names, report, a.out)
    if report["simulated_used"]:
        print("SIMULATED CASES USED: pipeline test only, these numbers are NOT a result.")
    m = report["model"]
    print(f"{report['label']}: {report['cases']} cases ({report['positive']} positive), "
          f"{report['folds']}-fold cross-validation: AUC {m['auc']:.2f}, "
          f"sensitivity {m['sensitivity']:.2f}, specificity {m['specificity']:.2f}")
    if "farmer_rule" in report:
        r = report["farmer_rule"]
        print(f"farmer rule 'Call the vet now' on {r['cases']} cases: sensitivity {r['sensitivity']}, "
              f"specificity {r['specificity']}")
    print("signs that weigh most:", ", ".join(f"{w['sign']} {w['weight']:+}" for w in report["weights"][:6]))
    print(f"saved in {d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
