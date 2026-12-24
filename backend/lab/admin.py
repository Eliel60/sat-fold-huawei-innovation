from django.contrib import admin

from .models import LabFile, LabSample


class LabFileInline(admin.TabularInline):
    model = LabFile
    extra = 0
    readonly_fields = ("original_name", "kind", "content_type", "size", "uploaded_by", "uploaded_at")
    fields = ("original_name", "kind", "caption", "size", "uploaded_by", "uploaded_at")


@admin.register(LabSample)
class LabSampleAdmin(admin.ModelAdmin):
    list_display = ("id", "alert", "test", "tested_for", "taken_at", "result", "simulated")
    list_filter = ("result", "test", "simulated")
    inlines = [LabFileInline]
