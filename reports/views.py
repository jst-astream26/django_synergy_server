from django.shortcuts import render
from .services import calculate_line_metrics
from .fiscal import (
    get_last_completed_shift_range,
    get_last_day_range,
    get_last_n_days_range,
    get_last_month_range,
    get_last_quarter_range,
)


def log_reports(request):

    department = request.GET.get("department")
    event = request.GET.get("event")
    cause = request.GET.get("cause")

    report_ranges = {
        "Last Shift": get_last_completed_shift_range(),
        "Last Day": get_last_day_range(),
        "Last 7 Days": get_last_n_days_range(7),
        "Last 30 Days": get_last_n_days_range(30),
        "Last Month": get_last_month_range(),
        "Last Quarter": get_last_quarter_range(),
    }

    reports = {}

    for label, (start, end) in report_ranges.items():
        reports[label] = {
            "A": calculate_line_metrics(start, end, "A", department, event, cause),
            "B": calculate_line_metrics(start, end, "B", department, event, cause),
        }

    context = {
        "reports": reports,
    }

    return render(request, "reports/log_reports.html", context)
