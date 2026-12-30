from django.contrib import admin

from .models import Animal, Collar, Treatment


@admin.register(Animal)
class AnimalAdmin(admin.ModelAdmin):
    list_display = ("tag", "name", "species", "simulated")
    list_filter = ("species", "simulated")
    search_fields = ("tag", "name")


@admin.register(Collar)
class CollarAdmin(admin.ModelAdmin):
    list_display = ("device_id", "animal")
    search_fields = ("device_id",)


@admin.register(Treatment)
class TreatmentAdmin(admin.ModelAdmin):
    list_display = ("animal", "given_on", "illness", "treatment", "vet_name", "recorded_by")
    list_filter = ("given_on",)
    search_fields = ("animal__tag", "animal__name", "illness", "treatment")
