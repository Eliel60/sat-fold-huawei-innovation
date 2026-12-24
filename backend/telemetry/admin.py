from django.contrib import admin

from .models import Measurement


@admin.register(Measurement)
class MeasurementAdmin(admin.ModelAdmin):
    list_display = ("ts", "collar", "animal", "temp_c", "activity", "heart_rate", "source", "simulated")
    list_filter = ("simulated", "source", "collar")
    date_hierarchy = "ts"
    readonly_fields = [f.name for f in Measurement._meta.fields]
