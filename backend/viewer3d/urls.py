from django.urls import path

from . import views

app_name = "viewer3d"

urlpatterns = [
    path("", views.index, name="index"),
    path("files/<path:name>", views.asset, name="asset"),
]
