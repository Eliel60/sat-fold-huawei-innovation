"""{% allowed_actions alert user as actions %}: next statuses this user may choose."""
from django import template

from accounts.roles import role_names

register = template.Library()


@register.simple_tag
def allowed_actions(alert, user):
    return alert.allowed_next(user)


@register.filter
def roles(user):
    return ", ".join(role_names(user)) or "no role"
