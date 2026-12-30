"""Learning loop: cases from checked alerts, readiness, rules measured against what the vet found."""
import csv

import pytest
from django.core.management import call_command
from django.utils import timezone

from alerts.models import Alert
from exam import learning as L
from exam.models import ClinicalExam
from herd.models import Animal


def make_alert(tag, simulated=False, reasons=("temperature high",)):
    now = timezone.now()
    a = Animal.objects.create(tag=tag, simulated=simulated)
    return Alert.objects.create(animal=a, status=Alert.EXAMINING, opened_at=now, last_anomaly_at=now,
                                reasons=list(reasons), simulated=simulated)


def close(alert, status, finding=""):
    alert.status, alert.vet_finding = status, finding
    alert.save()


def farmer(alert, yes=(), unsure=(), absent=(), level="now"):
    return ClinicalExam.objects.create(alert=alert, kind=ClinicalExam.FARMER, signs=list(yes),
                                       unsure=list(unsure), absent=list(absent),
                                       result={"level": level}, simulated=alert.simulated)


@pytest.mark.django_db
def test_labels_from_what_the_vet_found():
    a = make_alert("0001")
    assert set(L.vet_labels(a).values()) == {None}            # still open: not known
    close(a, Alert.VET_FOUND, "foot and moth desease")        # misspelt, as farmers write it
    labels = L.vet_labels(a)
    assert labels["fmd"] == 1 and labels["bvd"] == 0 and labels["bt"] == 0
    close(a, Alert.FALSE_ALARM)
    assert set(L.vet_labels(a).values()) == {0}               # nothing was wrong
    close(a, Alert.RESOLVED)
    assert set(L.vet_labels(a).values()) == {None}            # fine now, but nobody named it


@pytest.mark.django_db
def test_case_keeps_yes_unsure_no_and_unanswered_apart():
    a = make_alert("0002")
    assert L.case_of(a) is None                       # nobody examined her: not a case
    farmer(a, yes=["foot_vesicles"], unsure=["drooling"], absent=["lameness"])
    c = L.case_of(a)
    assert c["farmer_foot_vesicles"] == 1.0 and c["farmer_drooling"] == 0.5
    assert c["farmer_lameness"] == 0.0 and c["farmer_mouth_vesicles"] is None
    assert c["collar_fever"] == 1 and c["vet_fmd"] is None and "lab_fmd" not in c


@pytest.mark.django_db
def test_simulated_cases_never_count_and_rules_are_measured():
    for i, (lvl, finding) in enumerate([("now", "foot-and-mouth disease"), ("today", "FMD"),
                                        ("now", "BVD"), ("watch", "")]):
        a = make_alert(f"10{i}")
        farmer(a, level=lvl)
        close(a, Alert.VET_FOUND if finding else Alert.FALSE_ALARM, finding)
    s = make_alert("999", simulated=True)
    farmer(s, level="now")
    close(s, Alert.VET_FOUND, "FMD")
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
    close(a, Alert.VET_FOUND, "FMD")
    out = tmp_path / "cases.csv"
    call_command("export_cases", out=str(out))
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert len(rows) == 1 and rows[0]["farmer_mouth_vesicles"] == "1.0" and rows[0]["vet_fmd"] == "1"
    assert rows[0]["farmer_drooling"] == ""          # not answered stays empty


def test_feedback_page_shows_learning(client, django_user_model, give_role):
    boss = django_user_model.objects.create_user("boss", password="pw-for-tests", is_staff=True)
    client.force_login(boss)
    page = client.get("/feedback/").content.decode()
    assert "Symptom AI: learning from farmer checks" in page and "Collecting cases" in page and "0 / 10" in page
