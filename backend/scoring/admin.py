from django.contrib import admin

from .models import Score


@admin.register(Score)
class ScoreAdmin(admin.ModelAdmin):
    list_display = ("animal", "ts", "score", "threshold", "is_anomaly", "model_version", "simulated")
    list_filter = ("is_anomaly", "simulated", "model_version")
    search_fields = ("animal__tag",)
    readonly_fields = [f.name for f in Score._meta.fields]
