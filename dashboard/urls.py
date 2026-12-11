from django.urls import path

from dashboard import views


app_name = "dashboard"

urlpatterns = [
    path("", views.home, name="home"),
    path("como-usar/", views.how_to_use, name="how_to_use"),
    path("sobre/", views.about, name="about"),
    path("upload/", views.upload_csv, name="upload_csv"),
    path("analise/", views.analysis, name="analysis"),
]
