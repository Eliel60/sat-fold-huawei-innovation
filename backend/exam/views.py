"""Clinical examination guide: a 3D cow with the zones to examine, a checklist of signs, and the
diseases compatible with what the vet ticks. Decision support: the vet decides, the lab confirms."""
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_GET, require_POST

from alerts.models import Alert, HerdAlert
from dashboard.templatetags.plain import can_see_analysis

from . import knowledge as K
from .models import ClinicalExam

RECORD = "exam.add_clinicalexam"
MODEL_FILE = "cow-exam.glb"
ZONES_FILE = "cow-exam.zones.json"
ZONE_MATERIAL = {"mouth": "Mouth", "muzzle": "Mouth", "eyes": "Eyes", "feet": "Feet",
                 "udder": "Udder", "rear": "Body", "general": "Body"}


def _herd_warning(alert):
    return alert.herd_alerts.filter(status=HerdAlert.OPEN).exists()


def _zones():
    """Label positions on the 3D cow (written by assets/3d/tools/build_cow.py)."""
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


def _checklist(ticked, measured):
    groups = []
    for zid, zlabel in K.ZONES.items():
        items = [{"code": code, "label": label, "source": src,
                  "checked": code in ticked, "measured": code in measured}
                 for code, (zone, label, src) in K.SIGNS.items() if zone == zid]
        groups.append({"id": zid, "label": zlabel, "signs": items})
    return groups


def _ticked(post):
    return [s for s in post.getlist("signs") if s in K.SIGNS]


@login_required
def exam_page(request, alert_id):
    alert = get_object_or_404(Alert.objects.select_related("animal"), pk=alert_id)
    if not can_see_analysis(request.user):
        messages.error(request, "Only the vet can use the examination guide.")
        return redirect("dashboard:alert", alert_id=alert.id)
    measured = K.measured_signs(alert, _herd_warning(alert))
    last = alert.exams.first()
    # the vet's ticks decide; the signs the collar measured are only ticked to start with
    ticked = list(last.signs) if last else list(measured)
    if request.method == "POST":
        if not request.user.has_perm(RECORD):
            messages.error(request, "Your role cannot record an examination. Ask the vet.")
            return redirect("exam:page", alert_id=alert.id)
        ticked = _ticked(request.POST)
        result = K.assess(ticked)
        ClinicalExam.objects.create(
            alert=alert, examined_by=request.user, signs=ticked, measured=measured,
            notes=request.POST.get("notes", "")[:1000], result=result, simulated=alert.simulated)
        messages.success(request, f"Examination of cow #{alert.animal.tag} recorded.")
        return redirect("dashboard:alert", alert_id=alert.id)
    return render(request, "exam/exam.html", {
        "alert": alert,
        "zones": _zones(),
        "groups": _checklist(ticked, measured),
        "assessment": K.assess(ticked),
        "not_ranked": K.NOT_RANKED,
        "last": last,
        "can_record": request.user.has_perm(RECORD),
        "simulated_data": alert.simulated,
    })


@login_required
@require_POST
def assess_view(request, alert_id):
    """Live suggestions while the vet ticks signs (nothing is stored): the same assessment and the
    same template as the page, so the preview and the recorded result never differ."""
    alert = get_object_or_404(Alert, pk=alert_id)
    if not can_see_analysis(request.user):
        return JsonResponse({"error": "not allowed"}, status=403)
    a = K.assess(_ticked(request.POST))
    html = render_to_string("exam/_assessment.html", {"a": a}, request=request)
    return JsonResponse({**a, "html": html})


@login_required
@require_GET
def cow_model(request):
    path = settings.ASSETS_3D_DIR / MODEL_FILE
    if not path.is_file():
        raise Http404("3D cow not built (assets/3d/tools/build_cow.py).")
    response = FileResponse(path.open("rb"), content_type="model/gltf-binary")
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response
