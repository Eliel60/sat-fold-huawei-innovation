from django.contrib import admin

from .models import FenceBreach, Pasture


@admin.register(Pasture)
class PastureAdmin(admin.ModelAdmin):
    list_display = ("name", "active", "created_at")


@admin.register(FenceBreach)
class FenceBreachAdmin(admin.ModelAdmin):
    list_display = ("id", "animal", "opened_at", "last_outside_at", "closed_at", "simulated")
    list_filter = ("simulated",)
    readonly_fields = ("sms_text", "sms_sent_at", "sms_error")
