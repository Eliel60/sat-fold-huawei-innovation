import re
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.templatetags.static import static
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Prefetch
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from accounts.roles import ADD_TREATMENT, CLOSE_HERD, NAME_ANIMAL, status_permission
from alerts.herd import close_herd_alert
from alerts.models import Alert, HerdAlert
from alerts.services import TransitionError, change_status
from geofence.models import FenceBreach, Pasture
from herd.models import Animal, Treatment
from telemetry.models import Measurement

from .feedback import alert_feedback
from .forms import AnimalNameForm, TreatmentForm
from .plain import STATUS_PLAIN, reading_flags, vet_phone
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


def _home_context():
    """Home: every cow with her latest reading, open alert, treatments and what the vet found."""
    animals = with_collar_status(list(animals_with_latest().prefetch_related(
        "treatments",
        Prefetch("alerts", queryset=Alert.objects.filter(status=Alert.VET_FOUND), to_attr="vet_findings"),
        Prefetch("alerts", queryset=Alert.objects.filter(status__in=Alert.OPEN_STATUSES),
                 to_attr="open_alert_list"),
    )))
    for a in animals:
        a.flags = reading_flags(r for al in a.open_alert_list for r in al.reasons)
        a.history = health_history(a.treatments.all(), a.vet_findings)
    return {
        "animals": animals,
        "simulated_data": any_simulated_data(),
        "today": timezone.localdate(),
    }


def health_history(treatments, vet_found_alerts):
    """Treatments and what the vet found, newest first. A vet finding already followed by a
    treatment is shown once, with the treatment."""
    items = [{"day": t.given_on, "illness": t.illness, "treatment": t.treatment,
              "vet_name": t.vet_name} for t in treatments]
    treated = {t.alert_id for t in treatments if t.alert_id}
    for al in vet_found_alerts:
        if al.id not in treated:
            day = timezone.localdate(al.closed_at) if al.closed_at else timezone.localdate(al.opened_at)
            items.append({"day": day, "illness": al.vet_finding, "treatment": "", "vet_name": "",
                          "alert_id": al.id})
    return sorted(items, key=lambda i: i["day"], reverse=True)


def _back(request, default):
    """The page to go back to after a form: `next` when it is on this site."""
    back = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(back, {request.get_host()}, request.is_secure()):
        return redirect(back)
    return redirect(default)


@login_required
@require_GET
def index(request):
    return render(request, "dashboard/index.html", _home_context())


def offline_map_url():
    """URL of the farm's offline map, or "" when it has not been downloaded yet."""
    from django.urls import reverse

    f = settings.OFFLINE_MAP_FILE
    return f"{reverse('dashboard:offline-map')}?v={int(f.stat().st_mtime)}" if f.is_file() else ""


@login_required
@require_GET
def herd_map(request):
    """Where the cows are. ?cow=<tag> (from "Where is she?") centres the map on her."""
    tag = request.GET.get("cow", "")
    return render(request, "dashboard/map.html", {
        "cow": tag if Animal.objects.filter(tag=tag).exists() else "",
        "offline_map": offline_map_url(),
        "simulated_data": any_simulated_data(),
    })


RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


@login_required
@require_GET
def offline_map(request):
    """The farm's offline map file (PMTiles). The map library asks for parts of it (HTTP Range)."""
    f = settings.OFFLINE_MAP_FILE
    if not f.is_file():
        raise Http404("No offline map yet: run manage.py download_offline_map")
    size = f.stat().st_size
    m = RANGE_RE.match(request.headers.get("Range", ""))
    if not m or (m.group(1) == "" and m.group(2) == ""):
        resp = FileResponse(f.open("rb"), content_type="application/vnd.pmtiles")
        resp["Accept-Ranges"] = "bytes"
        return resp
    if m.group(1) == "":                     # "bytes=-500": the last 500 bytes
        start, end = max(size - int(m.group(2)), 0), size - 1
    else:
        start = int(m.group(1))
        end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
    if start >= size or start > end:
        resp = HttpResponse(status=416)
        resp["Content-Range"] = f"bytes */{size}"
        return resp
    with f.open("rb") as fh:
        fh.seek(start)
        data = fh.read(end - start + 1)
    resp = HttpResponse(data, status=206, content_type="application/vnd.pmtiles")
    resp["Content-Range"] = f"bytes {start}-{end}/{size}"
    resp["Accept-Ranges"] = "bytes"
    resp["Cache-Control"] = "private, max-age=86400"
    return resp


@login_required
@require_GET
def help_page(request):
    return render(request, "dashboard/help.html", {"vet_phone": vet_phone()})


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
            "history": health_history(list(animal.treatments.all()),
                                      animal.alerts.filter(status=Alert.VET_FOUND)),
            "today": timezone.localdate(),
            "days": days,
            "day_choices": SERIES_DAYS,
            "simulated_data": animal.simulated
            or animal.measurements.filter(simulated=True).exists(),
        },
    )


@login_required
@require_GET
def alert_detail(request, alert_id):
    """One alert: what the collar saw, the farmer's check, the messages to the vet, history."""
    alert = get_object_or_404(
        Alert.objects.select_related("animal").prefetch_related("events__user", "notifications"),
        pk=alert_id,
    )
    return render(request, "dashboard/alert.html", {
        "alert": alert,
        # the farmer's last check (exam app) and the messages sent to the vet
        "last_check": alert.exams.filter(kind="farmer").select_related("examined_by").first(),
        "vet_notices": alert.vet_notifications.all(),
        "simulated_data": alert.simulated,
    })


