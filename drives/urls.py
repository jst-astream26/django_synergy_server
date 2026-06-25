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
    ##path('live_feed/', views.live_feed, name='live_feed'),
    ##path('video_feed/', views.video_feed, name='video_feed'),
    ##path('videos/', views.video_list, name='video_list'),
    ###path('live_feed/<str:camera_url>/', views.live_feed, name='live_feed'),
    ##path('camera_feed/', views.camera_feed, name='camera_feed'),
    ##path('camera_view/', views.camera_view, name='camera_view'),
    ##path("drawings", views.drawings, name="mcc_drawings"),
    ##path("Devices/", views.device_view, name="device_form"),
    ###path("UserMaps/", views.customer_mapView, name="user_map_form"),
    ##path('userRequest/', views.userRequest, name='userRequest'),
    ##path('submitStatus/', views.submitStatus, name='submitStatus'),
    ##path('<str:customerName>/', views.customerMapView, name='HOMEPAGE'),   
    ##path('customerMapView/<str:customerName>/', views.customerMapView, name='customerMapView'),
    ###path('<str:customerName>/', views.customerHomepage, name='HOMEPAGE'),    
    ##path('get_object_data/<int:object_id>/', views.get_object_data, name='get_object_data'),
    ### Use a capturing group to capture a numeric value
    ###re_path(r'^homeview/(?P<str:customer_name>\d+)/$', views.customerHomepage, name='HOMEPAGE'),
]