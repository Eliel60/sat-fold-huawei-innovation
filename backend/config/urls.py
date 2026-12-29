from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from herd.views import AnimalRegisterView
from telemetry.views import IotdaPushView, TelemetryIngestView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("api/herd/animals/", AnimalRegisterView.as_view(), name="herd-register"),
    path("api/telemetry/", TelemetryIngestView.as_view(), name="telemetry-ingest"),
    path("api/iotda/push/", IotdaPushView.as_view(), name="iotda-push"),
    path("3d/", include("viewer3d.urls")),
    path("", include("lab.urls")),
    path("", include("exam.urls")),
    path("", include("dashboard.urls")),
]
