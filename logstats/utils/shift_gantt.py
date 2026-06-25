from datetime import timedelta
from django.db.models import Sum

from datetime import datetime, time
from django.utils import timezone
from django.db.models import Q

from logstats.models import PlantLog

SHIFT_TIMES = {
    "A": time(6, 0),
    "B": time(14, 0),
    "C": time(22, 0),
}

def get_shift_gantt_data_for_line(shift, line):
    """
    Returns gantt data for a specific line.
    Includes logs tagged to that line OR 'Both'.
    """

    plant_logs = (
        PlantLog.objects
        .filter(
            shift_log=shift
        )
        .filter(
            Q(asset_line=line) | Q(asset_line="BOTH")
        )
        .select_related(
            "event",
            "department_activity"
        )
        .order_by("start_time")
    )

    return get_shift_gantt_data(shift, plant_logs)

def get_shift_gantt_data(shift, plant_logs):
    """
    Returns structured gantt + availability data
    for a given shift and its PlantLogs
    Downtime is calculated strictly from time overlap.
    """

    # ----- SHIFT TIME -----
    shift_start = getattr(shift, "shift_start", None)
    shift_end = getattr(shift, "shift_end", None)

    if not shift_start or not shift_end:
        shift_start = timezone.make_aware(
            datetime.combine(shift.date, SHIFT_TIMES[shift.shift])
        )
        shift_end = shift_start + timedelta(hours=8)

    total_shift_minutes = int(
        (shift_end - shift_start).total_seconds() / 60
    )

    segments = []
    total_downtime = 0

    plant_logs = plant_logs.order_by("start_time")

    current_pointer = shift_start

    for log in plant_logs:

        if not log.start_time:
            continue

        event_start = max(log.start_time, shift_start)
        event_end = log.end_time or shift_end
        event_end = min(event_end, shift_end)

        if event_end <= event_start:
            continue

        duration = int(
            (event_end - event_start).total_seconds() / 60
        )

        # 1️⃣ ADD GAP (UPTIME)
        if current_pointer < event_start:
            gap_minutes = int(
                (event_start - current_pointer).total_seconds() / 60
            )

            if gap_minutes > 0:
                segments.append({
                    "type": "gap",
                    "duration": gap_minutes,
                    "width_percent": round(
                        (gap_minutes / total_shift_minutes) * 100, 2
                    ),
                })

        # 2️⃣ ADD DOWNTIME
        segments.append({
            "type": "downtime",
            "start": event_start,
            "end": event_end,
            "duration": duration,
            "department": (
                log.department_activity.department
                if log.department_activity else "Unknown"
            ),
            "event": (
                log.event.get_event_type_display()
                if log.event else "Event"
            ),
            "width_percent": round(
                (duration / total_shift_minutes) * 100, 2
            ),
        })

        total_downtime += duration
        current_pointer = event_end

    # 3️⃣ FINAL GAP
    if current_pointer < shift_end:
        gap_minutes = int(
            (shift_end - current_pointer).total_seconds() / 60
        )

        if gap_minutes > 0:
            segments.append({
                "type": "gap",
                "duration": gap_minutes,
                "width_percent": round(
                    (gap_minutes / total_shift_minutes) * 100, 2
                ),
            })

    availability_minutes = total_shift_minutes - total_downtime

    availability_percent = round(
        (availability_minutes / total_shift_minutes) * 100, 2
    ) if total_shift_minutes else 0

    dept_summary = (
        plant_logs.values("department_activity__department")
        .annotate(total=Sum("duration_minutes"))
        .order_by("-total")
    )

    return {
        "shift_start": shift_start,
        "shift_end": shift_end,
        "total_minutes": total_shift_minutes,
        "downtime_minutes": total_downtime,
        "availability_minutes": availability_minutes,
        "availability_percent": availability_percent,
        "segments": segments,
        "department_summary": list(dept_summary),
    }


##def get_shift_gantt_data(shift, plant_logs):
##    """
##    Returns structured gantt + availability data
##    for a given shift and its PlantLogs
##    """

