from datetime import datetime, time, timedelta
from django.utils import timezone

SHIFT_TIMES = {
    "A": (time(6, 0), time(14, 0)),
    "B": (time(14, 0), time(22, 0)),
    "C": (time(22, 0), time(6, 0)),  # next day
}

def get_shift_end_datetime(shift_date, shift_code):
    start, end = SHIFT_TIMES[shift_code]

    start_dt = datetime.combine(shift_date, start)
    end_dt = datetime.combine(shift_date, end)

    if shift_code == "C":
        end_dt += timedelta(days=1)

    return timezone.make_aware(end_dt)