@login_required
@require_POST
def alert_status(request, alert_id):
    get_object_or_404(Alert, pk=alert_id)
    to_status = request.POST.get("status", "")
    if not request.user.has_perm(status_permission(to_status)):
        messages.error(request, "Your account cannot do this. Ask the farm manager.")
        return redirect("dashboard:alert", alert_id=alert_id)
    try:
        alert = change_status(alert_id, to_status, request.user, request.POST.get("note", ""),
                              request.POST.get("finding", ""))
        messages.success(
            request, f"Cow #{alert.animal.tag}: {STATUS_PLAIN.get(alert.status, alert.status).lower()}."
        )
        given = request.POST.get("treatment", "").strip()[:500]
        if alert.status == Alert.VET_FOUND and given and request.user.has_perm(ADD_TREATMENT):
            Treatment.objects.create(animal=alert.animal, alert=alert, given_on=timezone.localdate(),
                                     illness=alert.vet_finding, treatment=given,
                                     vet_name=request.POST.get("vet_name", "").strip()[:100],
                                     recorded_by=request.user)
    except TransitionError as exc:
        messages.error(request, str(exc))
    return _back(request, "dashboard:index")


@login_required
@require_POST
def animal_name(request, tag):
    """The farmer gives a cow her name (shown everywhere next to her tag)."""
    animal = get_object_or_404(Animal, tag=tag)
    if not request.user.has_perm(NAME_ANIMAL):
        messages.error(request, "Your account cannot do this. Ask the farm manager.")
        return _back(request, "dashboard:index")
    form = AnimalNameForm(request.POST, instance=animal)
    if form.is_valid():
        form.save()
        messages.success(request, f"Cow #{tag} is now called {animal.name or '(no name)'}.")
    else:
        messages.error(request, "The name is too long (64 letters at most).")
    return _back(request, "dashboard:index")


@login_required
@require_POST
def treatment_add(request, tag):
    """The farmer writes down what the vet gave (the vet does not use the app)."""
    animal = get_object_or_404(Animal, tag=tag)
    if not request.user.has_perm(ADD_TREATMENT):
        messages.error(request, "Your account cannot do this. Ask the farm manager.")
        return _back(request, "dashboard:index")
    form = TreatmentForm(request.POST)
    if form.is_valid():
        t = form.save(commit=False)
        t.animal, t.recorded_by = animal, request.user
        t.save()
        messages.success(request, f"Treatment saved for cow #{tag}.")
    else:
        messages.error(request, "Treatment not saved: " + " ".join(
            f"{form.fields[f].label}: {e[0]}" for f, e in form.errors.items() if f in form.fields))
    return _back(request, "dashboard:index")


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
        messages.error(request, "Your account cannot close the herd warning.")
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
    """What the closed alerts say about the collar's AI. For people; changes nothing."""
    from exam.learning import learning_summary

    stats = alert_feedback()
    learning = learning_summary()
    return render(request, "dashboard/feedback.html", {
        "stats": stats, "learning": learning, "simulated_data": stats["simulated"],
        **feedback_view_data(stats, learning),
    })


def _pct(part, whole):
    return round(100 * part / whole) if whole else 0


def feedback_view_data(stats, learning):
    """Shares and progress for the AI feedback page (bars are drawn from these numbers)."""
    from .plain import REASON_PLAIN

    closed = stats["closed"]
    outcomes = [
        {"key": "vet_found", "label": "The vet found an illness", "count": stats["vet_found"]},
        {"key": "resolved", "label": "Fine now", "count": stats["resolved"]},
        {"key": "false_alarm", "label": "False alarm", "count": stats["false_alarm"]},
    ]
    for o in outcomes:
        o["pct"] = _pct(o["count"], closed)
    reasons = [{**r, "label": REASON_PLAIN.get(r["reason"], r["reason"]).capitalize(),
                "false_pct": _pct(r["false_alarm"], r["closed"]), "vet_pct": _pct(r["vet_found"], r["closed"])}
               for r in stats["reasons"]]
    m = learning["min"]
    readiness = []
    for r in learning["readiness"]:
        if not (r["labelled"] or r["disease"] == "fmd"):
            continue
        readiness.append({**r, "bars": [
            {"label": "Vet found it", "have": r["positive"], "need": m["positive"], "pct": min(100, _pct(r["positive"], m["positive"]))},
            {"label": "Vet found something else", "have": r["negative"], "need": m["negative"], "pct": min(100, _pct(r["negative"], m["negative"]))},
            {"label": "All cases", "have": r["labelled"], "need": m["cases"], "pct": min(100, _pct(r["labelled"], m["cases"]))},
        ]})
    return {
        "outcomes": outcomes,
        "reason_rows": reasons,
        "false_share_pct": _pct(stats["false_alarm"], closed) if closed else None,
        "tuning_pct": min(100, _pct(closed, stats["min_for_tuning"])),
        "readiness_rows": readiness,
    }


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
        "offline_map": offline_map_url(),
        "days": days, "day_choices": OUTBREAK_DAYS,
        "herd_alerts": HerdAlert.objects.filter(opened_at__gte=timezone.now() - timedelta(days=days))
        .prefetch_related("alerts__animal"),
        "simulated_data": any_simulated_data(),
    })


def _outcome(alert):
    """Map category of one alert: the vet found an illness > open > closed."""
    if alert.status == Alert.VET_FOUND:
        return "confirmed"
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
              .select_related("animal").order_by("opened_at"))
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
    """The old phone page (/m/, the "To do" list) was removed on 2026-12-30: phones use Home.
    Kept as a redirect so an app installed on a phone still opens."""
    return redirect("dashboard:index")


@require_GET
def manifest(request):
    data = {
        "name": "Livestock Monitor", "short_name": "Livestock",
        "description": "Herd alerts from collar measurements. Anomaly detection, not diagnosis.",
        "start_url": "/", "scope": "/", "display": "standalone",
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
