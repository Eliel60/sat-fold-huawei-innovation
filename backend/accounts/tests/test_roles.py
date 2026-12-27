import pytest
from django.core.management import call_command
from django.utils import timezone

from alerts.models import Alert
from lab.models import LabSample


def make_alert(animal, status=Alert.NEW):
    now = timezone.now()
    return Alert.objects.create(animal=animal, status=status, opened_at=now, last_anomaly_at=now,
                                simulated=True)


@pytest.fixture
def login(client, django_user_model, give_role):
    def _login(role=None):
        user = django_user_model.objects.create_user(f"u-{role}", password="pw-for-tests")
        if role:
            user = give_role(user, role)
        client.force_login(user)
        return user
    return _login


@pytest.mark.django_db
def test_groups_exist_after_migrate():
    from django.contrib.auth.models import Group
    assert set(Group.objects.values_list("name", flat=True)) >= {"farmer", "vet", "lab"}


@pytest.mark.django_db
def test_farmer_can_start_examining_but_not_close(client, login, collar):
    login("farmer")
    alert = make_alert(collar.animal)
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert 'value="examining"' in page and 'value="false_alarm"' not in page
    client.post(f"/alerts/{alert.id}/status/", {"status": "false_alarm"})
    alert.refresh_from_db()
    assert alert.status == Alert.NEW  # refused
    client.post(f"/alerts/{alert.id}/status/", {"status": "examining"})
    alert.refresh_from_db()
    assert alert.status == Alert.EXAMINING


@pytest.mark.django_db
def test_user_without_role_only_views(client, login, collar):
    login(None)
    alert = make_alert(collar.animal)
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert "can view this alert but not change it" in page
    client.post(f"/alerts/{alert.id}/status/", {"status": "examining"})
    alert.refresh_from_db()
    assert alert.status == Alert.NEW


@pytest.mark.django_db
def test_lab_role_records_results_but_not_samples(client, login, collar):
    lab_user = login("lab")
    alert = make_alert(collar.animal, Alert.EXAMINING)
    client.post(f"/alerts/{alert.id}/lab/samples/", {"sample_type": "blood", "test": "elisa",
                                                     "taken_at": "2026-12-20T10:00"})
    assert not LabSample.objects.exists()  # refused
    sample = LabSample.objects.create(alert=alert, test="elisa", taken_at=timezone.now(), simulated=True)
    client.post(f"/lab/samples/{sample.id}/result/", {"result": "negative"})
    sample.refresh_from_db()
    assert sample.result == "negative" and sample.result_by == lab_user


@pytest.mark.django_db
def test_assign_role_command(django_user_model):
    user = django_user_model.objects.create_user("ana", password="x")
    call_command("assign_role", "ana", "vet")
    assert django_user_model.objects.get(pk=user.pk).has_perm("alerts.close_alert")
    call_command("assign_role", "ana", "vet", "--remove")
    assert not django_user_model.objects.get(pk=user.pk).has_perm("alerts.close_alert")
