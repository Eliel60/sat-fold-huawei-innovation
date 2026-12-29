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


# --- the vet told automatically after a farmer check (SMS + e-mail) ---

@pytest.fixture
def vet_contacts(settings):
    settings.VET_SMS_RECIPIENTS = ["+10000000002"]
    settings.VET_EMAIL_RECIPIENTS = ["vet@example.org"]
    settings.VET_NOTIFY_LEVELS = ["now", "today"]
    settings.SITE_URL = "https://farm.example.org"
    settings.EMAIL_MODE = "console"


def farmer_check(client, alert, **answers):
    return client.post(f"/alerts/{alert.id}/exam/", {"mode": "farmer", **{f"q_{k}": v for k, v in answers.items()}},
                       follow=True)


def test_urgent_check_tells_the_vet_by_sms_and_email(client, alert, as_role, vet_contacts, capsys, mailoutbox):
    from exam.models import VetNotification
    alert.lat, alert.lon = 46.01, 2.0
    alert.save()
    as_role("farmer")
    page = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert "the vet is told automatically by SMS and e-mail" in page
    resp = farmer_check(client, alert, mouth_vesicles="yes", notes="")
    assert "The vet has been told automatically by SMS and E-mail." in resp.content.decode()
    sms = VetNotification.objects.get(channel="sms")
    assert sms.level == "now" and sms.sent_at and len(sms.text) <= 160
    assert "[SIMULATED] Farmer check, cow #0007 (Daisy): CALL THE VET NOW." in sms.text
    assert sms.text.endswith("At 46.01000,2.00000. Not a diagnosis.") and "Seen: Vesicles" in sms.text
    assert "[SMS -> +10000000002]" in capsys.readouterr().out
    assert len(mailoutbox) == 1
    mail = mailoutbox[0]
    assert mail.to == ["vet@example.org"] and "Cow #0007 (Daisy): farmer check — Call the vet now" in mail.subject
    assert "Vesicles (blisters)" in mail.body and "https://farm.example.org/alerts/" in mail.body
    assert "not a diagnosis" in mail.body and "temperature" in mail.body
    assert "Vet told by SMS" in client.get(f"/alerts/{alert.id}/").content.decode()


def test_vet_told_once_per_level_and_again_when_more_urgent(client, alert, as_role, vet_contacts, mailoutbox):
    from exam.models import VetNotification
    as_role("farmer")
    farmer_check(client, alert, fever="yes", anorexia="yes")             # today
    farmer_check(client, alert, fever="yes", anorexia="yes")             # today again: nothing new
    assert VetNotification.objects.filter(level="today").count() == 2    # one SMS, one e-mail
    farmer_check(client, alert, foot_vesicles="yes")                     # now: told again
    assert VetNotification.objects.filter(level="now").count() == 2
    farmer_check(client, alert, fever="yes", anorexia="yes")             # back to today: not again
    assert VetNotification.objects.count() == 4 and len(mailoutbox) == 2


def test_watch_level_and_no_answer_do_not_notify(client, alert, as_role, vet_contacts, mailoutbox):
    from exam.models import VetNotification
    as_role("farmer")
    farmer_check(client, alert, fever="no", eye_discharge="yes")         # watch
    assert VetNotification.objects.count() == 0 and mailoutbox == []


def test_no_vet_contact_is_reported_not_hidden(client, alert, as_role, settings, mailoutbox):
    from exam.models import VetNotification
    settings.VET_SMS_RECIPIENTS, settings.VET_EMAIL_RECIPIENTS = [], []
    as_role("farmer")
    # fever measured by the collar -> "today": the page says nobody will be told
    assert "No vet phone or e-mail is set up" in client.get(f"/alerts/{alert.id}/exam/").content.decode()
    resp = farmer_check(client, alert, mouth_vesicles="yes")
    assert "Could not tell the vet by SMS and E-mail: call the vet yourself." in resp.content.decode()
    assert all(n.sent_at is None and "nothing sent" in n.error for n in VetNotification.objects.all())
    assert mailoutbox == []


def test_failed_email_is_stored_and_the_farmer_warned(client, alert, as_role, vet_contacts, monkeypatch):
    from exam import notify
    from exam.models import VetNotification

    def broken(*a, **k):
        raise OSError("SMTP down")
    monkeypatch.setattr(notify, "send_mail", broken)
    as_role("farmer")
    resp = farmer_check(client, alert, mouth_vesicles="yes")
    body = resp.content.decode()
    assert "told automatically by SMS." in body and "Could not tell the vet by E-mail" in body
    assert VetNotification.objects.get(channel="email").error == "OSError: SMTP down"


def test_long_sms_is_cut_to_160(alert):
    from exam.notify import sms_text
    alert.animal.name = "A very long name for a cow " * 3
    t = K.triage(["mouth_vesicles", "foot_vesicles", "teat_vesicles", "drooling"])
    text = sms_text(alert, t)
    assert len(text) <= 160 and "CALL THE VET NOW" in text and text.endswith("Not a diagnosis.")


def test_every_example_photo_exists_and_is_credited():
    from django.conf import settings as s
    credits = (s.BASE_DIR.parent / "frontend/static/img/signs/CREDITS.md").read_text(encoding="utf-8")
    for code, photos in K.SIGN_PHOTOS.items():
        assert code in K.FARMER_SIGNS
        for f, cap, who, lic, src in photos:
            assert (s.BASE_DIR.parent / "frontend/static/img/signs" / f).is_file()
            assert lic in ("Public domain", "CC0", "CC BY 3.0", "CC BY-SA 3.0", "CC BY-SA 4.0")
            assert f"`{f}`" in credits and who in credits


def test_farmer_sees_example_photos_with_credit(client, alert, as_role):
    as_role("farmer")
    page = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert "Does it look like this?" in page and "/static/img/signs/foot_vesicles-1.jpg" in page
    assert "CC BY-SA 3.0" in page and "commons.wikimedia.org/wiki/File:FMD_Ki_6.JPG" in page
