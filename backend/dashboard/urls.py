from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.index, name="index"),
    path("map/", views.herd_map, name="map"),
    path("map/farm.pmtiles", views.offline_map, name="offline-map"),
    path("animals/<str:tag>/", views.animal_detail, name="animal"),
    path("animals/<str:tag>/name/", views.animal_name, name="animal-name"),
    path("animals/<str:tag>/treatments/", views.treatment_add, name="treatment-add"),
    path("alerts/<int:alert_id>/", views.alert_detail, name="alert"),
    path("alerts/<int:alert_id>/status/", views.alert_status, name="alert-status"),
    path("api/dashboard/animals/", views.api_animals, name="api-animals"),
    path("api/dashboard/animals/<str:tag>/series/", views.api_series, name="api-series"),
    path("herd-alerts/<int:herd_id>/close/", views.herd_alert_close, name="herd-alert-close"),
    path("feedback/", views.feedback, name="feedback"),
    path("outbreak/", views.outbreak, name="outbreak"),
    path("api/dashboard/outbreak/", views.api_outbreak, name="api-outbreak"),
    path("m/", views.mobile, name="mobile"),
    path("help/", views.help_page, name="help"),
    path("manifest.webmanifest", views.manifest, name="manifest"),
    path("sw.js", views.service_worker, name="service-worker"),
]
