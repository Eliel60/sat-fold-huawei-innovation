from django.contrib import admin

from .models import Alert, AlertEvent, HerdAlert, Notification


class AlertEventInline(admin.TabularInline):
    model = AlertEvent
    extra = 0
    readonly_fields = ("from_status", "to_status", "user", "at", "note")
    can_delete = False


class NotificationInline(admin.TabularInline):
    model = Notification
    extra = 0
    readonly_fields = ("channel", "backend", "recipients", "text", "sent_at", "error")
    can_delete = False


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ("id", "animal", "status", "opened_at", "anomaly_count", "simulated")
    list_filter = ("status", "simulated")
    inlines = [AlertEventInline, NotificationInline]


@admin.register(HerdAlert)
class HerdAlertAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "opened_at", "window_hours", "simulated", "closed_at", "closed_by")
    list_filter = ("status", "simulated")
    readonly_fields = ("sms_text", "sms_sent_at", "sms_error")
