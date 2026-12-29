"""Lab follow-up: samples, results, private lab files, and the "Confirmed by lab" rule."""
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from alerts.models import Alert, AlertEvent
from lab.models import LabFile, LabSample

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@pytest.fixture
def vet(client, django_user_model, give_role):
    user = give_role(django_user_model.objects.create_user("vet", password="pw-for-tests"), "vet")
    client.force_login(user)
    return user


@pytest.fixture
def alert(collar):
    now = timezone.now()
    return Alert.objects.create(animal=collar.animal, status=Alert.EXAMINING, opened_at=now,
                                last_anomaly_at=now, lat=46.01, lon=2.0, simulated=True)


def add_sample(client, alert, **extra):
    data = {"sample_type": "blood", "test": "elisa", "tested_for": "foot-and-mouth disease",
            "lab_name": "Regional lab", "taken_at": (timezone.now() - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),
            "note": "tube 12"}
    data.update(extra)
    return client.post(f"/alerts/{alert.id}/lab/samples/", data)


def test_alert_page_and_files_need_login(client, alert):
    assert client.get(f"/alerts/{alert.id}/").status_code == 302
    assert client.get("/lab/files/1/").status_code == 302


def test_record_sample_and_see_it(client, vet, alert):
    resp = add_sample(client, alert)
    assert resp.status_code == 302
    sample = LabSample.objects.get()
    assert sample.taken_by == vet and sample.result == "pending" and sample.simulated
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert "ELISA" in page and "foot-and-mouth disease" in page and "Pending" in page
    assert "makes no diagnosis" in page
    assert "Lab: pending" in client.get("/").content.decode()


def test_upload_images_and_report_kept_private(client, vet, alert, settings):
    add_sample(client, alert)
    sample = LabSample.objects.get()
    resp = client.post(f"/lab/samples/{sample.id}/files/", {
        "files": [SimpleUploadedFile("smear 1.png", PNG, "image/png"),
                  SimpleUploadedFile("report.pdf", PDF, "application/pdf")],
        "caption": "blood smear x100",
    })
    assert resp.status_code == 302
    png, pdf = LabFile.objects.order_by("id")
    assert (png.kind, png.content_type, png.original_name) == ("image", "image/png", "smear 1.png")
    assert pdf.kind == "pdf" and pdf.file.name.endswith(".pdf")
    assert "smear" not in png.file.name  # stored under a random name
    assert (settings.MEDIA_ROOT / png.file.name).is_file()

    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert f'data-src="/lab/files/{png.id}/"' in page and "blood smear x100" in page
    r = client.get(f"/lab/files/{png.id}/")
    assert r.status_code == 200 and r["Content-Type"] == "image/png"
    assert r["X-Content-Type-Options"] == "nosniff" and "sandbox" in r["Content-Security-Policy"]
    assert b"".join(r.streaming_content) == PNG
    r = client.get(f"/lab/files/{pdf.id}/?download=1")
    assert "attachment" in r["Content-Disposition"]


def test_renamed_executable_and_oversize_files_are_refused(client, vet, alert, settings):
    add_sample(client, alert)
    sample = LabSample.objects.get()
    fake = SimpleUploadedFile("photo.png", b"MZ\x90\x00 not an image", "image/png")
    resp = client.post(f"/lab/samples/{sample.id}/files/",
                       {"files": [SimpleUploadedFile("ok.png", PNG, "image/png"), fake]}, follow=True)
    assert "not an accepted file" in resp.content.decode()
    assert LabFile.objects.count() == 0  # all or nothing

    settings.LAB_MAX_UPLOAD_MB = 1
    big = SimpleUploadedFile("big.png", PNG + b"\0" * (1024 * 1024 + 1), "image/png")
    resp = client.post(f"/lab/samples/{sample.id}/files/", {"files": [big]}, follow=True)
    assert "larger than 1 MB" in resp.content.decode()
    assert LabFile.objects.count() == 0


