"""Notifications (SMS). NOTIFY_BACKEND in .env chooses the implementation.

- console: prints the SMS in the server console (no message is really sent).
- huawei:  Huawei SMN (Phase 3, not implemented).
"""
from django.conf import settings


def get_backend():
    if settings.NOTIFY_BACKEND == "huawei":
        from .huawei import SmnNotificationBackend

        return SmnNotificationBackend()
    from .console import ConsoleNotificationBackend

    return ConsoleNotificationBackend()
