#core/admin.py
from django.contrib import admin
from .models import Sensor, SensorReading, UserDashboardPreference, PlcDevice, PlcTag, TagReading, DriveData, PlcSensorBridge
from .models import AutoLogConfig, LogSheet

@admin.register(AutoLogConfig)
class AutoLogConfigAdmin(admin.ModelAdmin):
    list_display = ("auto_enabled", "time_gap_minutes", "updated_at")
    readonly_fields = ("created_at","updated_at")

@admin.register(LogSheet)
class LogSheetAdmin(admin.ModelAdmin):
    list_display = ("drive", "start_time", "end_time", "auto_generated", "created_by")
    list_filter = ("auto_generated", "drive")
    search_fields = ("drive__drive_name", "reason")
    readonly_fields = ("created_at",)

@admin.register(PlcSensorBridge)
class PlcSensorBridgeAdmin(admin.ModelAdmin):
    list_display = (
        "plcBridge_sensor",
        "field_name",
        "plcBridge_tag",
        "plcBridge_drive",
    )
    list_filter = ("field_name", "plcBridge_sensor__sensor_type",)
    search_fields = (
        "plcBridge_sensor__sensor_id",
        "plcBridge_tag__name",
        "plcBridge_drive__drive_name",
    )
    autocomplete_fields = (
        "plcBridge_sensor",
        "plcBridge_tag",
        "plcBridge_drive",
    )

    # Optional: make tag and field editable directly from list view
    list_editable = ("field_name", "plcBridge_tag")

    # Optional: organize fields nicely in the edit form
    fieldsets = (
        (None, {
            "fields": (
                "plcBridge_sensor",
                "plcBridge_drive",
                "field_name",
                "plcBridge_tag",
            )
        }),
    )


@admin.register(DriveData)
class DriveDataAdmin(admin.ModelAdmin):
    list_display = ("drive_id", "drive_name", "self_tag",
                    "drive_cur_value", "priority_score", "dept_working",  

    )
    search_fields = ("drive_id", "drive_name", "self_tag__tag_mem_address",
                     "wh_plant", "wh_section",
    )
    list_editable = ("drive_name", "drive_cur_value", "priority_score", "dept_working")


@admin.register(PlcDevice)
class PlcDeviceAdmin(admin.ModelAdmin):
    #list_display = ("plc_id", "plc_name", 
    #                "plc_make", "plc_ip1",
    #                "plc_ip2",
    #)
    list_display = (
        "plc_id", "plc_name","plc_userdefined_name",
        "plc_make", "plc_status",
        "plc_info1", "plc_info2", "plc_info3", "plc_info4",
        "plc_ip1", "plc_ip2", "plc_ip3", "plc_ip4",
    )
    search_fields = ("plc_plant", "plc_make",)
    list_editable = ("plc_name", "plc_status",
                     "plc_info1", "plc_info2", 
                     "plc_info3", "plc_info4",
                     "plc_ip1", "plc_ip2", "plc_ip3", "plc_ip4",
    )

@admin.register(PlcTag)
class PlcTagAdmin(admin.ModelAdmin):
    list_display = ("id", "tag_mem_address", "tag_name", "tag_description", "tag_rtp_address",
                   "tag_io_address", "tag_plc", "tag_cur_value",
                   "tag_type",  
    )
    search_fields = ("tag_mem_address", "tag_io_address", 
                    "tag_plc", "tag_type",
    )
    list_editable = ("tag_name", "tag_description", "tag_io_address",
                     "tag_cur_value", "tag_type", "tag_rtp_address"
        
    )
    #DJ Rule: all list_editable must be present in list_display

@admin.register(TagReading)
class TagReadingAdmin(admin.ModelAdmin):
    list_display = ("tag","current_value", "timestamp")
    list_filter = ("tag", "timestamp")
    search_fields = ("tag__tag_mem_address",)
    ordring = ("-timestamp",)

@admin.register(Sensor)
class SensorAdmin(admin.ModelAdmin):
    list_display = (
        "sensor_id",
        "location",
        "overcurrent_threshold",
        "undercurrent_threshold",
        "buzzer_enabled",
        "panel_height",
    )
    search_fields = ("sensor_id", "location")
    list_editable = (
        "overcurrent_threshold",
        "undercurrent_threshold",
        "buzzer_enabled",
        "panel_height",
    )

@admin.register(SensorReading)
class SensorReadingAdmin(admin.ModelAdmin):
    list_display = ("sensor", "current_value", "timestamp")
    list_filter = ("sensor", "timestamp")
    search_fields = ("sensor__sensor_id",)
    ordering = ("-timestamp",)

@admin.register(UserDashboardPreference)
class UserDashboardPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "selected_sensors")
    list_editable = (
        "selected_sensors",
    )