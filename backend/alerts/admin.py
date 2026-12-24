from django.contrib import admin

from .models import Alert, AlertEvent


class AlertEventInline(admin.TabularInline):
    model = AlertEvent
    extra = 0
    readonly_fields = ("from_status", "to_status", "user", "at", "note")
    can_delete = False


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ("id", "animal", "status", "opened_at", "anomaly_count", "simulated")
    list_filter = ("status", "simulated")
    inlines = [AlertEventInline]
