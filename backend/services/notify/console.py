"""Console 'SMS': printed in the server window, nothing is sent to a phone."""
import sys


class ConsoleNotificationBackend:
    name = "console"

    def send_sms(self, recipients, text):
        for to in recipients:
            print(f"[SMS -> {to}] {text}", file=sys.stdout, flush=True)
