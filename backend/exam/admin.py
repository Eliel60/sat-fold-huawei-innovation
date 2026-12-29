from django.contrib import admin

from .models import ClinicalExam


@admin.register(ClinicalExam)
class ClinicalExamAdmin(admin.ModelAdmin):
    list_display = ("id", "alert", "examined_by", "examined_at", "simulated")
    list_filter = ("simulated",)
    readonly_fields = ("result",)
