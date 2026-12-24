"""Checks on uploaded lab files. The type is read from the file's first bytes, not trusted from
its name or from the browser: a renamed executable is refused."""
from django.conf import settings
from django.core.exceptions import ValidationError

# (signature check, content type, kind, extension)
SIGNATURES = [
    (lambda h: h.startswith(b"\xff\xd8\xff"), "image/jpeg", "image", ".jpg"),
    (lambda h: h.startswith(b"\x89PNG\r\n\x1a\n"), "image/png", "image", ".png"),
    (lambda h: h[:4] == b"RIFF" and h[8:12] == b"WEBP", "image/webp", "image", ".webp"),
    (lambda h: h.startswith(b"%PDF-"), "application/pdf", "pdf", ".pdf"),
]
ALLOWED_TEXT = "JPEG, PNG, WebP images or PDF reports"


def max_bytes():
    return int(settings.LAB_MAX_UPLOAD_MB) * 1024 * 1024


def inspect(upload):
    """Return (content_type, kind, extension) for an accepted file, else raise ValidationError."""
    if upload.size == 0:
        raise ValidationError(f"{upload.name}: the file is empty.")
    if upload.size > max_bytes():
        raise ValidationError(f"{upload.name}: larger than {settings.LAB_MAX_UPLOAD_MB} MB.")
    upload.seek(0)
    head = upload.read(16)
    upload.seek(0)
    for check, content_type, kind, ext in SIGNATURES:
        if check(head):
            return content_type, kind, ext
    raise ValidationError(f"{upload.name}: not an accepted file ({ALLOWED_TEXT}).")
