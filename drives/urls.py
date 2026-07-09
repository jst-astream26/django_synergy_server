# drives/urls.py
from django.urls import path, re_path

from . import views

#app_name = 'modTest'  # This is important if you're using namespaced URLs

app_name = 'drives'     # REQUIRED for namespace

urlpatterns = [
    path('plc-room/', views.plc_room, name='plc_room'),
    path("logs/", views.logs_page, name="log_dashboard"),
    path("api/logs/current_candidate/", views.api_current_candidate, name="api_current_candidate"),
    path("api/logs/create/", views.api_create_log, name="api_create_log"),
    path("api/logs/shift/", views.api_get_logs_shift, name="api_get_logs_shift"),
    path("api/logs/export_pdf/", views.api_export_pdf, name="api_export_pdf"),
    path("<str:room_name>/", views.room, name="room"),
    path("chat/", views.index, name="index"),
    path('room-look1/', views.room_look1, name='room-look1'),
    path("api/plc/update/",views.receive_plc_data_live, name='receive_plc_data_live'),
    path("api/plc/archive/",views.receive_plc_data_archive, name='receive_plc_data_archive'),
]