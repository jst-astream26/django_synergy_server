from django.urls import path
from . import views

#urlpatterns = [
#    path('operator-shift/', views.operator_shift_view, name='operator_shift_view'),  # current shift
app_name = "logstats"

urlpatterns = [

    # 🔹 Current shift (no ID)
    path(
        "operator-shift/",
        views.operator_shift_view,
        name="operator_shift_view"
    ),

    path(
        "operator-shift/<int:shift_id>/",
        views.operator_shift_view,
        name="operator_shift_view"
    ),

    path(
        "operator_shift_logs_partial/<int:shift_id>/partial/",
        views.operator_shift_logs_partial,
        name="operator_shift_logs_partial"
    ),

    path("custom-logs/", views.custom_log_analysis, name="custom_log_analysis"),

    # 🔹 AJAX endpoints
    path(
        "update-cause/<int:log_id>/",
        views.update_plantlog_cause,
        name="update_plantlog_cause"
    ),

    path(
        "delete-cause/<int:log_id>/",
        views.delete_plantlog_cause,
        name="delete_plantlog_cause"
    ),
    path(
        "shift/<int:shift_id>/update-kpis/",
        views.update_shift_kpis,
        name="update_shift_kpis"
    ),

    path("shift/<int:shift_id>/kpis/",
         views.shift_kpis_partial,
         name="shift_kpis_partial"),

    path("shift/<int:shift_id>/line/",
         views.line_dashboard_partial,
         name="line_dashboard_partial"),


    path("form/event/<int:shift_id>/", views.event_form_view, name="event_form"),
    path("form/activity/<int:shift_id>/", views.activity_form_view, name="activity_form"),
    path("form/misc/<int:shift_id>/", views.misc_form_view, name="misc_form"),

    # ✅ unified manual PlantLog entry
    path(
        "plantlog/manual/<int:shift_id>/",
        views.plantlog_manual_entry,
        name="plantlog_manual"
    ),

    #path(
    #    "plantlog/edit/<int:log_id>/",
    #    views.plantlog_edit,
    #    name="plantlog_edit"
    #),

    path(
        "plantlog/update/<int:log_id>/",
        views.plantlog_update,
        name="plantlog_update"
    ),

    # urls.py
    path("htmx/check-activity/", views.check_activity_duplicate, name="check_activity"),
    path(
        "plantlog/daily/",
        views.composite_plantlog_view,
        name="composite_plantlog"
    ),
    path(
        "plantlog_list_partial/",
        views.plantlog_list_partial,
        name="plantlog_list_partial"
    ),
    path(
        "plantlog/partial/current-shift/",
        views.plantlog_list_current_shift_partial,
        name="plantlog_list_current_shift_partial"
    ),

    path(
        "plantlog/edit/<int:pk>/",
        views.plantlog_edit_partial,
        name="plantlog_edit_partial",
    ),

    # logstats/urls.py
    path("submit_misc/<int:shift_id>/", views.submit_misc_log, name="submit_misc"),
    path("submit_event/<int:shift_id>/", views.submit_event, name="submit_event"),
    path("submit_activity/<int:shift_id>/", views.submit_activity, name="submit_activity"),
]



#urlpatterns = [

#    # 🔹 Current shift (no ID)
#    path(
#        "operator-shift/",
#        views.operator_shift_view,
#        name="operator_shift_view"
#    ),
#    path('operator-shift/<int:shift_id>/', views.operator_shift_view, name='operator_shift_detail'),  # specific shift
#    path("custom-logs/", views.custom_log_analysis, name="custom_log_analysis"),

#    # AJAX endpoints for PlantLog causes
#    path(
#        "<int:log_id>/update_cause/",
#        views.update_plantlog_cause,
#        name="update_plantlog_cause"
#    ),
#    path(
#        "<int:log_id>/delete_cause/",
#        views.delete_plantlog_cause,
#        name="delete_plantlog_cause"
#    ),
#]

