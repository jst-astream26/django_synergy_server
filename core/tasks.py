# core/tasks.py

from celery import shared_task
from django.utils import timezone
from .models import PlcTag, PlcSensorBridge, SensorReading

from datetime import timedelta
from .models import DriveData, AutoLogConfig, LogSheet
from django.db import transaction
from .utils import get_shift_for_dt ##adjustment made into core/utils/__init__.py
### or from core.utils.utils import get_shift_for_dt

@shared_task
def autolog_check_and_create():
    """
    Find the highest-priority DriveData with current_value == 0 that has been stopped
    for at least `time_gap_minutes` and create a LogSheet entry (auto_generated=True).
    """
    cfg = AutoLogConfig.objects.first()
    if not cfg or not cfg.auto_enabled:
        return {"status":"disabled"}

    gap = cfg.time_gap_minutes
    threshold = timezone.now() - timedelta(minutes=gap)

    # Filter candidate drives: current_value == 0
    candidates = DriveData.objects.filter(current_value=0).order_by("-priority_score")
    if not candidates.exists():
        return {"status":"no_candidates"}

    # Determine candidate that has been stopped >= threshold.
    chosen = None
    for d in candidates:
        # prefer using a timestamp field if DriveData maintains it
        last_stamp = getattr(d, "last_stopped", None) or getattr(d, "last_updated", None)
        if last_stamp:
            if last_stamp <= threshold:
                chosen = d
                break
        else:
            # If no timestamp, assume it's eligible (conservative)
            chosen = d
            break

    if not chosen:
        return {"status":"no_drive_old_enough"}

    # Ensure we don't duplicate: only create if there is no open log for this drive
    open_log = LogSheet.objects.filter(drive=chosen, end_time__isnull=True).first()
    if open_log:
        return {"status":"already_open_log", "drive_id": chosen.id}

    with transaction.atomic():
        shift_label = get_shift_for_dt(timezone.now())[0]
        L = LogSheet.objects.create(
            drive=chosen,
            start_time=timezone.now(),
            auto_generated=True,
            shift=shift_label
        )
    return {"status":"created", "drive_id": chosen.id, "log_id": L.id}


###............Used by signals....commented for good.....###############
##@shared_task
##def create_sensor_reading_task(plc_tag_id):
##    """
##    Celery task to asynchronously create new SensorReading records
##    for sensors mapped to this PlcTag.
##    """
##    try:
##        tag = PlcTag.objects.get(pk=plc_tag_id)
##    except PlcTag.DoesNotExist:
##        return

##    mappings = PlcSensorBridge.objects.select_related("plcBridge_sensor").filter(plcBridge_tag=tag)

##    for mapping in mappings:
##        sensor = mapping.plcBridge_sensor
##        field_name = mapping.field_name

##        # Prepare values for this sensor reading
##        field_values = {field_name: tag.tag_cur_value}

##        # Optionally inherit last reading values for missing fields
##        last = sensor.readings.order_by("-timestamp").first()
##        if last:
##            for f in SensorReading._meta.get_fields():
##                if f.name not in field_values and hasattr(last, f.name):
##                    field_values[f.name] = getattr(last, f.name)

##        # Create the new reading
##        SensorReading.objects.create(
##            sensor=sensor,
##            timestamp=timezone.now(),
##            **field_values
##        )

##        # Update sensor's quick status
##        sensor.last_value = tag.current_value or 0.0
##        sensor.last_updated = timezone.now()
##        sensor.save(update_fields=["last_value", "last_updated"])

