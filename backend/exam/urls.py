from django.urls import path

from . import views

app_name = "exam"

urlpatterns = [
    path("alerts/<int:alert_id>/exam/", views.exam_page, name="page"),
    path("alerts/<int:alert_id>/exam/assess/", views.assess_view, name="assess"),
    path("exam/cow.glb", views.cow_model, name="cow-model"),
]
