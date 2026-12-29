"""Learning loop: cases from examined alerts, readiness, rules measured against the lab."""
import csv

import pytest
from django.core.management import call_command
from django.utils import timezone

from alerts.models import Alert
from exam import learning as L
from exam.models import ClinicalExam
from herd.models import Animal
from lab.models import LabSample


def make_alert(tag, simulated=False, reasons=("temperature high",)):
    now = timezone.now()
    a = Animal.objects.create(tag=tag, simulated=simulated)
    return Alert.objects.create(animal=a, status=Alert.EXAMINING, opened_at=now, last_anomaly_at=now,
                                reasons=list(reasons), simulated=simulated)


def lab(alert, tested_for, result):
    return LabSample.objects.create(alert=alert, test="pcr", tested_for=tested_for, result=result,
                                    taken_at=timezone.now(), simulated=alert.simulated)


def farmer(alert, yes=(), unsure=(), absent=(), level="now"):
    return ClinicalExam.objects.create(alert=alert, kind=ClinicalExam.FARMER, signs=list(yes),
                                       unsure=list(unsure), absent=list(absent),
                                       result={"level": level}, simulated=alert.simulated)


@pytest.mark.django_db
def test_lab_labels_by_disease():
    a = make_alert("0001")
    lab(a, "foot and moth desease", "negative")
    lab(a, "FMD", "positive")
    lab(a, "BVD antigen", "negative")
    lab(a, "bluetongue", "pending")
    labels = L.lab_labels(a.lab_samples.all())
    assert labels["fmd"] == 1 and labels["bvd"] == 0 and labels["bt"] is None and labels["ibr"] is None


@pytest.mark.django_db
def test_case_keeps_yes_unsure_no_and_unanswered_apart():
    a = make_alert("0002")
    assert L.case_of(a) is None                       # nobody examined her: not a case
    farmer(a, yes=["foot_vesicles"], unsure=["drooling"], absent=["lameness"])
    c = L.case_of(a)
    assert c["farmer_foot_vesicles"] == 1.0 and c["farmer_drooling"] == 0.5
    assert c["farmer_lameness"] == 0.0 and c["farmer_mouth_vesicles"] is None
    assert c["collar_fever"] == 1 and c["vet_fever"] is None and c["lab_fmd"] is None
    ClinicalExam.objects.create(alert=a, kind=ClinicalExam.VET, signs=["mouth_vesicles"],
                                result={"diseases": [{"id": "fmd"}, {"id": "vs"}]})
    c = L.case_of(a)
    assert c["vet_mouth_vesicles"] == 1 and c["vet_fever"] == 0 and c["vet_top"] == "fmd;vs"


@pytest.mark.django_db
def test_simulated_cases_never_count_and_rules_are_measured():
    for i, (lvl, res) in enumerate([("now", "positive"), ("today", "positive"), ("now", "negative"),
                                    ("watch", "negative")]):
        a = make_alert(f"10{i}")
        farmer(a, level=lvl)
        lab(a, "foot-and-mouth disease", res)
    s = make_alert("999", simulated=True)
    farmer(s, level="now")
    lab(s, "FMD", "positive")
    cases = L.build_cases()
    fmd = next(r for r in L.readiness(cases) if r["disease"] == "fmd")
    assert fmd["labelled"] == 4 and fmd["positive"] == 2 and not fmd["ready"]
    f = L.rule_check(cases)["farmer"]
    assert (f["tp"], f["fn"], f["fp"], f["tn"]) == (1, 1, 1, 1)
    assert f["sensitivity"] == 0.5 and f["specificity"] == 0.5


@pytest.mark.django_db
def test_export_cases_command(tmp_path):
    a = make_alert("0003")
    farmer(a, yes=["mouth_vesicles"])
    lab(a, "FMD", "positive")
    out = tmp_path / "cases.csv"
    call_command("export_cases", out=str(out))
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert len(rows) == 1 and rows[0]["farmer_mouth_vesicles"] == "1.0" and rows[0]["lab_fmd"] == "1"
    assert rows[0]["farmer_drooling"] == ""          # not answered stays empty


def test_feedback_page_shows_learning(client, django_user_model, give_role):
    vet = give_role(django_user_model.objects.create_user("v", password="pw-for-tests"), "vet")
    client.force_login(vet)
    page = client.get("/feedback/").content.decode()
    assert "Learning from examinations" in page and "not yet: needs 10 +" in page