##    # ----- SHIFT TIME -----
##    shift_start = getattr(shift, "shift_start", None)
##    shift_end = getattr(shift, "shift_end", None)

##    if not shift_start or not shift_end:
##        shift_start = timezone.make_aware(
##            datetime.combine(shift.date, SHIFT_TIMES[shift.shift])
##        )
##        shift_end = shift_start + timedelta(hours=8)

##    total_shift_minutes = int(
##        (shift_end - shift_start).total_seconds() / 60
##    )

##    # ----- TOTAL DOWNTIME -----
##    total_downtime = plant_logs.aggregate(
##        total=Sum("duration_minutes")
##    )["total"] or 0

##    availability_minutes = total_shift_minutes - total_downtime

##    availability_percent = round(
##        (availability_minutes / total_shift_minutes) * 100, 2
##    ) if total_shift_minutes else 0

##    ## ----- GANTT SEGMENTS -----
##    #segments = []
    
##    #for log in plant_logs:
##    #    if log.start_time and log.end_time:
##    #        duration = log.duration_minutes or 0

##    #        width_percent = round(
##    #            (duration / total_shift_minutes) * 100, 2
##    #        ) if total_shift_minutes else 0

##    #        segments.append({
##    #            "start": log.start_time,
##    #            "end": log.end_time,
##    #            "duration": duration,
##    #            "department": (
##    #                log.department_activity.department
##    #                if log.department_activity else "Unknown"
##    #            ),
##    #            "event": (
##    #                log.event.get_event_type_display()
##    #                if log.event else "Event"
##    #            ),
##    #            "color": "red",
##    #            "width_percent": width_percent,
##    #        })

##        # ----- GANTT SEGMENTS -----
##    segments = []

##    # VERY IMPORTANT → sort logs
##    plant_logs = plant_logs.order_by("start_time")

##    current_pointer = shift_start

##    for log in plant_logs:
##        if not log.start_time or not log.end_time:
##            continue

##        event_start = log.start_time
##        event_end = log.end_time

##        # --- 1️⃣ ADD GREEN GAP (Availability) ---
##        if current_pointer < event_start:
##            gap_minutes = int(
##                (event_start - current_pointer).total_seconds() / 60
##            )

##            if gap_minutes > 0:
##                gap_width = (gap_minutes / total_shift_minutes) * 100

##                segments.append({
##                    "type": "gap",
##                    "duration": gap_minutes,
##                    "width_percent": round(gap_width, 2),
##                })

##        # --- 2️⃣ ADD RED DOWNTIME ---
##        duration = log.duration_minutes or 0
##        width_percent = (duration / total_shift_minutes) * 100

##        segments.append({
##            "type": "downtime",
##            "start": event_start,
##            "end": event_end,
##            "duration": duration,
##            "department": (
##                log.department_activity.department
##                if log.department_activity else "Unknown"
##            ),
##            "event": (
##                log.event.get_event_type_display()
##                if log.event else "Event"
##            ),
##            "width_percent": round(width_percent, 2),
##        })

##        # Move pointer
##        current_pointer = event_end


##    # --- 3️⃣ ADD FINAL GAP AFTER LAST EVENT ---
##    if current_pointer < shift_end:
##        gap_minutes = int(
##            (shift_end - current_pointer).total_seconds() / 60
##        )

##        if gap_minutes > 0:
##            gap_width = (gap_minutes / total_shift_minutes) * 100

##            segments.append({
##                "type": "gap",
##                "duration": gap_minutes,
##                "width_percent": round(gap_width, 2),
##            })

##    # ----- DEPARTMENT SUMMARY -----
##    dept_summary = (
##        plant_logs.values("department_activity__department")
##        .annotate(total=Sum("duration_minutes"))
##        .order_by("-total")
##    )

##    return {
##        "shift_start": shift_start,
##        "shift_end": shift_end,
##        "total_minutes": total_shift_minutes,
##        "downtime_minutes": total_downtime,
##        "availability_minutes": availability_minutes,
##        "availability_percent": availability_percent,
##        "segments": segments,
##        "department_summary": list(dept_summary),
##    }

