"""Plain-word helpers for templates: {% load plain %}."""
from django import template

from dashboard.plain import ACTION_PLAIN, STATUS_PLAIN, reasons_sentence

register = template.Library()


@register.filter
def plain_status(status):
    return STATUS_PLAIN.get(status, status)


@register.filter
def plain_reasons(reasons):
    return reasons_sentence(reasons)


@register.simple_tag
def plain_actions(alert, user):
    """Buttons this user may press on this alert, with plain labels and a hint each."""
    actions = []
    for value, label in alert.allowed_next(user):
        text, hint, confirm = ACTION_PLAIN.get(value, (label, "", True))
        actions.append({"value": value, "label": text, "hint": hint, "confirm": confirm})
    return actions


@register.filter
def can_see_analysis(user):
    """Vet, lab and staff see the analysis pages (outbreak map, AI feedback); farmers do not need them."""
    return bool(user.is_staff or user.has_perm("alerts.close_alert")
                or user.has_perm("lab.record_lab_result"))
