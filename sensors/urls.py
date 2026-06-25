from django.urls import path
from . import views

app_name = 'sensors'     # REQUIRED for namespace

urlpatterns = [
    path("", views.home, name="home"),
    path("home/", views.home, name="home"),

    # Authentication
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("password_reset/", views.password_reset_request, name="password_reset"),
    path("password_reset_confirm/", views.password_reset_confirm, name="password_reset_confirm"),

    # Dashboard
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/partial/", views.dashboard_partial, name="dashboard_partial"),
    path("update_dashboard_choice/", views.update_dashboard_choice, name="update_dashboard_choice"),
    path("add_slot/", views.add_slot, name="add_slot"),

    # Sensors
    path("get_sensor_order/", views.get_sensor_order, name="get_sensor_order"),
    path("save_sensor_order/", views.save_sensor_order, name="save_sensor_order"),
    path("sensor/<str:sensor_id>/", views.sensor_detail, name="sensor_detail"),
    path("update/<int:sensor_id>/", views.update_sensor_settings, name="update_sensor_settings"),
    path("sensors/<str:sensor_id>/update_thresholds/", views.update_thresholds, name="update_thresholds"),

    # Data / API
    path("api/sensor/<str:sensor_id>/", views.sensor_data, name="sensor_data"),
    path("api/sensor_history/", views.sensor_history_api, name="sensor_history_api"),
    path("get_active_users/", views.get_active_users, name="get_active_users"),

    # Analytics / Documents
    path("ai_analysis/<str:sensor_id>/", views.ai_analysis_view, name="ai_analysis"),
    path("documents/", views.documents_browser, name="documents_browser"),

    # Historical Data
    path("history/<str:sensor_id>/", views.sensor_history, name="sensor_history"),
]

