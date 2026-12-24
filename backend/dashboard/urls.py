from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.index, name="index"),
    path("animals/<str:tag>/", views.animal_detail, name="animal"),
    path("alerts/<int:alert_id>/", views.alert_detail, name="alert"),
    path("alerts/<int:alert_id>/status/", views.alert_status, name="alert-status"),
    path("api/dashboard/animals/", views.api_animals, name="api-animals"),
    path("api/dashboard/animals/<str:tag>/series/", views.api_series, name="api-series"),
]
