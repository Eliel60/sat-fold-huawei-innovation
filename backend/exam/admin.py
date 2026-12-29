from django.contrib import admin

from .models import ClinicalExam, VetNotification


@admin.register(ClinicalExam)
class ClinicalExamAdmin(admin.ModelAdmin):
    list_display = ("id", "alert", "kind", "examined_by", "examined_at", "simulated")
    list_filter = ("kind", "simulated")
    readonly_fields = ("result",)


@admin.register(VetNotification)
class VetNotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "alert", "channel", "level", "backend", "sent_at", "error", "simulated")
    list_filter = ("channel", "level", "simulated")
    readonly_fields = [f.name for f in VetNotification._meta.fields]
