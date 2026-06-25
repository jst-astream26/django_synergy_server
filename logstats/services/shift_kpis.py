from django.utils import timezone
from datetime import timedelta

from datetime import datetime
from logstats.models import PlantLog, ShiftLog
from core.models import DriveData

def calculate_shift_duration_minutes(shift: ShiftLog):
    shift_start, shift_end = get_shift_start_end(
        shift.date, shift.shift
    )

    now = timezone.now()

    effective_end = min(now, shift_end)
    duration = int((effective_end - shift_start).total_seconds() / 60)

    return max(duration, 0)



LINE_A_DRIVE_ID = 1.1
LINE_B_DRIVE_ID = 1.2


def recalculate_shift_kpis(shift: ShiftLog):
    # -------------------------
    # Shift duration
    # -------------------------
    shift_duration = calculate_shift_duration_minutes(shift)

    # -------------------------
    # Read drive tags
    # -------------------------
    run_A = (
        DriveData.objects
        .filter(drive_id=LINE_A_DRIVE_ID)
        .values_list("self_tag", flat=True)
        .first()
    ) or 0

    run_B = (
        DriveData.objects
        .filter(drive_id=LINE_B_DRIVE_ID)
        .values_list("self_tag", flat=True)
        .first()
    ) or 0

    # Clamp safety
    run_A = min(run_A, shift_duration)
    run_B = min(run_B, shift_duration)

    # -------------------------
    # Down times
    # -------------------------
    down_A = max(shift_duration - run_A, 0)
    down_B = max(shift_duration - run_B, 0)

    # -------------------------
    # Availability
    # -------------------------
    avail_A = (run_A / shift_duration * 100) if shift_duration else 0
    avail_B = (run_B / shift_duration * 100) if shift_duration else 0

    # -------------------------
    # Persist
    # -------------------------
    shift.shift_duration_min = shift_duration

    shift.total_run_time_min_A = run_A
    shift.total_down_time_min_A = down_A
    shift.availability_percent_A = round(avail_A, 2)

    shift.total_run_time_min_B = run_B
    shift.total_down_time_min_B = down_B
    shift.availability_percent_B = round(avail_B, 2)

    shift.save(update_fields=[
        "shift_duration_min",
        "total_run_time_min_A",
        "total_down_time_min_A",
        "availability_percent_A",
        "total_run_time_min_B",
        "total_down_time_min_B",
        "availability_percent_B",
    ])

