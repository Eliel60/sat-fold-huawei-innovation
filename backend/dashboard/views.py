from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from alerts.models import Alert
from alerts.services import TransitionError, change_status
from herd.models import Animal
from lab.forms import ResultForm, SampleForm
from telemetry.models import Measurement

from .queries import animals_with_latest, any_simulated_data

SERIES_DAYS = (1, 3, 14)


def _days(request):
    try:
        days = int(request.GET.get("days", 3))
    except ValueError:
        return 3
    return days if days in SERIES_DAYS else 3


def _iso(dt):
    return dt.isoformat().replace("+00:00", "Z") if dt else None


@login_required
@require_GET
def index(request):
    open_alerts = (
        Alert.objects.filter(status__in=Alert.OPEN_STATUSES)
        .select_related("animal")
        .prefetch_related("lab_samples")
        .order_by("status", "opened_at")
    )
    animals = list(animals_with_latest())
    return render(
        request,
        "dashboard/index.html",
        {
            "open_alerts": open_alerts,
            "animals": animals,
            "simulated_data": any_simulated_data(),
            "now": timezone.now(),
        },
    )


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
    return render(request, "dashboard/alert.html", {
        "alert": alert,
        "samples": alert.lab_samples.all(),
        "sample_form": SampleForm(initial={"taken_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M")}),
        "result_form": ResultForm,
        "simulated_data": alert.simulated,
        "max_mb": settings.LAB_MAX_UPLOAD_MB,
    })


@login_required
@require_POST
def alert_status(request, alert_id):
    get_object_or_404(Alert, pk=alert_id)
    try:
        alert = change_status(
            alert_id, request.POST.get("status", ""), request.user, request.POST.get("note", "")
        )
        messages.success(
            request, f"Alert for animal #{alert.animal.tag}: {alert.get_status_display()}."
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
    for a in animals_with_latest():
        data.append(
            {
                "tag": a.tag,
                "name": a.name,
                "device_id": getattr(getattr(a, "collar", None), "device_id", None),
                "simulated": a.simulated or bool(a.last_simulated),
                "has_open_alert": a.has_open_alert,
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
    return JsonResponse({"animals": data, "generated_at": _iso(timezone.now())})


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
