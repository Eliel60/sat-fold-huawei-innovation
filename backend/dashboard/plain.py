"""Plain words for farmers: what is wrong, what to do, in that order.

Everything here turns stored facts (alerts, fence breaches, collar problems) into short
sentences. It never adds a diagnosis: an alert always means "go and look at this animal".
"""
from django.conf import settings
from django.utils import timezone

# Reason codes from ai/checks.py ("temperature high", ...) -> sentence about the animal.
REASON_PLAIN = {
    "temperature high": "temperature is higher than her normal",
    "temperature low": "temperature is lower than her normal",
    "activity low": "she is moving much less than usual",
    "activity high": "she is moving much more than usual",
    "heart rate high": "heart rate is higher than her normal",
    "heart rate low": "heart rate is lower than her normal",
    "distance to herd high": "she is far from the rest of the herd",
    "distance to herd low": "she is staying unusually close to the others",
}

# Status -> what it means for the person reading.
STATUS_PLAIN = {
    "new": "Not checked yet",
    "examining": "Being checked",
    "resolved": "Done: she is fine",
    "false_alarm": "False alarm",
    "vet_found": "The vet found an illness",
}

# Status button -> (label, short hint, needs confirmation). Same actions as before, plainer words.
ACTION_PLAIN = {
    "examining": ("I'm checking her", "Tells the others someone is on the way.", False),
    "resolved": ("She is fine now", "Closes the alert: she was checked and is OK or treated.", True),
    "false_alarm": ("False alarm", "Closes the alert: nothing was wrong with her.", True),
    "vet_found": ("The vet found an illness", "Closes the alert with what the vet said she has.", True),
}

COLLAR_PLAIN = {
    "no collar": "She has no collar",
    "never sent data": "Her collar has never sent data",
    "offline": "Her collar has stopped sending",
    "battery low": "Her collar battery is low",
}

URGENT, CHECK, INFO = "urgent", "check", "info"
_ORDER = {URGENT: 0, CHECK: 1, INFO: 2}


# Not a reason to worry on its own; kept in the alert's technical details.
QUIET_REASONS = {"distance to herd low"}
MAX_REASONS = 3


def main_reasons(reasons):
    """An alert collects reasons from many readings: keep the first one per measurement
    (so never "moving less" and "moving more" together), drop quiet ones, at most 3."""
    seen, kept = set(), []
    for r in reasons or []:
        what = r.rsplit(" ", 1)[0]  # "temperature high" -> "temperature"
        if what in seen:
            continue
        seen.add(what)
        kept.append(r)
    loud = [r for r in kept if r not in QUIET_REASONS]
    return (loud or kept)[:MAX_REASONS]


FLAG_WORDS = {"high": "Higher than her normal", "low": "Lower than her normal"}
FLAG_KEYS = {"temperature": "temp", "heart rate": "heart", "activity": "move"}


def reading_flags(reasons):
    """Reasons of her open alerts -> which home tiles to mark:
    {"temp": "Higher than her normal", "move": "Lower than her normal"}. First one per measurement."""
    flags = {}
    for r in reasons or []:
        what, _, way = r.rpartition(" ")
        key = FLAG_KEYS.get(what)
        if key and way in FLAG_WORDS:
            flags.setdefault(key, FLAG_WORDS[way])
    return flags


def reasons_sentence(reasons):
    """["temperature high", "activity low"] -> "Her temperature is higher ... and she is ..."."""
    parts = [REASON_PLAIN.get(r, r) for r in main_reasons(reasons)]
    if not parts:
        return "Her measurements are unusual for her."
    parts = [p if p.startswith("she ") else "her " + p for p in parts]
    text = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return text[0].upper() + text[1:] + "."


def duration(since, now=None):
    """Elapsed time in short words: "5 min", "2 h 10 min", "3 days"."""
    if since is None:
        return ""
    minutes = max(0, int(((now or timezone.now()) - since).total_seconds() // 60))
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 48:
        return f"{hours} h {minutes} min" if minutes else f"{hours} h"
    return f"{hours // 24} days"


def _animal_label(animal):
    return f"Cow #{animal.tag}" + (f" ({animal.name})" if animal.name else "")


def todo_items(open_alerts=(), herd_alert=None, breaches=(), collar_issues=(), now=None):
    """Everything that needs a person, most urgent first. Each item is a dict for templates."""
    now = now or timezone.now()
    items = []
    if herd_alert is not None:
        items.append({
            "level": URGENT, "kind": "herd", "herd": herd_alert,
            "title": f"{herd_alert.animal_count} cows are unwell at the same time",
            "why": "It may be spreading. Call your vet and keep the animals where they are "
                   "until the vet decides.",
            "since": duration(herd_alert.opened_at, now), "simulated": herd_alert.simulated,
        })
    for alert in open_alerts:
        new = alert.status == "new"
        items.append({
            "level": URGENT if new else CHECK, "kind": "alert", "alert": alert,
            "animal": alert.animal,
            "title": f"{_animal_label(alert.animal)}: "
                     + ("go and check her" if new else "being checked"),
            "why": reasons_sentence(alert.reasons),
            "since": duration(alert.opened_at, now), "simulated": alert.simulated,
        })
    for b in breaches:
        items.append({
            "level": CHECK, "kind": "fence", "breach": b, "animal": b.animal,
            "title": f"{_animal_label(b.animal)}: outside the pasture",
            "why": "Bring her back. This closes by itself when she is inside again.",
            "since": duration(b.opened_at, now), "simulated": b.simulated,
        })
    for a in collar_issues:
        problems = [COLLAR_PLAIN.get(p, p) for p in a.collar_problems]
        items.append({
            "level": INFO, "kind": "collar", "animal": a,
            "title": f"{_animal_label(a)}: check the collar",
            "why": ". ".join(problems) + ". The cow may be fine, but the system "
                   + ("cannot watch her." if "battery low" not in a.collar_problems
                      or len(problems) > 1 else "will soon stop watching her."),
            "since": duration(a.last_ts, now) if a.last_ts else "",
            "simulated": bool(getattr(a, "simulated", False)),
        })
    items.sort(key=lambda i: _ORDER[i["level"]])  # stable: keeps the order inside a level
    return items


def vet_phone():
    return getattr(settings, "VET_PHONE", "") or ""
