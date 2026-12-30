"""Roles: what each kind of user may do. Each role is a Django group, created after `migrate`.

The app is for farmers: it helps them notice a sick animal, check her, and tell the vet (by SMS
and e-mail). The vet and the lab do not use it, so there is one role.

Every logged-in user can SEE the dashboard. Actions need a permission:

| Role    | Start checking | Close an alert | Close a herd alert | Record a farmer check | Name a cow | Write down a treatment |
|---------|----------------|----------------|--------------------|-----------------------|------------|------------------------|
| farmer  | yes            | yes            | yes                | yes                   | yes        | yes                    |

Staff accounts also see the analysis pages (outbreak map, AI feedback). A superuser has every
permission. Assign roles in the admin (Users > Groups) or with
`python backend\\manage.py assign_role <username> farmer`.
"""
from django.contrib.auth.models import Group, Permission

ROLES = {
    "farmer": ["alerts.examine_alert", "alerts.close_alert", "alerts.close_herdalert",
               "exam.record_farmer_check", "herd.change_animal", "herd.add_treatment"],
}
# Roles that existed before the app became farmer-only: their groups are removed.
RETIRED_ROLES = ("vet", "lab")

EXAMINE = "alerts.examine_alert"
CLOSE = "alerts.close_alert"
CLOSE_HERD = "alerts.close_herdalert"
NAME_ANIMAL = "herd.change_animal"
ADD_TREATMENT = "herd.add_treatment"


def status_permission(to_status):
    """Permission needed to move an alert to `to_status`."""
    return EXAMINE if to_status == "examining" else CLOSE


def _permission(dotted):
    app, codename = dotted.split(".")
    return Permission.objects.filter(content_type__app_label=app, codename=codename).first()


def create_groups():
    """Create or update the role groups, remove retired ones. Safe to run again."""
    Group.objects.filter(name__in=RETIRED_ROLES).delete()
    for role, perms in ROLES.items():
        group, _ = Group.objects.get_or_create(name=role)
        found = [p for p in (_permission(d) for d in perms) if p]
        if len(found) == len(perms):  # all permissions exist (every app migrated)
            group.permissions.set(found)


def role_names(user):
    if user.is_superuser:
        return ["admin"]
    return sorted(g.name for g in user.groups.all() if g.name in ROLES)
