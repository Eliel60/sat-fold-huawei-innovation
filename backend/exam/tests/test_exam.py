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



def test_every_sign_is_consistent():
    assert {z for z, _, _ in K.SIGNS.values()} == set(K.ZONES)
    assert K.FARMER_SIGNS <= set(K.SIGNS) and set(K.FARMER) <= set(K.ZONES)
    assert set(K.VESICLE_SIGNS) <= K.FARMER_SIGNS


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
    from exam.learning import DISEASE_NAMES
    t = K.triage(["mouth_vesicles", "drooling"])
    names = set(DISEASE_NAMES.values())
    assert t["title"] not in names and all(n not in t["title"] for n in names)


def test_farmer_gets_the_farmer_check_with_collar_answer(client, alert, as_role, settings):
    settings.VET_PHONE = "+10000000001"
    as_role("farmer")
    page = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert "What the collar&#x27;s AI saw" in page or "What the collar's AI saw" in page
    assert 'name="q_fever" value="yes" checked' in page and "the collar measured this" in page
    assert "Foot-and-mouth disease" not in page.split("Where this comes from")[0].split("What to do")[1]
    resp = client.post(f"/alerts/{alert.id}/exam/assess/", {"q_mouth_vesicles": "yes"})
    data = resp.json()
    assert data["level"] == "now" and "tel:+10000000001" in data["html"] and "sms:+10000000001" in data["html"]
    assert "Cow #0007 (Daisy): Call the vet now." in data["html"]
    assert "Check her (3D guide)" in client.get(f"/alerts/{alert.id}/").content.decode()


def test_farmer_saves_a_check_the_vet_sees(client, alert, as_role, django_user_model, give_role):
    alert.status = Alert.NEW
    alert.save()
    farmer = as_role("farmer")
    resp = client.post(f"/alerts/{alert.id}/exam/", {"q_foot_vesicles": "yes",
                                                      "q_lameness": "unsure", "q_drooling": "no",
                                                      "notes": "limps since this morning"})
    assert resp.status_code == 302
    check = ClinicalExam.objects.get()
    assert check.kind == ClinicalExam.FARMER and check.examined_by == farmer
    assert check.signs == ["foot_vesicles"] and check.unsure == ["lameness"]
    assert check.result["level"] == "now"
    alert.refresh_from_db()
    assert alert.status == Alert.EXAMINING       # the farmer looked at her
    other = give_role(django_user_model.objects.create_user("farmer2", password="pw-for-tests"), "farmer")
    client.force_login(other)
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert "Farmer check" in page and "Call the vet now" in page and "limps since this morning" in page
    # another farmer opens the same check, with the answers filled in
    guide = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert 'name="q_foot_vesicles" value="yes" checked' in guide and "Look and answer" in guide
    assert 'name="q_drooling" value="no" checked' in guide and check.absent == ["drooling"]


def test_user_without_role_can_look_but_not_save(client, alert, django_user_model):
    client.force_login(django_user_model.objects.create_user("visitor", password="pw-for-tests"))
    page = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert "can look at the check but not save it" in page
    client.post(f"/alerts/{alert.id}/exam/", {"q_fever": "yes"})
    assert ClinicalExam.objects.count() == 0


def test_vet_guide_is_gone(client, alert, as_role):
    as_role("farmer")
    page = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert "Look and answer" in page and "What fits these signs" not in page
    assert "Examination guide" not in client.get(f"/alerts/{alert.id}/").content.decode()


def test_cow_model_is_served_to_logged_in_users(client, as_role, settings, tmp_path):
    assert client.get("/exam/cow.glb").status_code == 302
    as_role("farmer")
    settings.ASSETS_3D_DIR = tmp_path
    assert client.get("/exam/cow.glb").status_code == 404
    (tmp_path / "cow-exam.glb").write_bytes(b"glTF....")
    resp = client.get("/exam/cow.glb")
    assert resp.status_code == 200 and resp["Content-Type"] == "model/gltf-binary"


# --- the vet told automatically after a farmer check (SMS + e-mail) ---

@pytest.fixture
def vet_contacts(settings):
    settings.VET_SMS_RECIPIENTS = ["+10000000002"]
    settings.VET_EMAIL_RECIPIENTS = ["vet@example.org"]
    settings.VET_NOTIFY_LEVELS = ["now", "today"]
    settings.EMAIL_MODE = "console"


def farmer_check(client, alert, **answers):
    return client.post(f"/alerts/{alert.id}/exam/", {**{f"q_{k}": v for k, v in answers.items()}},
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
    assert "Vesicles (blisters)" in mail.body and "/alerts/" not in mail.body   # the vet has no account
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


# --- the cow guide for farmers (/3d/) ---

def test_cow_guide_needs_login_and_shows_the_parts(client, alert, as_role):
    assert client.get("/3d/").status_code == 302
    as_role("farmer")
    page = client.get("/3d/").content.decode()
    assert "Where to look on a cow" in page and "Cows to check now" in page
    assert f'href="/alerts/{alert.id}/exam/"' in page                 # link to her check
    assert "Do you see blisters" in page and "call the vet now" in page
    assert 'type="radio"' not in page                                   # a guide: nothing to answer
    assert 'href="/3d/"' in page and "Cow guide" in page                # in the menu
    assert client.get("/3d/virus/").status_code == 200                  # the virus view moved here
    assert "Stephengury" in page and "CC BY 4.0" in page                # the model's author (licence)
    assert 'src="/exam/cow.glb?v=' in page


def test_phone_helpers_part_buttons_tab_bar_and_save_bar(client, alert, as_role, django_user_model):
    as_role("farmer")
    page = client.get(f"/alerts/{alert.id}/exam/").content.decode()
    assert 'class="zone-chip"' in page and 'data-zone="mouth"' in page and ">Nose<" in page
    assert 'class="tabbar"' in page and 'class="save-bar"' in page and 'id="live-level"' in page
    assert page.index('class="tabbar"') > page.index("</header>")     # fixed bar must not sit in the header
    guide = client.get("/3d/").content.decode()
    assert 'class="zone-chip"' in guide and 'class="save-bar"' not in guide
    # no role: can look, cannot save, so no save bar
    client.force_login(django_user_model.objects.create_user("nobody", password="pw-for-tests"))
    assert 'class="save-bar"' not in client.get(f"/alerts/{alert.id}/exam/").content.decode()
