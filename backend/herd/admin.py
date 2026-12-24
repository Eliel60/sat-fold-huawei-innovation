from django.contrib import admin

from .models import Animal, Collar


@admin.register(Animal)
class AnimalAdmin(admin.ModelAdmin):
    list_display = ("tag", "name", "species", "simulated")
    list_filter = ("species", "simulated")
    search_fields = ("tag", "name")


@admin.register(Collar)
class CollarAdmin(admin.ModelAdmin):
    list_display = ("device_id", "animal")
    search_fields = ("device_id",)
