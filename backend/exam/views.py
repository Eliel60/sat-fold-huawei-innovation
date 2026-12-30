"""Farmer check on a 3D cow: plain questions zone by zone, starting from what the collar's AI saw,
and how urgent it is to call the vet; the vet is told automatically by SMS and e-mail. Never a
disease name as an answer: the vet decides."""
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.views.decorators.http import require_GET, require_POST

from accounts.roles import status_permission
from alerts.models import Alert, HerdAlert
from alerts.services import TransitionError, change_status
from dashboard.plain import reasons_sentence, vet_phone

from . import knowledge as K
from .models import ClinicalExam
from .notify import notify_vet

FARMER_RECORD = "exam.record_farmer_check"
MODEL_FILE = "cow-exam.glb"
ZONES_FILE = "cow-exam.zones.json"
ZONE_MATERIAL = {"mouth": "Mouth", "muzzle": "Mouth", "eyes": "Eyes", "feet": "Feet",
                 "udder": "Udder", "rear": "Body", "general": "Body"}


def _herd_warning(alert):
    return alert.herd_alerts.filter(status=HerdAlert.OPEN).exists()


def _zones():
    """Label positions on the 3D cow (written by assets/3d/tools/import_cow.py)."""
    try:
        raw = json.loads((settings.ASSETS_3D_DIR / ZONES_FILE).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []
    out = []
    for z in raw.get("zones", []):
        if z.get("id") in K.ZONES and len(z.get("position", [])) == 3 and len(z.get("normal", [])) == 3:
            out.append({"id": z["id"], "label": K.ZONES[z["id"]],
                        "material": ZONE_MATERIAL.get(z["id"], "Body"),
                        "position": " ".join(f"{float(x)}m" for x in z["position"]),
                        "normal": " ".join(f"{float(x)}m" for x in z["normal"])})
    return out


def _cow_version():
    """Changes when the cow file is rebuilt, so browsers fetch the new one (it is cached 1 h)."""
    try:
        return int((settings.ASSETS_3D_DIR / MODEL_FILE).stat().st_mtime)
    except OSError:
        return 0


def _answers(post, with_no=False):
    """Farmer answers: radio q_<code> = yes / no / unsure (unanswered questions are none of them)."""
    order = list(K.SIGNS)
    pick = lambda v: sorted((c for c in K.FARMER_SIGNS if post.get(f"q_{c}") == v), key=order.index)
    return (pick("yes"), pick("unsure"), pick("no")) if with_no else (pick("yes"), pick("unsure"))


def _photos(code):
    return [{"url": static(f"img/signs/{f}"), "caption": cap, "credit": f"{who}, {lic}",
             "source": K.commons_url(src)} for f, cap, who, lic, src in K.SIGN_PHOTOS.get(code, [])]


# One or two words per zone, for the part buttons (phones).
ZONE_SHORT = {"mouth": "Mouth", "muzzle": "Nose", "eyes": "Eyes", "feet": "Feet", "udder": "Udder",
              "rear": "Rear", "general": "Whole body"}


def _questions(yes, unsure, measured, absent=()):
    groups = []
    for zid, zlabel in K.ZONES.items():
        if zid not in K.FARMER:
            continue
        how, qs = K.FARMER[zid]
        items = [{"code": c, "question": q, "measured": c in measured, "photos": _photos(c),
                  "urgent": c in K.URGENT_ALONE,
                  "answer": "yes" if c in yes else "unsure" if c in unsure else "no" if c in absent else ""}
                 for c, q in qs]
        groups.append({"id": zid, "label": zlabel, "short": ZONE_SHORT.get(zid, zlabel), "how": how,
                       "questions": items})
    return groups


def _vet_message(alert, t):
    """Text the farmer can send to the vet from their own phone."""
    parts = [f"Cow #{alert.animal.tag}" + (f" ({alert.animal.name})" if alert.animal.name else "")
             + f": {t['title'] or 'farmer check'}."]
    if alert.reasons:
        parts.append("Collar: " + reasons_sentence(alert.reasons))
    if t["seen"]:
        parts.append("Signs: " + "; ".join(t["seen"]) + ".")
    if t["unsure_labels"]:
        parts.append("Not sure: " + "; ".join(t["unsure_labels"]) + ".")
    return " ".join(parts)


def _triage_context(alert, t):
    return {"t": t, "alert": alert, "vet_phone": vet_phone(), "message": _vet_message(alert, t),
            "auto_notify": t["level"] in settings.VET_NOTIFY_LEVELS,
            "channels": [c for c, on in (("SMS", settings.VET_SMS_RECIPIENTS),
                                         ("e-mail", settings.VET_EMAIL_RECIPIENTS)) if on]}


@login_required
def exam_page(request, alert_id):
    alert = get_object_or_404(Alert.objects.select_related("animal"), pk=alert_id)
    return _farmer_page(request, alert, K.measured_signs(alert, _herd_warning(alert)))


def _farmer_page(request, alert, measured):
    last = alert.exams.filter(kind=ClinicalExam.FARMER).first()
    yes, unsure, absent = (list(last.signs), list(last.unsure), list(last.absent)) if last else (
        [m for m in measured if m in K.FARMER_SIGNS], [], [])
    can_record = request.user.has_perm(FARMER_RECORD)
    if request.method == "POST":
        if not can_record:
            messages.error(request, "Your account cannot record a check.")
            return redirect("exam:page", alert_id=alert.id)
        yes, unsure, absent = _answers(request.POST, with_no=True)
        t = K.triage(yes, unsure)
        check = ClinicalExam.objects.create(
            alert=alert, kind=ClinicalExam.FARMER, examined_by=request.user, signs=yes,
            unsure=unsure, absent=absent, measured=measured, notes=request.POST.get("notes", "")[:1000],
            result=t, simulated=alert.simulated)
        if alert.status == Alert.NEW and request.user.has_perm(status_permission(Alert.EXAMINING)):
            try:   # the farmer has looked at her: the alert is being checked
                change_status(alert.id, Alert.EXAMINING, request.user,
                              note=f"Farmer check: {t['title'] or 'nothing seen'}")
            except TransitionError:
                pass
        notices = notify_vet(check)
        messages.success(request, f"Your check of cow #{alert.animal.tag} is saved."
                         + (f" {t['title']}." if t["level"] else ""))
        told = [n.get_channel_display() for n in notices if n.sent_at]
        failed = [n for n in notices if not n.sent_at]
        if told:
            messages.success(request, "The vet has been told automatically by " + " and ".join(told) + ".")
        if failed:
            messages.error(request, "Could not tell the vet by " + " and ".join(n.get_channel_display() for n in failed)
                           + ": call the vet yourself." + (f" ({failed[0].error})" if request.user.is_staff else ""))
        return redirect("dashboard:alert", alert_id=alert.id)
    t = K.triage(yes, unsure)
    return render(request, "exam/farmer.html", {
        "alert": alert,
        "zones": [z for z in _zones() if z["id"] in K.FARMER],
        "groups": _questions(yes, unsure, measured, absent),
        "collar": reasons_sentence(alert.reasons) if alert.reasons else "",
        "measured_labels": [K.SIGNS[m][1] for m in measured],
        "last": last,
        "cow_v": _cow_version(),
        "can_record": can_record,
        "simulated_data": alert.simulated,
        **_triage_context(alert, t),
    })


@login_required
@require_POST
def assess_view(request, alert_id):
    """Live result while questions are answered (nothing is stored): the same rules and the same
    template as the page, so the preview and the saved result never differ."""
    alert = get_object_or_404(Alert.objects.select_related("animal"), pk=alert_id)
    t = K.triage(*_answers(request.POST))
    html = render_to_string("exam/_triage.html", _triage_context(alert, t), request=request)
    return JsonResponse({**t, "html": html})


@login_required
@require_GET
def cow_guide(request):
    """/3d/: the cow guide for farmers. The 3D cow with the parts to look at; for each part how to
    look, the signs to look for and example photos. Nothing is saved here: to check a cow that has
    an alert, the page links to her farmer check."""
    to_check = (Alert.objects.filter(status__in=Alert.OPEN_STATUSES).select_related("animal")
                .order_by("status", "opened_at"))
    return render(request, "exam/guide.html", {
        "zones": [z for z in _zones() if z["id"] in K.FARMER],
        "groups": _questions((), (), ()),
        "to_check": [{"alert": a, "why": reasons_sentence(a.reasons)} for a in to_check],
        "vet_phone": vet_phone(),
        "cow_v": _cow_version(),
        "simulated_data": any(a.simulated for a in to_check),
    })


@login_required
@require_GET
def cow_model(request):
    path = settings.ASSETS_3D_DIR / MODEL_FILE
    if not path.is_file():
        raise Http404("3D cow not built (assets/3d/tools/import_cow.py).")
    response = FileResponse(path.open("rb"), content_type="model/gltf-binary")
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response
