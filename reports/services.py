from django.db.models import Sum
from django.utils import timezone
from logstats.models import PlantLog


def apply_filters(qs, department=None, event=None, cause=None):
    if department:
        qs = qs.filter(department_activity_id=department)
    if event:
        qs = qs.filter(event_id=event)
    if cause:
        qs = qs.filter(cause_id=cause)
    return qs


def calculate_line_metrics(start, end, line, department=None, event=None, cause=None):

    qs = PlantLog.objects.filter(
        is_deleted=False,
        start_time__gte=start,
        start_time__lt=end,
        asset_line__in=[line, "BOTH"]
    )

    qs = apply_filters(qs, department, event, cause)

    total_minutes = int((end - start).total_seconds() / 60)

    downtime = qs.aggregate(total=Sum("duration_minutes"))["total"] or 0
    availability = total_minutes - downtime

    availability_percent = round((availability / total_minutes) * 100, 2) if total_minutes else 0
    downtime_percent = round((downtime / total_minutes) * 100, 2) if total_minutes else 0

    availability_percent = min(max(availability_percent, 0), 100)
    downtime_percent = min(max(downtime_percent, 0), 100)

    dept_data = (
        qs.values("department_activity__department")
        .annotate(total=Sum("duration_minutes"))
        .order_by("-total")
    )

    return {
        "downtime": downtime,
        "availability": availability,
        "availability_percent": availability_percent,
        "downtime_percent": downtime_percent, 
        "department_breakdown": list(dept_data),
    }
