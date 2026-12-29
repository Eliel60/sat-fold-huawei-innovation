"""Roles: what each kind of user may do. Each role is a Django group, created after `migrate`.

Every logged-in user can SEE the dashboard. Actions need a permission:

| Role    | Start examining | Close an alert | Record samples, upload files | Enter lab results | Close a herd alert | Record a clinical exam | Record a farmer check |
|---------|-----------------|----------------|------------------------------|-------------------|--------------------|------------------------|-----------------------|
| farmer  | yes             | no             | no                           | no                | no                 | no                     | yes                   |
| vet     | yes             | yes            | yes                          | yes (from report) | yes                | yes                    | yes                   |
| lab     | no              | no             | upload files only            | yes               | no                 | no (can view)          | no                    |

A superuser has every permission. Assign roles in the admin (Users > Groups) or with
`python backend\\manage.py assign_role <username> <role>`.
"""
from django.contrib.auth.models import Group, Permission

ROLES = {
    "farmer": ["alerts.examine_alert", "exam.record_farmer_check"],
    "vet": ["alerts.examine_alert", "alerts.close_alert", "alerts.close_herdalert",
            "lab.add_labsample", "lab.add_labfile", "lab.record_lab_result",
            "exam.add_clinicalexam", "exam.record_farmer_check"],
    "lab": ["lab.add_labfile", "lab.record_lab_result"],
}

EXAMINE = "alerts.examine_alert"
CLOSE = "alerts.close_alert"
CLOSE_HERD = "alerts.close_herdalert"
ADD_SAMPLE = "lab.add_labsample"
ADD_FILE = "lab.add_labfile"
RECORD_RESULT = "lab.record_lab_result"


def status_permission(to_status):
    """Permission needed to move an alert to `to_status`."""
    return EXAMINE if to_status == "examining" else CLOSE


def _permission(dotted):
    app, codename = dotted.split(".")
    return Permission.objects.filter(content_type__app_label=app, codename=codename).first()


def create_groups():
    """Create or update the role groups. Safe to run again."""
    for role, perms in ROLES.items():
        group, _ = Group.objects.get_or_create(name=role)
        found = [p for p in (_permission(d) for d in perms) if p]
        if len(found) == len(perms):  # all permissions exist (every app migrated)
            group.permissions.set(found)


def role_names(user):
    if user.is_superuser:
        return ["admin"]
    return sorted(g.name for g in user.groups.all() if g.name in ROLES)