def test_lab_confirmed_needs_a_positive_result(client, vet, alert):
    assert "lab_confirmed" not in [s for s, _ in alert.allowed_next()]
    resp = client.post(f"/alerts/{alert.id}/status/", {"status": "lab_confirmed"}, follow=True)
    assert "Record a positive lab result" in resp.content.decode()
    alert.refresh_from_db()
    assert alert.status == Alert.EXAMINING

    add_sample(client, alert)
    sample = LabSample.objects.get()
    client.post(f"/lab/samples/{sample.id}/result/", {"result": "positive", "note": "ELISA positive"})
    sample.refresh_from_db()
    assert sample.result == "positive" and sample.result_by == vet and sample.result_at

    assert "lab_confirmed" in [s for s, _ in alert.allowed_next()]
    client.post(f"/alerts/{alert.id}/status/", {"status": "lab_confirmed", "note": "notified authorities"})
    alert.refresh_from_db()
    assert alert.status == Alert.LAB_CONFIRMED and alert.closed_at is not None
    event = AlertEvent.objects.get(to_status=Alert.LAB_CONFIRMED)
    assert event.user == vet
    assert alert.allowed_next() == []  # final
    assert "3D structures" in client.get(f"/alerts/{alert.id}/").content.decode()


def test_negative_result_then_false_alarm(client, vet, alert):
    add_sample(client, alert, test="pcr")
    sample = LabSample.objects.get()
    client.post(f"/lab/samples/{sample.id}/result/", {"result": "negative"})
    client.post(f"/alerts/{alert.id}/status/", {"status": "false_alarm", "note": "PCR negative"})
    alert.refresh_from_db()
    assert alert.status == Alert.FALSE_ALARM
    sample.refresh_from_db()
    assert sample.result == "negative"


def test_invalid_sample_form_is_reported(client, vet, alert):
    resp = client.post(f"/alerts/{alert.id}/lab/samples/", {"test": "magic"}, follow=True)
    assert "Sample not recorded" in resp.content.decode()
    assert LabSample.objects.count() == 0


def test_pdf_viewer_allowed_windows_filename_and_locked_lab_confirmed_result(client, vet, alert):
    add_sample(client, alert)
    sample = LabSample.objects.get()
    client.post(f"/lab/samples/{sample.id}/files/", {
        "files": [SimpleUploadedFile(r"C:\fakepath\report.pdf", PDF, "application/pdf")],
    })
    pdf = LabFile.objects.get()
    assert pdf.original_name == "report.pdf"
    r = client.get(f"/lab/files/{pdf.id}/")
    assert "Content-Security-Policy" not in r  # a CSP can block the browser's PDF viewer
    assert r["Content-Type"] == "application/pdf"

    client.post(f"/lab/samples/{sample.id}/result/", {"result": "positive"})
    client.post(f"/alerts/{alert.id}/status/", {"status": "lab_confirmed"})
    resp = client.post(f"/lab/samples/{sample.id}/result/", {"result": "negative"}, follow=True)
    assert "Cannot clear the only positive lab result" in resp.content.decode()
    sample.refresh_from_db()
    assert sample.result == "positive"


@pytest.mark.parametrize("text, expected", [
    ("foot-and-mouth disease", True), ("Foot and mouth", True), ("FMD serotype O", True),
    ("FMDV", True), ("fièvre aphteuse", True), ("fievre aphteuse", True),
    ("foot and moth desease", True), ("foot-n-mouth", True), ("footmouth", True),
    ("brucellosis", False), ("", False), ("fmdx", False), ("mouth swab", False),
    ("football", False),
])
def test_mentions_fmd(text, expected):
    from lab.models import mentions_fmd
    assert mentions_fmd(text) is expected


def test_3d_link_only_after_positive_fmd_result(client, vet, alert):
    link = f'href="/3d/?alert={alert.id}"'
    add_sample(client, alert)                                     # tested for foot-and-mouth disease
    sample = LabSample.objects.get()
    assert link not in client.get(f"/alerts/{alert.id}/").content.decode()   # still pending
    client.post(f"/lab/samples/{sample.id}/result/", {"result": "negative"})
    assert link not in client.get(f"/alerts/{alert.id}/").content.decode()
    client.post(f"/lab/samples/{sample.id}/result/", {"result": "positive"})
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert link in page and "The lab found foot-and-mouth disease" in page
    back = client.get(f"/3d/?alert={alert.id}").content.decode()
    assert f'href="/alerts/{alert.id}/"' in back and "Back to cow #0007" in back


def test_no_3d_link_for_another_disease(client, vet, alert):
    add_sample(client, alert, tested_for="brucellosis")
    sample = LabSample.objects.get()
    client.post(f"/lab/samples/{sample.id}/result/", {"result": "positive"})
    assert "/3d/?alert=" not in client.get(f"/alerts/{alert.id}/").content.decode()


def test_3d_back_link_needs_login_and_a_real_alert(client, alert):
    assert "Back to cow" not in client.get(f"/3d/?alert={alert.id}").content.decode()  # anonymous
    assert client.get("/3d/?alert=abc").status_code == 200
