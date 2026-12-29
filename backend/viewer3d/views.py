import mimetypes

from django.http import FileResponse, Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .catalog import featured_and_others, load_catalog, resolve_inside

CONTENT_TYPES = {".glb": "model/gltf-binary", ".svg": "image/svg+xml", ".webp": "image/webp"}


@require_GET
def index(request):
    catalog = load_catalog()
    featured, others = featured_and_others(catalog)
    return render(request, "viewer3d/index.html",
                  {"catalog": catalog, "featured": featured, "others": others,
                   "from_alert": _from_alert(request)})


def _from_alert(request):
    """The alert the user came from (?alert=<id>, logged-in users only), for a link back."""
    raw = request.GET.get("alert", "")
    if not raw.isdigit() or not request.user.is_authenticated:
        return None
    from alerts.models import Alert

    return Alert.objects.select_related("animal").filter(pk=int(raw)).first()


@require_GET
def asset(request, name):
    """Serves a file of assets/3d/ only if catalog.json lists it."""
    item = load_catalog().get_file(name)
    if item is None:
        raise Http404("Not in the catalog.")
    path = resolve_inside(name)
    if path is None:
        raise Http404("Not in the catalog.")
    suffix = path.suffix.lower()
    content_type = CONTENT_TYPES.get(suffix) or mimetypes.guess_type(path.name)[0]
    try:
        handle = path.open("rb")
    except FileNotFoundError:
        raise Http404("File missing.")
    response = FileResponse(handle, content_type=content_type or "application/octet-stream")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "public, max-age=3600"
    if suffix == ".svg":
        # An SVG can contain scripts: never let it run if opened directly.
        response["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
    return response
