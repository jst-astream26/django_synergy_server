# reports/urls.py
from django.urls import path
from .views import log_reports

urlpatterns = [
    path("log-reports/", log_reports, name="log_reports"),
]

