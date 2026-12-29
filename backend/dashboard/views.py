from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.templatetags.static import static
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from accounts.roles import CLOSE_HERD, status_permission
from alerts.herd import close_herd_alert
from alerts.models import Alert, HerdAlert
from alerts.services import TransitionError, change_status
from geofence.models import FenceBreach, Pasture
from herd.models import Animal
from lab.forms import ResultForm, SampleForm
from lab.models import LabSample, mentions_fmd
from telemetry.models import Measurement

from .feedback import alert_feedback
from .plain import STATUS_PLAIN, todo_items, vet_phone
from .queries import animals_with_latest, any_simulated_data, with_collar_status

SERIES_DAYS = (1, 3, 14)


def _days(request):
    try:
        days = int(request.GET.get("days", 3))
    except ValueError:
        return 3
    return days if days in SERIES_DAYS else 3


def _iso(dt):
    return dt.isoformat().replace("+00:00", "Z") if dt else None


def _todo_context():
    """What the home page and the phone page share: the to-do list and its sources."""
    open_alerts = list(
        Alert.objects.filter(status__in=Alert.OPEN_STATUSES)
        .select_related("animal")
        .prefetch_related("lab_samples")
        .order_by("status", "opened_at")
    )
    animals = with_collar_status(list(animals_with_latest()))
    herd_alert = _open_herd_alert()
    breaches = list(FenceBreach.objects.filter(closed_at__isnull=True).select_related("animal"))
    collar_issues = [a for a in animals if a.collar_problems]
    now = timezone.now()
    return {
        "todo": todo_items(open_alerts, herd_alert, breaches, collar_issues, now),
        "open_alerts": open_alerts,
        "herd_alert": herd_alert,
        "breaches": breaches,
        "animals": animals,
        "collar_issues": collar_issues,
        "vet_phone": vet_phone(),
        "simulated_data": any_simulated_data(),
        "now": now,
    }


@login_required
@require_GET
def index(request):
    return render(request, "dashboard/index.html", _todo_context())


@login_required
@require_GET
def help_page(request):
    return render(request, "dashboard/help.html", {"vet_phone": vet_phone()})


def _open_herd_alert():
    return (HerdAlert.objects.filter(status=HerdAlert.OPEN)
            .prefetch_related("alerts__animal").first())


@login_required
@require_GET
def animal_detail(request, tag):
    animal = get_object_or_404(Animal.objects.select_related("collar"), tag=tag)
    days = _days(request)
    return render(
        request,
        "dashboard/animal.html",
        {
            "animal": animal,
            "alerts": animal.alerts.prefetch_related("events__user"),
            "days": days,
            "day_choices": SERIES_DAYS,
            "simulated_data": animal.simulated
            or animal.measurements.filter(simulated=True).exists(),
        },
    )


@login_required
@require_GET
def alert_detail(request, alert_id):
    """One alert: status, history and lab follow-up (samples, results, images, reports)."""
    alert = get_object_or_404(
        Alert.objects.select_related("animal").prefetch_related(
            "events__user", "notifications", "lab_samples__files__uploaded_by",
            "lab_samples__taken_by", "lab_samples__result_by"),
        pk=alert_id,
    )
    samples = alert.lab_samples.all()
    return render(request, "dashboard/alert.html", {
        "alert": alert,
        "samples": samples,
        # a positive lab result for foot-and-mouth disease -> offer the 3D view of that virus
        "fmd_positive": any(s.result == LabSample.POSITIVE and mentions_fmd(s.tested_for)
                            for s in samples),
        # the vet's last clinical examination and the farmer's last check (exam app)
        "last_exam": alert.exams.filter(kind="vet").select_related("examined_by").first(),
        "last_check": alert.exams.filter(kind="farmer").select_related("examined_by").first(),
        "vet_notices": alert.vet_notifications.all(),
        "sample_form": SampleForm(initial={"taken_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M")}),
        "result_form": ResultForm,
        "simulated_data": alert.simulated,
        "max_mb": settings.LAB_MAX_UPLOAD_MB,
    })


@login_required
@require_POST
def alert_status(request, alert_id):
    get_object_or_404(Alert, pk=alert_id)
    to_status = request.POST.get("status", "")
    if not request.user.has_perm(status_permission(to_status)):
        messages.error(request, "Your role cannot do this. Ask the vet.")
        return redirect("dashboard:alert", alert_id=alert_id)
    try:
        alert = change_status(
            alert_id, to_status, request.user, request.POST.get("note", "")
        )
        messages.success(
            request, f"Cow #{alert.animal.tag}: {STATUS_PLAIN.get(alert.status, alert.status).lower()}."
        )
    except TransitionError as exc:
        messages.error(request, str(exc))
    back = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(back, {request.get_host()}, request.is_secure()):
        back = "dashboard:index"
    return redirect(back)


@login_required
@require_GET
def api_animals(request):
    """Latest position and values of every animal (map, auto-refresh)."""
    data = []
    for a in with_collar_status(list(animals_with_latest())):
        data.append(
            {
                "tag": a.tag,
                "name": a.name,
                "device_id": getattr(getattr(a, "collar", None), "device_id", None),
                "simulated": a.simulated or bool(a.last_simulated),
                "has_open_alert": a.has_open_alert,
                "collar_problems": a.collar_problems,
                "last": {
                    "ts": _iso(a.last_ts),
                    "lat": a.last_lat,
                    "lon": a.last_lon,
                    "temp_c": a.last_temp_c,
                    "activity": a.last_activity,
                    "heart_rate": a.last_heart_rate,
                    "battery_pct": a.last_battery_pct,
                },
            }
        )
    pastures = [{"name": p.name, "polygon": p.polygon} for p in Pasture.objects.filter(active=True)]
    breaches = [b.animal.tag for b in FenceBreach.objects.filter(closed_at__isnull=True)
                .select_related("animal")]
    return JsonResponse({"animals": data, "pastures": pastures, "fence_breaches": breaches,
                         "generated_at": _iso(timezone.now())})


