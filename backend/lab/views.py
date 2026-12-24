from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_GET, require_POST

from alerts.models import Alert

from . import services
from .forms import ResultForm, SampleForm
from .models import LabFile, LabSample


def _back(alert_id):
    return redirect("dashboard:alert", alert_id=alert_id)


@login_required
@require_POST
def sample_create(request, alert_id):
    alert = get_object_or_404(Alert, pk=alert_id)
    form = SampleForm(request.POST)
    if form.is_valid():
        services.add_sample(alert, request.user, **form.cleaned_data)
        messages.success(request, "Sample recorded. Enter the lab result when it arrives.")
    else:
        messages.error(request, "Sample not recorded: " + "; ".join(
            f"{k}: {' '.join(v)}" for k, v in form.errors.items()))
    return _back(alert.pk)


@login_required
@require_POST
def sample_result(request, sample_id):
    sample = get_object_or_404(LabSample, pk=sample_id)
    form = ResultForm(request.POST)
    if form.is_valid():
        services.set_result(sample, request.user, form.cleaned_data["result"],
                            form.cleaned_data["result_at"], form.cleaned_data["note"])
        messages.success(request, f"Lab result recorded: {sample.get_result_display()}.")
    else:
        messages.error(request, "Result not recorded: check the form.")
    return _back(sample.alert_id)


@login_required
@require_POST
def files_upload(request, sample_id):
    sample = get_object_or_404(LabSample, pk=sample_id)
    try:
        stored = services.add_files(sample, request.user, request.FILES.getlist("files"),
                                    request.POST.get("caption", ""))
        messages.success(request, f"{len(stored)} file(s) added to the lab record.")
    except ValidationError as exc:
        messages.error(request, "No file added: " + " ".join(exc.messages))
    return _back(sample.alert_id)


@login_required
@require_GET
def file_view(request, file_id):
    """Lab files are private: served only to logged-in users, never as a public static file."""
    lab_file = get_object_or_404(LabFile, pk=file_id)
    try:
        handle = lab_file.file.open("rb")
    except FileNotFoundError:
        raise Http404("File missing on disk.")
    response = FileResponse(handle, content_type=lab_file.content_type,
                            as_attachment=request.GET.get("download") == "1",
                            filename=lab_file.original_name)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, max-age=600"
    if lab_file.kind == LabFile.IMAGE:  # PDFs need the browser's viewer, which a sandbox blocks
        response["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox"
    return response
