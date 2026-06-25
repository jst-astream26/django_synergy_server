from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import (
    AssetState,
    DepartmentActivity,
    Event,
    CauseChoice,
    ShiftLog,
    PlantLog,
)
@admin.register(AssetState)
class AssetStateAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "state",
        "drive",
        "plc",
        "shift",
        "start_time",
        "end_time",
    )
    list_filter = ("state", "shift", "drive", "plc")
    search_fields = (
        "drive__drive_name",
        "plc__plc_name",
    )
    ordering = ("-start_time",)

@admin.register(DepartmentActivity)
class DepartmentActivityAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "department",
        "activity_type",
        "asset_state",
        "drive_display",
        "plc_display",
        "shift",
        "start_time",
        "end_time",
    )

    list_filter = ("department", "activity_type", "shift")
    search_fields = (
        "asset_state__drive__drive_name",
        "asset_state__plc__plc_name",
        "remarks",
    )
    ordering = ("-start_time",)

    @admin.display(description="Drive")
    def drive_display(self, obj):
        return obj.asset_state.drive if obj.asset_state else None

    @admin.display(description="PLC")
    def plc_display(self, obj):
        return obj.asset_state.plc if obj.asset_state else None


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "event_type",
        "drive",
        "plc",
        "timestamp",
    )
    list_filter = ("event_type",)
    search_fields = ("drive__name", "plc__name")
    ordering = ("-timestamp",)


@admin.register(CauseChoice)
class CauseChoiceAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "error_code",
        "error_description",
        "drive",
        "plc",
        "department_code",
    )
    list_filter = ("department_code", "drive", "plc")
    search_fields = ("error_code", "error_description")

@admin.register(ShiftLog)
class ShiftLogAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "plant",
        "date",
        "shift",
        "operator_1",
        "supervisor",
        "total_run_time_min_A",
        "total_down_time_min_A",
        "availability_percent_A",
        "total_run_time_min_B",
        "total_down_time_min_B",
        "availability_percent_B",
        "is_locked",
    )
    list_filter = ("plant", "shift", "is_locked")
    search_fields = ("plant", "operator_1__username")
    ordering = ("-date", "shift")

@admin.register(PlantLog)
#class PlantLogAdmin(admin.ModelAdmin):
class PlantLogAdmin(SimpleHistoryAdmin):
    list_display = (
        "id",
        "start_time",
        "end_time",
        "duration_minutes",
        "asset_state",
        "drive_display",
        "plc_display",
        "cause",
        "operator",
        "supervisor",
        "is_deleted",
        "updated_at",
    )

    list_filter = (
        "asset_state__state",
        "cause",
        "operator",
    )

    search_fields = (
        "asset_state__drive__drive_name",
        "asset_state__plc__plc_name",
        "cause__error_code",
        "remarks",
    )

    ordering = ("-start_time",)
    readonly_fields = ("updated_at", "timestamp",)

    @admin.display(description="Drive")
    def drive_display(self, obj):
        return obj.asset_state.drive if obj.asset_state else None

    @admin.display(description="PLC")
    def plc_display(self, obj):
        return obj.asset_state.plc if obj.asset_state else None


#@admin.register(PlantLog)
#class PlantLogAdmin(admin.ModelAdmin):
#    list_display = (
#        "id",
#        "start_time",
#        "end_time",
#        "duration_minutes",
#        "drive",
#        "plc",
#        "asset_state",
#        "cause",
#        "operator",
#        "supervisor",
#    )

#    list_filter = (
#        "drive",
#        "plc",
#        "asset_state__state",
#        "cause",
#        "operator",
#    )

#    search_fields = (
#        "drive__name",
#        "plc__name",
#        "cause__code",
#        "remarks",
#    )

#    ordering = ("-start_time",)

#    readonly_fields = ("timestamp",)


