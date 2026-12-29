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


def test_farmer_is_sent_back_and_page_needs_login(client, alert, as_role):
    assert client.get(f"/alerts/{alert.id}/exam/").status_code == 302
    as_role("farmer")
    resp = client.get(f"/alerts/{alert.id}/exam/")
    assert resp.status_code == 302 and resp.url == f"/alerts/{alert.id}/"
    assert client.post(f"/alerts/{alert.id}/exam/assess/").status_code == 403
    assert "Examination guide" not in client.get(f"/alerts/{alert.id}/").content.decode()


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


def test_vet_records_an_exam_shown_on_the_alert(client, alert, as_role):
    vet = as_role("vet")
    resp = client.post(f"/alerts/{alert.id}/exam/",
                       {"signs": ["mouth_vesicles", "drooling", "bogus"], "notes": "2 other cows drool"})
    assert resp.status_code == 302 and resp.url == f"/alerts/{alert.id}/"
    exam = ClinicalExam.objects.get()
    assert exam.examined_by == vet and exam.signs == ["mouth_vesicles", "drooling"]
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
