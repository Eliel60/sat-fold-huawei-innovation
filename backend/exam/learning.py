"""Learning loop: every examined alert becomes a case the symptom AI can learn from later.

A case = what the collar measured + what the farmer answered + what the vet ticked (the
features), and what the lab found + how the vet closed the alert (the labels). Today the guide
uses rules (knowledge.py); a model is trained only on REAL lab-confirmed cases, and only once
there are enough of them (`readiness`). Until then this module measures how well the rules do
against the lab, which is itself the first useful result.

Nothing here changes the guide automatically: a trained model is a report for a person to read
(ai/symptoms.py). DATA_CONTRACT §14.
"""
import re

from alerts.models import Alert
from lab.models import FMD_RE, LabSample

from . import knowledge as K
from .models import ClinicalExam

# What the lab looked for (LabSample.tested_for, free text) -> disease id of knowledge.DISEASES.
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

# Before training anything: at least this many positive AND negative lab results for a disease,
# and this many labelled cases in all (a rule of thumb; real cases only). Same numbers as ai/.
from ai.symptoms import MIN_CASES, MIN_NEGATIVE, MIN_POSITIVE  # noqa: E402


def diseases_tested(text):
    return [d for d, rx in DISEASE_RE.items() if rx.search(text or "")]


def lab_labels(samples):
    """{disease: 1 (a positive result), 0 (only negative results), None (not tested / pending)}."""
    out = {}
    for s in samples:
        if s.result not in (LabSample.POSITIVE, LabSample.NEGATIVE):
            continue
        for d in diseases_tested(s.tested_for):
            if s.result == LabSample.POSITIVE:
                out[d] = 1
            else:
                out.setdefault(d, 0)
    return {d: out.get(d) for d in LABELS}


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
    """One alert as a case (a dict of plain values), or None if nobody examined her."""
    exams = list(alert.exams.all())
    check = next((e for e in exams if e.kind == ClinicalExam.FARMER), None)   # newest first
    vet = next((e for e in exams if e.kind == ClinicalExam.VET), None)
    if check is None and vet is None:
        return None
    measured = set(K.measured_signs(alert))
    row = {
        "alert_id": alert.pk, "animal": alert.animal.tag, "opened_at": alert.opened_at.isoformat(),
        "outcome": alert.status, "simulated": alert.simulated,
        "has_farmer_check": check is not None, "has_vet_exam": vet is not None,
        "farmer_level": (check.result or {}).get("level") if check else None,
        "vet_top": ";".join(d["id"] for d in (vet.result or {}).get("diseases", [])[:3]) if vet else "",
    }
    for code in K.SIGNS:
        row[f"collar_{code}"] = 1 if code in measured else 0
        row[f"farmer_{code}"] = _farmer_value(check, code)
        row[f"vet_{code}"] = (1 if code in vet.signs else 0) if vet else None
    for d, v in lab_labels(alert.lab_samples.all()).items():
        row[f"lab_{d}"] = v
    return row


def build_cases(alerts=None):
    qs = alerts if alerts is not None else Alert.objects.all()
    qs = qs.select_related("animal").prefetch_related("exams", "lab_samples").order_by("opened_at")
    return [c for c in (case_of(a) for a in qs) if c is not None]


def readiness(cases):
    """Per disease: labelled cases, positives, negatives, and whether a model may be trained.
    Simulated cases never count."""
    real = [c for c in cases if not c["simulated"]]
    out = []
    for d in LABELS:
        vals = [c[f"lab_{d}"] for c in real if c[f"lab_{d}"] is not None]
        pos, neg = sum(v == 1 for v in vals), sum(v == 0 for v in vals)
        out.append({"disease": d, "name": K.DISEASES[d]["name"], "labelled": len(vals),
                    "positive": pos, "negative": neg,
                    "ready": pos >= MIN_POSITIVE and neg >= MIN_NEGATIVE and len(vals) >= MIN_CASES})
    return out


def rule_check(cases, include_simulated=False):
    """How the current RULES did against the lab, on cases with an FMD result:
    - farmer check: was "Call the vet now" given when the lab found foot-and-mouth disease?
    - vet guide: was the disease the lab found among the guide's first 3?"""
    pool = [c for c in cases if include_simulated or not c["simulated"]]
    farmer = {"tp": 0, "fn": 0, "fp": 0, "tn": 0}
    for c in pool:
        if c["lab_fmd"] is None or not c["farmer_level"]:
            continue
        now = c["farmer_level"] == "now"
        key = ("tp" if now else "fn") if c["lab_fmd"] == 1 else ("fp" if now else "tn")
        farmer[key] += 1
    pos, neg = farmer["tp"] + farmer["fn"], farmer["fp"] + farmer["tn"]
    vet_hits = vet_n = 0
    for c in pool:
        found = [d for d in LABELS if c[f"lab_{d}"] == 1]
        if found and c["has_vet_exam"]:
            vet_n += 1
            vet_hits += any(d in c["vet_top"].split(";") for d in found)
    return {
        "farmer": {**farmer, "positives": pos, "negatives": neg,
                   "sensitivity": farmer["tp"] / pos if pos else None,     # FMD cases sent "now"
                   "specificity": farmer["tn"] / neg if neg else None},    # non-FMD not sent "now"
        "vet_top3": {"cases": vet_n, "hits": vet_hits, "share": vet_hits / vet_n if vet_n else None},
        "simulated_included": include_simulated,
    }


def learning_summary():
    cases = build_cases()
    real = [c for c in cases if not c["simulated"]]
    return {
        "cases": len(cases), "real": len(real), "simulated": len(cases) - len(real),
        "with_farmer_check": sum(c["has_farmer_check"] for c in real),
        "with_vet_exam": sum(c["has_vet_exam"] for c in real),
        "with_lab_result": sum(any(c[f"lab_{d}"] is not None for d in LABELS) for c in real),
        "readiness": readiness(cases),
        "rules": rule_check(cases),
        "min": {"positive": MIN_POSITIVE, "negative": MIN_NEGATIVE, "cases": MIN_CASES},
    }
