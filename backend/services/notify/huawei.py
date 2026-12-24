"""Huawei SMN (Simple Message Notification), Phase 3. Not implemented: use NOTIFY_BACKEND=console."""


class SmnNotificationBackend:
    name = "huawei"

    def send_sms(self, recipients, text):
        raise NotImplementedError("Huawei SMN is Phase 3; use NOTIFY_BACKEND=console")
