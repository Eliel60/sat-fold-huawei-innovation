"""Lab follow-up actions. Every action records who did it and when."""
from pathlib import PurePosixPath

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .files import inspect
from .models import LabFile, LabSample

MAX_FILES_PER_UPLOAD = 10


def add_sample(alert, user, **fields):
    return LabSample.objects.create(alert=alert, taken_by=user, simulated=alert.simulated, **fields)


def set_result(sample, user, result, result_at=None, note=""):
    if result not in dict(LabSample.RESULTS):
        raise ValidationError("Unknown result.")
    sample.result = result
    sample.result_at = None if result == LabSample.PENDING else (result_at or timezone.now())
    sample.result_by = None if result == LabSample.PENDING else user
    sample.result_note = note[:500]
    sample.save(update_fields=["result", "result_at", "result_by", "result_note"])
    return sample


def add_files(sample, user, uploads, caption=""):
    """Check every file first; store all of them or none."""
    if not uploads:
        raise ValidationError("Choose at least one file.")
    if len(uploads) > MAX_FILES_PER_UPLOAD:
        raise ValidationError(f"At most {MAX_FILES_PER_UPLOAD} files at a time.")
    checked = [(u, *inspect(u)) for u in uploads]  # raises before anything is stored
    now = timezone.now()
    stored = []
    with transaction.atomic():
        for upload, content_type, kind, ext in checked:
            name = PurePosixPath(upload.name).name[:200]
            upload.name = f"upload{ext}"  # extension from the content, not from the user
            stored.append(LabFile.objects.create(
                sample=sample, file=upload, kind=kind, content_type=content_type,
                original_name=name, size=upload.size, caption=caption[:200],
                uploaded_by=user, uploaded_at=now,
            ))
    return stored
