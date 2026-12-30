import pytest
from django.core.management import call_command
from django.utils import timezone

from accounts.roles import create_groups
from alerts.models import Alert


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
def test_only_the_farmer_role_exists():
    from django.contrib.auth.models import Group
    Group.objects.create(name="vet")   # left over from before: removed
    create_groups()
    names = set(Group.objects.values_list("name", flat=True))
    assert "farmer" in names and not names & {"vet", "lab"}


@pytest.mark.django_db
def test_farmer_checks_and_closes_alerts(client, login, collar):
    login("farmer")
    alert = make_alert(collar.animal)
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert 'value="examining"' in page and 'value="false_alarm"' in page and 'value="vet_found"' in page
    client.post(f"/alerts/{alert.id}/status/", {"status": "examining"})
    alert.refresh_from_db()
    assert alert.status == Alert.EXAMINING
    client.post(f"/alerts/{alert.id}/status/", {"status": "false_alarm"})
    alert.refresh_from_db()
    assert alert.status == Alert.FALSE_ALARM


@pytest.mark.django_db
def test_vet_found_needs_what_the_vet_found(client, login, collar):
    login("farmer")
    alert = make_alert(collar.animal, Alert.EXAMINING)
    client.post(f"/alerts/{alert.id}/status/", {"status": "vet_found", "finding": "  "})
    alert.refresh_from_db()
    assert alert.status == Alert.EXAMINING   # refused: nothing written
    client.post(f"/alerts/{alert.id}/status/", {"status": "vet_found", "finding": "Foot and mouth  disease"})
    alert.refresh_from_db()
    assert alert.status == Alert.VET_FOUND and alert.vet_finding == "Foot and mouth disease"
    assert alert.vet_found_fmd
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert "The vet found:" in page and "See the virus in 3D" in page


@pytest.mark.django_db
def test_lab_pages_are_gone(client, login, collar):
    login("farmer")
    alert = make_alert(collar.animal, Alert.EXAMINING)
    assert client.get(f"/alerts/{alert.id}/lab/samples/").status_code == 404
    assert "Lab follow-up" not in client.get(f"/alerts/{alert.id}/").content.decode()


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
def test_assign_role_command(django_user_model):
    user = django_user_model.objects.create_user("ana", password="x")
    call_command("assign_role", "ana", "farmer")
    assert django_user_model.objects.get(pk=user.pk).has_perm("alerts.close_alert")
    call_command("assign_role", "ana", "farmer", "--remove")
    assert not django_user_model.objects.get(pk=user.pk).has_perm("alerts.close_alert")
