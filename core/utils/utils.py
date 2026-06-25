# core/utils.py
from datetime import datetime, time, timedelta
from django.utils import timezone
try:
    from weasyprint import HTML
    _HAS_WEASY = True
except Exception:
    _HAS_WEASY = False
from io import BytesIO
from django.http import HttpResponse

SHIFT_WINDOWS = [
    ("6am-2pm", time(6, 0), time(14, 0)),
    ("2pm-10pm", time(14, 0), time(22, 0)),
    ("10pm-6am", time(22, 0), time(6, 0)),
]

def get_shift_for_dt(dt=None):
    dt = dt or timezone.now()
    d = dt
    for label, s, e in SHIFT_WINDOWS:
        if s < e:
            start = datetime.combine(d.date(), s)
            end = datetime.combine(d.date(), e)
        else:
            # overnight
            start = datetime.combine(d.date(), s)
            end = datetime.combine(d.date() + timedelta(days=1), e)
        # make aware if settings use timezone-aware datetimes
        if start <= dt.replace(tzinfo=None) <= end:
            return label, timezone.make_aware(start) if timezone.is_naive(start) else start, timezone.make_aware(end) if timezone.is_naive(end) else end
    # fallback
    label, s, e = SHIFT_WINDOWS[0]
    start = datetime.combine(d.date(), s)
    end = datetime.combine(d.date(), e)
    return label, timezone.make_aware(start), timezone.make_aware(end)

def get_last_n_shifts(n=3, now=None):
    now = now or timezone.now()
    out = []
    cur = now
    for i in range(n):
        label, s, e = get_shift_for_dt(cur)
        out.append((label, s, e))
        # step back 1 second before start to find previous shift
        cur = s - timedelta(seconds=1)
    return out

def logs_to_pdf_response(logs, title="Drive Logs"):
    """
    Convert list/queryset of LogSheet to PDF (WeasyPrint if available) else HTML as attachment.
    """
    rows = ""
    for L in logs:
        rows += f"<tr><td>{L.drive}</td><td>{L.start_time}</td><td>{L.end_time or ''}</td><td>{'auto' if L.auto_generated else 'manual'}</td><td>{L.reason or ''}</td></tr>"
    html = f"""
    <html><head><meta charset="utf-8"><title>{title}</title></head>
    <body><h1>{title}</h1>
    <table border='1' cellpadding='6' cellspacing='0'>
      <thead><tr><th>Drive</th><th>Start</th><th>End</th><th>Type</th><th>Reason</th></tr></thead>
      <tbody>{rows}</tbody>
    </table></body></html>
    """
    if _HAS_WEASY:
        pdf = HTML(string=html).write_pdf()
        resp = HttpResponse(pdf, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="drive_logs_{timezone.now().strftime("%Y%m%d%H%M%S")}.pdf"'
        return resp
    resp = HttpResponse(html, content_type="text/html")
    resp["Content-Disposition"] = f'attachment; filename="drive_logs_{timezone.now().strftime("%Y%m%d%H%M%S")}.html"'
    return resp

