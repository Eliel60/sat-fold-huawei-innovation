"""Clinical examination guide: ranking of compatible diseases, access by role, recording an exam."""
import pytest
from django.utils import timezone

from alerts.models import Alert
from exam import knowledge as K
from exam.models import ClinicalExam


@pytest.fixture
def alert(collar):
    now = timezone.now()
    return Alert.objects.create(animal=collar.animal, status=Alert.EXAMINING, opened_at=now,
                                last_anomaly_at=now, reasons=["temperature high"], simulated=True)


@pytest.fixture
def as_role(client, django_user_model, give_role):
    def _login(role):
        user = give_role(django_user_model.objects.create_user(role, password="pw-for-tests"), role)
        client.force_login(user)
        return user
    return _login


def ids(result):
    return [d["id"] for d in result["diseases"]]


def test_every_sign_and_disease_is_consistent():
    for d in K.DISEASES.values():
        assert set(d["signs"]) <= set(K.SIGNS) and set(d["against"]) <= set(K.SIGNS)
    assert {z for z, _, _ in K.SIGNS.values()} == set(K.ZONES)


def test_vesicles_put_fmd_and_vs_first_and_ask_to_report():
    r = K.assess(["mouth_vesicles", "foot_vesicles", "drooling"])
    assert ids(r)[:2] == ["fmd", "vs"]
    assert r["vesicular"] and "veterinary authorities" in r["steps"][0]


def test_horses_affected_moves_vs_up():
    r = K.assess(["mouth_vesicles", "drooling", "horses_affected"])
    assert ids(r)[0] == "vs"


def test_teat_only_lesions_point_to_mammillitis_and_count_against_fmd():
    r = K.assess(["teat_vesicles", "teat_only"])
    assert ids(r)[0] == "mammillitis"
    fmd = next((d for d in r["diseases"] if d["id"] == "fmd"), None)
    assert fmd is None or fmd["against"]


def test_no_blister_gives_general_steps_and_nothing_ticked_gives_nothing():
    r = K.assess(["nasal_discharge", "respiratory", "fever"])
    assert ids(r)[0] == "ibr" and not r["vesicular"] and r["steps"] == K.GENERAL_STEPS
    assert K.assess([]) == {"signs": [], "vesicular": False, "diseases": [], "steps": []}
    assert K.assess(["not-a-sign"])["signs"] == []


def test_measured_signs_come_from_the_alert(alert):
    assert K.measured_signs(alert) == ["fever"]
    alert.reasons = ["activity low", "temperature high", "activity low"]
    assert K.measured_signs(alert, herd_warning=True) == ["less_active", "fever", "several_animals"]


def test_page_needs_login(client, alert):
    assert client.get(f"/alerts/{alert.id}/exam/").status_code == 302


def test_triage_levels():
    assert K.triage(["foot_vesicles"])["level"] == "now"
    assert K.triage(["drooling", "lameness"])["level"] == "now"
    assert K.triage(["young_deaths"])["level"] == "now"
    t = K.triage(["fever", "anorexia"])
    assert t["level"] == "today" and "Call the vet today" in t["do"][0]
    assert K.triage([], unsure=["mouth_vesicles"])["level"] == "today"   # not sure about blisters
    assert K.triage(["eye_discharge"])["level"] == "watch"
    assert K.triage([])["level"] is None
    assert K.FARMER_SIGNS <= set(K.SIGNS) and set(K.FARMER) <= set(K.ZONES)


def test_farmer_triage_never_names_a_disease_as_the_answer():
    t = K.triage(["mouth_vesicles", "drooling"])
    names = {d["name"] for d in K.DISEASES.values()}
    assert t["title"] not in names and all(n not in t["title"] for n in names)


def test_farmer_gets_the_farmer_check_with_collar_answer(client, alert, as_role, settings):
    settings.VET_PHONE = "+10000000001"
    as_role("farmer")
    page = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert "What the collar&#x27;s AI saw" in page or "What the collar's AI saw" in page
    assert 'name="q_fever" value="yes" checked' in page and "the collar measured this" in page
    assert "Foot-and-mouth disease" not in page.split("Where this comes from")[0].split("What to do")[1]
    resp = client.post(f"/alerts/{alert.id}/exam/assess/", {"mode": "farmer", "q_mouth_vesicles": "yes"})
    data = resp.json()
    assert data["level"] == "now" and "tel:+10000000001" in data["html"] and "sms:+10000000001" in data["html"]
    assert "Cow #0007 (Daisy): Call the vet now." in data["html"]
    assert "Check her (3D guide)" in client.get(f"/alerts/{alert.id}/").content.decode()


