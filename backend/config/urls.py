from django.contrib import admin
from django.urls import path

from herd.views import AnimalRegisterView
from telemetry.views import IotdaPushView, TelemetryIngestView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/herd/animals/", AnimalRegisterView.as_view(), name="herd-register"),
    path("api/telemetry/", TelemetryIngestView.as_view(), name="telemetry-ingest"),
    path("api/iotda/push/", IotdaPushView.as_view(), name="iotda-push"),
]
