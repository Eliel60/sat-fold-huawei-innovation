import hmac

from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission


def _check_ingest_token(request):
    expected = settings.INGEST_TOKEN
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if not expected or scheme != "Token" or not hmac.compare_digest(token, expected):
        raise AuthenticationFailed("Missing or invalid ingest token.")
    return token


class IngestTokenAuthentication(BaseAuthentication):
    """Requires `Authorization: Token <INGEST_TOKEN>` (DATA_CONTRACT §2), returning HTTP 401 on failure."""

    def authenticate(self, request):
        token = _check_ingest_token(request)
        return ("ingest-token", token)

    def authenticate_header(self, request):
        return "Token"


class IngestTokenPermission(BasePermission):
    """Requires `Authorization: Token <INGEST_TOKEN>` (DATA_CONTRACT §2)."""

    def has_permission(self, request, view):
        _check_ingest_token(request)
        return True