@login_required
@require_GET
def api_series(request, tag):
    """Measurements of one animal over the last N days (curves)."""
    animal = get_object_or_404(Animal, tag=tag)
    days = _days(request)
    since = timezone.now() - timedelta(days=days)
    rows = (
        Measurement.objects.filter(animal=animal, ts__gte=since)
        .order_by("ts")
        .values_list("ts", "temp_c", "activity", "heart_rate", "simulated")
    )
    alerts = animal.alerts.filter(opened_at__gte=since).values_list("opened_at", flat=True)
    return JsonResponse(
        {
            "tag": animal.tag,
            "days": days,
            "points": [
                {"t": int(ts.timestamp() * 1000), "temp_c": t, "activity": a, "heart_rate": h, "simulated": s}
                for ts, t, a, h, s in rows
            ],
            "alerts": [int(t.timestamp() * 1000) for t in alerts],
        }
    )


@login_required
@require_POST
def herd_alert_close(request, herd_id):
    herd = get_object_or_404(HerdAlert, pk=herd_id)
    if not request.user.has_perm(CLOSE_HERD):
        messages.error(request, "Only the vet can close the herd warning.")
    else:
        close_herd_alert(herd.pk, request.user, request.POST.get("note", ""))
        messages.success(request, "Herd warning closed.")
    back = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(back, {request.get_host()}, request.is_secure()):
        back = "dashboard:index"
    return redirect(back)


@login_required
@require_GET
def feedback(request):
    """What the vets' decisions say about the alerts. For people; changes nothing."""
    from exam.learning import learning_summary

    stats = alert_feedback()
    return render(request, "dashboard/feedback.html", {"stats": stats, "learning": learning_summary(),
                                                        "simulated_data": stats["simulated"]})


OUTBREAK_DAYS = (7, 30, 90)


@login_required
@require_GET
def outbreak(request):
    try:
        days = int(request.GET.get("days", 30))
    except ValueError:
        days = 30
    days = days if days in OUTBREAK_DAYS else 30
    return render(request, "dashboard/outbreak.html", {
        "days": days, "day_choices": OUTBREAK_DAYS,
        "herd_alerts": HerdAlert.objects.filter(opened_at__gte=timezone.now() - timedelta(days=days))
        .prefetch_related("alerts__animal"),
        "simulated_data": any_simulated_data(),
    })


def _outcome(alert):
    """Map category of one alert: lab-confirmed > positive lab result > open > closed."""
    if alert.status == Alert.LAB_CONFIRMED:
        return "confirmed"
    if any(s.result == "positive" for s in alert.lab_samples.all()):
        return "positive"
    if alert.is_open:
        return "open"
    return "false_alarm" if alert.status == Alert.FALSE_ALARM else "resolved"


@login_required
@require_GET
def api_outbreak(request):
    try:
        days = int(request.GET.get("days", 30))
    except ValueError:
        days = 30
    days = days if days in OUTBREAK_DAYS else 30
    since = timezone.now() - timedelta(days=days)
    alerts = (Alert.objects.filter(opened_at__gte=since, lat__isnull=False)
              .select_related("animal").prefetch_related("lab_samples").order_by("opened_at"))
    return JsonResponse({
        "days": days,
        "alerts": [{
            "id": a.pk, "tag": a.animal.tag, "name": a.animal.name, "lat": a.lat, "lon": a.lon,
            "opened_at": _iso(a.opened_at), "status": a.get_status_display(),
            "outcome": _outcome(a), "simulated": a.simulated,
        } for a in alerts],
        "pastures": [{"name": p.name, "polygon": p.polygon} for p in Pasture.objects.filter(active=True)],
    })


@login_required
@require_GET
def mobile(request):
    """Phone view: only what needs action, large and quick to load. Installable (PWA)."""
    return render(request, "dashboard/mobile.html", _todo_context())


@require_GET
def manifest(request):
    data = {
        "name": "Livestock Monitor", "short_name": "Livestock",
        "description": "Herd alerts from collar measurements. Anomaly detection, not diagnosis.",
        "start_url": "/m/", "scope": "/", "display": "standalone",
        "background_color": "#0f1419", "theme_color": "#0f1419",
        "icons": [
            {"src": static("pwa/icon-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("pwa/icon-512.png"), "sizes": "512x512", "type": "image/png"},
            {"src": static("pwa/icon-512.png"), "sizes": "512x512", "type": "image/png",
             "purpose": "maskable"},
        ],
    }
    return JsonResponse(data, content_type="application/manifest+json")


@require_GET
def service_worker(request):
    """Served from the site root so it may control every page (scope "/")."""
    path = settings.FRONTEND_DIR / "static" / "pwa" / "sw.js"
    response = HttpResponse(path.read_text(encoding="utf-8"), content_type="text/javascript")
    response["Cache-Control"] = "no-cache"
    return response
