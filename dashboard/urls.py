from django.urls import path

from dashboard import views


app_name = "dashboard"

urlpatterns = [
    path("", views.home, name="home"),
    path("upload/", views.upload_csv, name="upload_csv"),
    path("analise/", views.analysis, name="analysis"),
]
