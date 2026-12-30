from django.urls import path

from exam.views import cow_guide

from . import views

app_name = "viewer3d"

urlpatterns = [
    path("", cow_guide, name="index"),            # the cow guide for farmers
    path("virus/", views.index, name="virus"),    # 3D structures (FMD virus), from an alert
    path("files/<path:name>", views.asset, name="asset"),
]
