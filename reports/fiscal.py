from datetime import datetime, timedelta
from django.utils import timezone
import calendar

SHIFT_CONFIG = {
    "A": (6, 14),
    "B": (14, 22),
    "C": (22, 6),
}

def get_current_shift():
    now = timezone.localtime()
    hour = now.hour

    for shift, (start, end) in SHIFT_CONFIG.items():
        if start < end:
            if start <= hour < end:
                return shift
        else:  # Overnight shift
            if hour >= start or hour < end:
                return shift
    return "A"


def get_last_completed_shift_range():
    now = timezone.localtime()
    shift = get_current_shift()
    start_hour, end_hour = SHIFT_CONFIG[shift]
    today = now.date()

    if start_hour < end_hour:
        shift_start = timezone.make_aware(datetime.combine(today, datetime.min.time()).replace(hour=start_hour))
    else:
        shift_start = timezone.make_aware(datetime.combine(today, datetime.min.time()).replace(hour=start_hour))

    return shift_start - timedelta(hours=8), shift_start


def get_last_day_range():
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    start = timezone.make_aware(datetime.combine(yesterday, datetime.min.time()))
    end = timezone.make_aware(datetime.combine(today, datetime.min.time()))
    return start, end


def get_last_n_days_range(n):
    now = timezone.localtime()
    start = now - timedelta(days=n)
    return start, now


def get_last_month_range():
    today = timezone.localdate()
    first = today.replace(day=1)
    last_month_end = first - timedelta(days=1)
    start = last_month_end.replace(day=1)
    end = last_month_end
    return (
        timezone.make_aware(datetime.combine(start, datetime.min.time())),
        timezone.make_aware(datetime.combine(end, datetime.max.time())),
    )


def get_last_quarter_range():
    today = timezone.localdate()

    fiscal_month = (today.month - 4) % 12 + 1
    fiscal_quarter = (fiscal_month - 1) // 3

    last_quarter = fiscal_quarter - 1
    if last_quarter < 0:
        last_quarter = 3
        year = today.year - 1
    else:
        year = today.year

    start_month = 4 + last_quarter * 3
    if start_month > 12:
        start_month -= 12
        year += 1

    start = datetime(year, start_month, 1)
    end_month = start_month + 2
    last_day = calendar.monthrange(year, end_month)[1]
    end = datetime(year, end_month, last_day, 23, 59, 59)

    return timezone.make_aware(start), timezone.make_aware(end)