def test_farmer_saves_a_check_the_vet_sees(client, alert, as_role, django_user_model, give_role):
    alert.status = Alert.NEW
    alert.save()
    farmer = as_role("farmer")
    resp = client.post(f"/alerts/{alert.id}/exam/", {"mode": "farmer", "q_foot_vesicles": "yes",
                                                      "q_lameness": "unsure", "q_drooling": "no",
                                                      "notes": "limps since this morning"})
    assert resp.status_code == 302
    check = ClinicalExam.objects.get()
    assert check.kind == ClinicalExam.FARMER and check.examined_by == farmer
    assert check.signs == ["foot_vesicles"] and check.unsure == ["lameness"]
    assert check.result["level"] == "now"
    alert.refresh_from_db()
    assert alert.status == Alert.EXAMINING       # the farmer looked at her
    vet = give_role(django_user_model.objects.create_user("vet2", password="pw-for-tests"), "vet")
    client.force_login(vet)
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert "Farmer check" in page and "Call the vet now" in page and "limps since this morning" in page
    guide = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert 'value="foot_vesicles" checked' in guide and "Farmer check" in guide
    assert "Your answers" not in guide and "Look and answer" in client.get(
        f"/alerts/{alert.id}/exam/?mode=farmer").content.decode()


def test_farmer_cannot_record_a_vet_exam(client, alert, as_role):
    as_role("farmer")
    client.post(f"/alerts/{alert.id}/exam/", {"signs": ["fever"]})   # no mode: still the farmer check
    exam = ClinicalExam.objects.get()
    assert exam.kind == ClinicalExam.FARMER and exam.signs == []


def test_vet_sees_guide_with_collar_sign_ticked(client, alert, as_role):
    as_role("vet")
    page = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert 'value="fever" checked data-measured="1"' in page
    assert "measured by the collar" in page and "It helps the vet; it does not decide" in page
    assert "Examination guide (3D)" in client.get(f"/alerts/{alert.id}/").content.decode()


def test_live_assessment_returns_the_same_html(client, alert, as_role):
    as_role("vet")
    resp = client.post(f"/alerts/{alert.id}/exam/assess/", {"signs": ["mouth_vesicles", "foot_vesicles"]})
    data = resp.json()
    assert data["vesicular"] and data["diseases"][0]["id"] == "fmd"
    assert "exam-urgent" in data["html"] and "Foot-and-mouth disease" in data["html"]
    assert ClinicalExam.objects.count() == 0     # nothing stored
    assert client.post(f"/alerts/{alert.id}/exam/assess/", {"mode": "vet"}).json()["signs"] == []


def test_vet_records_an_exam_shown_on_the_alert(client, alert, as_role):
    vet = as_role("vet")
    resp = client.post(f"/alerts/{alert.id}/exam/",
                       {"signs": ["mouth_vesicles", "drooling", "bogus"], "notes": "2 other cows drool"})
    assert resp.status_code == 302 and resp.url == f"/alerts/{alert.id}/"
    exam = ClinicalExam.objects.get()
    assert exam.kind == ClinicalExam.VET and exam.examined_by == vet and exam.signs == ["mouth_vesicles", "drooling"]
    assert exam.measured == ["fever"] and exam.simulated and exam.result["vesicular"]
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert "blisters seen" in page and "Foot-and-mouth disease" in page and "2 other cows drool" in page
    # the guide reopens with the recorded ticks (the vet unticked fever: it stays unticked)
    guide = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert 'value="mouth_vesicles" checked' in guide and 'value="fever" checked' not in guide


def test_lab_role_can_look_but_not_record(client, alert, as_role):
    as_role("lab")
    page = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert "cannot record" in page or "not record an examination" in page
    client.post(f"/alerts/{alert.id}/exam/", {"signs": ["fever"]})
    assert ClinicalExam.objects.count() == 0


def test_cow_model_is_served_to_logged_in_users(client, as_role, settings, tmp_path):
    assert client.get("/exam/cow.glb").status_code == 302
    as_role("vet")
    settings.ASSETS_3D_DIR = tmp_path
    assert client.get("/exam/cow.glb").status_code == 404
    (tmp_path / "cow-exam.glb").write_bytes(b"glTF....")
    resp = client.get("/exam/cow.glb")
    assert resp.status_code == 200 and resp["Content-Type"] == "model/gltf-binary"


def test_rear_signs_point_to_ibr_or_bvd():
    assert ids(K.assess(["vulva_lesions", "fever"]))[0] == "ibr"
    assert ids(K.assess(["tail_soiling", "diarrhoea"]))[0] == "bvd"
