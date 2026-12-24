from django.urls import path

from . import views

app_name = "lab"

urlpatterns = [
    path("alerts/<int:alert_id>/lab/samples/", views.sample_create, name="sample-create"),
    path("lab/samples/<int:sample_id>/result/", views.sample_result, name="sample-result"),
    path("lab/samples/<int:sample_id>/files/", views.files_upload, name="files-upload"),
    path("lab/files/<int:file_id>/", views.file_view, name="file"),
]
