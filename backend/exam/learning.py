"""Learning loop: every checked alert becomes a case the symptom AI can learn from later.

A case = what the collar measured + what the farmer answered (the features), and what the vet
found, as the farmer wrote it when closing the alert (the labels). Today the farmer check uses
rules (knowledge.py); a model is trained only on REAL cases the vet named, and only once there
are enough of them (`readiness`). Until then this module measures how well the rules do against
what the vet found, which is itself the first useful result.

Labels per disease: 1 = the vet found it; 0 = the vet found another illness, or the farmer closed
the alert as a false alarm; None = not known (still open, or "she is fine now" without a vet).

Nothing here changes the guide automatically: a trained model is a report for a person to read
(ai/symptoms.py). DATA_CONTRACT §14.
"""
import re

from alerts.models import FMD_RE, Alert

from . import knowledge as K
from .models import ClinicalExam

# Diseases what the vet found is sorted by (the cattle diseases WOAH lists as looking like
# foot-and-mouth disease, plus IBR, BVD and malignant catarrhal fever).
DISEASE_NAMES = {
    "fmd": "Foot-and-mouth disease", "vs": "Vesicular stomatitis",
    "bvd": "Bovine viral diarrhoea / mucosal disease", "ibr": "Infectious bovine rhinotracheitis",
    "bt": "Bluetongue", "ehd": "Epizootic haemorrhagic disease", "mammillitis": "Bovine mammillitis",
    "bps": "Bovine papular stomatitis", "mcf": "Malignant catarrhal fever",
}
# What the vet found (Alert.vet_finding, free text) -> disease id.
DISEASE_RE = {
    "fmd": FMD_RE,
    "vs": re.compile(r"vesicular\s+stomatitis|\bvsv?\b", re.I),
    "bvd": re.compile(r"\bbvdv?\b|viral\s+diarrh|mucosal\s+disease", re.I),
    "ibr": re.compile(r"\bibr\b|rhinotracheitis|\bbohv-?1\b", re.I),
    "bt": re.compile(r"blue\s*tongue|\bbtv\b", re.I),
    "ehd": re.compile(r"\behdv?\b|epizootic\s+ha?emorrhagic", re.I),
    "mammillitis": re.compile(r"mammillitis|\bbohv-?2\b", re.I),
    "bps": re.compile(r"papular\s+stomatitis|\bbpsv\b", re.I),
    "mcf": re.compile(r"catarrhal\s+fever|\bmcf\b|\bovhv-?2\b", re.I),
}
LABELS = list(DISEASE_RE)

# Before training anything: at least this many positive AND negative cases for a disease,
# and this many labelled cases in all (a rule of thumb; real cases only). Same numbers as ai/.
from ai.symptoms import MIN_CASES, MIN_NEGATIVE, MIN_POSITIVE  # noqa: E402


def diseases_named(text):
    return [d for d, rx in DISEASE_RE.items() if rx.search(text or "")]


def vet_labels(alert):
    """{disease: 1 (the vet found it), 0 (not it), None (not known)}."""
    if alert.status == Alert.VET_FOUND:
        found = set(diseases_named(alert.vet_finding))
        return {d: int(d in found) for d in LABELS}
    if alert.status == Alert.FALSE_ALARM:
        return {d: 0 for d in LABELS}
    return {d: None for d in LABELS}


def _farmer_value(check, code):
    """1 yes, 0.5 not sure, 0 no, None not asked or not answered."""
    if check is None:
        return None
    if code in check.signs:
        return 1.0
    if code in check.unsure:
        return 0.5
    if code in check.absent:
        return 0.0
    return None


def case_of(alert):
    """One alert as a case (a dict of plain values), or None if nobody checked her."""
    check = next((e for e in alert.exams.all() if e.kind == ClinicalExam.FARMER), None)   # newest first
    if check is None:
        return None
    measured = set(K.measured_signs(alert))
    row = {
        "alert_id": alert.pk, "animal": alert.animal.tag, "opened_at": alert.opened_at.isoformat(),
        "outcome": alert.status, "vet_finding": alert.vet_finding, "simulated": alert.simulated,
        "farmer_level": (check.result or {}).get("level"),
    }
    for code in K.SIGNS:
        row[f"collar_{code}"] = 1 if code in measured else 0
        row[f"farmer_{code}"] = _farmer_value(check, code)
    for d, v in vet_labels(alert).items():
        row[f"vet_{d}"] = v
    return row


def build_cases(alerts=None):
    qs = alerts if alerts is not None else Alert.objects.all()
    qs = qs.select_related("animal").prefetch_related("exams").order_by("opened_at")
    return [c for c in (case_of(a) for a in qs) if c is not None]


def readiness(cases):
    """Per disease: labelled cases, positives, negatives, and whether a model may be trained.
    Simulated cases never count."""
    real = [c for c in cases if not c["simulated"]]
    out = []
    for d in LABELS:
        vals = [c[f"vet_{d}"] for c in real if c[f"vet_{d}"] is not None]
        pos, neg = sum(v == 1 for v in vals), sum(v == 0 for v in vals)
        out.append({"disease": d, "name": DISEASE_NAMES[d], "labelled": len(vals),
                    "positive": pos, "negative": neg,
                    "ready": pos >= MIN_POSITIVE and neg >= MIN_NEGATIVE and len(vals) >= MIN_CASES})
    return out


def rule_check(cases, include_simulated=False):
    """How the farmer check's RULES did against the vet, on cases with an FMD label: was "Call
    the vet now" given when the vet found foot-and-mouth disease, and not given otherwise?"""
    pool = [c for c in cases if include_simulated or not c["simulated"]]
    farmer = {"tp": 0, "fn": 0, "fp": 0, "tn": 0}
    for c in pool:
        if c["vet_fmd"] is None or not c["farmer_level"]:
            continue
        now = c["farmer_level"] == "now"
        key = ("tp" if now else "fn") if c["vet_fmd"] == 1 else ("fp" if now else "tn")
        farmer[key] += 1
    pos, neg = farmer["tp"] + farmer["fn"], farmer["fp"] + farmer["tn"]
    return {
        "farmer": {**farmer, "positives": pos, "negatives": neg,
                   "sensitivity": farmer["tp"] / pos if pos else None,     # FMD cases sent "now"
                   "specificity": farmer["tn"] / neg if neg else None},    # non-FMD not sent "now"
        "simulated_included": include_simulated,
    }


def learning_summary():
    cases = build_cases()
    real = [c for c in cases if not c["simulated"]]
    return {
        "cases": len(cases), "real": len(real), "simulated": len(cases) - len(real),
        "with_farmer_check": len(real),
        "with_vet_finding": sum(any(c[f"vet_{d}"] is not None for d in LABELS) for c in real),
        "readiness": readiness(cases),
        "rules": rule_check(cases),
        "min": {"positive": MIN_POSITIVE, "negative": MIN_NEGATIVE, "cases": MIN_CASES},
    }
