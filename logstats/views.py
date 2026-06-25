from django.shortcuts import render, get_object_or_404
from django.utils import timezone
from django.db.models import Sum
from django.http import HttpResponseForbidden
from datetime import datetime, time
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required

from .models import ShiftLog, PlantLog, CauseChoice, DepartmentActivity, Event
from core.models import DriveData, PlcDevice
from django.contrib.auth.models import User
from django.db.models import Q
from django.views.decorators.http import require_POST
from .forms import ShiftKPIForm, EventForm, ActivityForm, MiscPlantLogForm, ManualPlantLogForm
from .forms import PlantLogCoreForm, EventLiteForm, ActivityLiteForm, CauseLiteForm   ####, CommonDepartmentForm
from django.http import JsonResponse
from django.shortcuts import redirect

#from .utils import get_shift_time_range  # helper to get shift start/end datetime

# logstats/utils.py

from datetime import datetime, time, timedelta, date
from django.utils import timezone

from .models import get_shift_from_time, get_shift_and_date  # your shift calculation function

from django.db.models import Sum, F
from django.db import transaction

# views.py
from django.http import HttpResponse

from django.contrib import messages
from django.http import HttpResponse
from django.db import transaction

from django.utils.timezone import now

from django.http import JsonResponse
from datetime import timedelta

from logstats.utils import get_shift_gantt_data, get_shift_gantt_data_for_line

from django.db.models import Sum
from django.http import HttpResponse
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib import pagesizes
from reportlab.lib.units import inch
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import Image
from reportlab.platypus import HRFlowable

@login_required
def plantlog_edit_partial(request, pk):
    print("inside plantlog_edit_partial with pk")
    print(pk)
    log = get_object_or_404(PlantLog, pk=pk)
    
    if log.shift_log.is_locked:
        return HttpResponse(
            "<div class='alert alert-warning'>"
            "This log is locked and cannot be edited."
            "</div>",
            status=403,
        )

    event_val = EventLiteForm(instance=log.event)
    activity_val = ActivityLiteForm(instance=log.department_activity)
    cause_val = CauseLiteForm(instance=log.cause if hasattr(log, "cause") else None)
    log_val = PlantLogCoreForm(instance=log)

    #print("Form values for editing are:")
    #print(event_val)
    #print(activity_val)
    #print(cause_val)
    #print(log_val)
    #print("Log values")
    #print(log)

    print(log.event)
    print(log.department_activity)
    print(log.cause)
    print(log.start_time)
    print(log.end_time)
    print(log.remarks)

    return render(
        request,
        "logstats/forms/plantlog_form.html",
        {
            "event_form": EventLiteForm(instance=log.event),
            "activity_form": ActivityLiteForm(
                instance=log.department_activity
            ),
            "cause_form": CauseLiteForm(
                instance=log.cause if hasattr(log, "cause") else None
            ),
            "log_form": PlantLogCoreForm(instance=log),
            "is_edit": True,
            "plantlog": log,
        },
    )


def plantlog_list_current_shift_partial(request, shift_id=None):

    print("inside plantlog_list_current_shift_partial with shift_id", shift_id)
    #shift = ShiftLog.get_current_shift()
    now = timezone.localtime()

    if shift_id:
        shift = get_object_or_404(ShiftLog, id=shift_id)
    else:
        # Always use single source of truth
        shift = ShiftLog.get_current_shift(
            plant="MAIN_PLANT",
            section="SectionA",
            sub_section="Line1",
            now=now
        )

    logs = (
        PlantLog.objects
        .filter(shift_log=shift)
        .order_by("-start_time")
    )

    return render(
        request,
        "logstats/partials/log_list.html",
        {
            "logs": logs,
            "shift": shift,  # optional but useful in template
        }
    )

def plantlog_list_partial(request):
    print("inside plantlog_list_partial")
    logs = PlantLog.objects.order_by("-start_time")[:20]
    return render(request, "logstats/partials/log_list.html", {"logs": logs})

@login_required
@transaction.atomic
def composite_plantlog(request):

    print("request values from post in composite_plantlog")
    print(dict(request.POST))

    plantlog_id = request.POST.get("plantlog_id")

    if plantlog_id:
        log = get_object_or_404(PlantLog, id=plantlog_id)
        is_edit = True
    else:
        log = PlantLog(
            shift_log=current_shift,
            start_time=timezone.now(),
            operator=request.user,
        )
        is_edit = False
    
    event_form = EventLiteForm(request.POST)
    activity_form = ActivityLiteForm(request.POST)
    cause_form = CauseLiteForm(request.POST)
    log_form = PlantLogCoreForm(request.POST, instance=log)

    if not all([
        event_form.is_valid(),
        activity_form.is_valid(),
        cause_form.is_valid(),
        log_form.is_valid(),
    ]):
        return HttpResponse(
            '<div class="alert alert-danger">Invalid input</div>'
        )

    start = log_form.cleaned_data["start_time"]
    end = log_form.cleaned_data.get("end_time")

    auto_close_previous_log(start)

    #log.event = get_or_create_event(event_form.cleaned_data)

    if is_edit and log.event:
        event = log.event
        for field, value in event_form.cleaned_data.items():
            setattr(event, field, value)
        event.save()
    else:
        event = get_or_create_event(event_form.cleaned_data)

    log.event = event


    #log.department_activity = get_or_create_activity(
    #    activity_form.cleaned_data, start, end
    #)
    if is_edit and log.department_activity:
        activity = log.department_activity
        activity.department = activity_form.cleaned_data["department"]
        activity.activity_type = activity_form.cleaned_data["activity_type"]
        activity.start_time = start
        activity.end_time = end
        activity.logged_by = request.user
        activity.save()
    else:
        activity = DepartmentActivity.objects.create(
            department=activity_form.cleaned_data["department"],
            activity_type=activity_form.cleaned_data["activity_type"],
            start_time=start,
            end_time=end,
            logged_by=request.user,
        )
        #activity = get_or_create_activity(
        #    activity_form.cleaned_data, start, end
        #)

    log.department_activity = activity


    #if any(cause_form.cleaned_data.values()):
    #    log.cause = get_or_create_cause(cause_form.cleaned_data)
    #else:
    #    log.cause = None
    if any(cause_form.cleaned_data.values()):
        if is_edit and log.cause:
            cause = log.cause
            for field, value in cause_form.cleaned_data.items():
                setattr(cause, field, value)
            cause.save()
        else:
            cause = get_or_create_cause(cause_form.cleaned_data)
        log.cause = cause
    else:
        log.cause = None


    log.start_time = start
    log.end_time = end
    log.remarks = log_form.cleaned_data.get("remarks", "")
    log.save()

    return HttpResponse(
        '<div class="alert alert-success">Log updated successfully</div>'
        if is_edit else
        '<div class="alert alert-success">Log created successfully</div>'
    )





#@transaction.atomic
#def composite_plantlog(request):

#    plantlog_id = request.POST.get("plantlog_id")

#    if plantlog_id:
#        log = get_object_or_404(PlantLog, id=plantlog_id)
#        is_edit = True
#    else:
#        log = PlantLog.objects.create(
#            shift_log=current_shift,
#            start_time=timezone.now(),
#        )
#        is_edit = False

#    event_form = EventLiteForm(request.POST)
#    activity_form = ActivityLiteForm(request.POST)
#    cause_form = CauseLiteForm(request.POST)
#    log_form = PlantLogCoreForm(request.POST)

#    if not all([
#        event_form.is_valid(),
#        activity_form.is_valid(),
#        cause_form.is_valid(),
#        log_form.is_valid(),
#    ]):
#        return HttpResponse(
#            '<div class="alert alert-danger">Invalid input</div>'
#        )

#    start = log_form.cleaned_data["start_time"]
#    end = log_form.cleaned_data.get("end_time")

#    auto_close_previous_log(start)

#    event = get_or_create_event(event_form.cleaned_data)
#    activity = get_or_create_activity(
#        activity_form.cleaned_data, start, end
#    )

#    cause = CauseChoice.objects.create(
#        **cause_form.cleaned_data
#    ) if any(cause_form.cleaned_data.values()) else None

#    PlantLog.objects.create(
#        event=event,
#        department_activity=activity,
#        cause=cause,
#        start_time=start,
#        end_time=end,
#        remarks=log_form.cleaned_data.get("remarks", ""),
#        operator=request.user
#    )

#    return HttpResponse(
#        '<div class="alert alert-success">Log saved successfully</div>'
#    )


def auto_close_previous_log(start_time):
    open_log = PlantLog.objects.filter(
        end_time__isnull=True
    ).order_by("-start_time").first()

    if open_log and open_log.start_time < start_time:
        open_log.end_time = start_time
        open_log.duration_minutes = int(
            (start_time - open_log.start_time).total_seconds() / 60
        )
        open_log.save()

def get_or_create_event(data):
    if not any(data.values()):
        return None

    return Event.objects.filter(
        event_type=data["event_type"],
        drive=data["drive"],
        plc=data["plc"]
    ).first() or Event.objects.create(**data)


def get_or_create_activity(data, start, end):
    if not any(data.values()):
        return None

    return DepartmentActivity.objects.filter(
        department=data["department"],
        activity_type__iexact=data["activity_type"],
        start_time=start,
    ).first() or DepartmentActivity.objects.create(
        **data,
        start_time=start,
        end_time=end
    )


def check_activity_duplicate(request):
    dept = request.GET.get("department")
    act = request.GET.get("activity_type")

    exists = DepartmentActivity.objects.filter(
        department=dept,
        activity_type__iexact=act
    ).exists()

    if exists:
        return HttpResponse(
            '<div class="text-danger small">Activity already exists</div>'
        )
    return HttpResponse("")


@transaction.atomic
def create_composite_plantlog(
    *,
    event_data=None,
    activity_data=None,
    cause_data=None,
    log_data,
    user,
    shift
):
    event = None
    activity = None
    cause = None

    if event_data and any(event_data.values()):
        event = Event.objects.create(**event_data)

    if activity_data and any(activity_data.values()):
        activity = DepartmentActivity.objects.create(
            **activity_data,
            start_time=log_data["start_time"],
            end_time=log_data.get("end_time"),
        )

    if cause_data and any(cause_data.values()):
        cause = CauseChoice.objects.create(**cause_data)

    plantlog = PlantLog.objects.create(
        event=event,
        department_activity=activity,
        cause=cause,
        start_time=log_data["start_time"],
        end_time=log_data.get("end_time"),
        remarks=log_data.get("remarks", ""),
        operator=user,
        supervisor=user if user.is_staff else None,
        shift_log=shift,
    )

    return plantlog

from django.core.exceptions import PermissionDenied

@transaction.atomic
def create_or_update_composite_plantlog(
    *,
    event_data=None,
    activity_data=None,
    cause_data=None,
    log_data,
    user,
    shift,
    plantlog: PlantLog | None = None,
):
    """
    Create or update a composite plant log.
    """

    print("create_or_update_composite_plantlog is called")
    print("activity data to update", activity_data)

    if shift.is_locked:
        raise PermissionDenied("Shift is locked and cannot be modified.")

    # 🔒 Lock enforcement
    if plantlog and plantlog.shift_log.is_locked:
        raise PermissionDenied("This log is locked and cannot be modified.")

    # ---------- EVENT ----------
    event = plantlog.event if plantlog else None
    if event_data and any(event_data.values()):
        #if event:
        #    for k, v in event_data.items():
        #        setattr(event, k, v)
        #    event.save()
        if event:
            event.event_type = event_data["event_type"]
            event.drive = event_data.get("drive")
            event.plc = event_data.get("plc")
            event.save()
        else:
            event = Event.objects.create(**event_data)

    # ---------- ACTIVITY ----------
    activity = plantlog.department_activity if plantlog else None
    if activity_data and any(activity_data.values()):
        #if activity:
        #    for k, v in activity_data.items():
        #        setattr(activity, k, v)
        #    activity.start_time = log_data["start_time"]
        #    activity.end_time = log_data.get("end_time")
        #    activity.save()
        if activity:
            activity.department = activity_data["department"]
            activity.activity_type = activity_data["activity_type"]
            activity.start_time = log_data["start_time"]
            activity.end_time = log_data.get("end_time")
            activity.logged_by = user
            activity.save()
        else:
            activity = DepartmentActivity.objects.create(
                **activity_data,
                start_time=log_data["start_time"],
                end_time=log_data.get("end_time"),
            )

    # ---------- CAUSE ----------
    cause = plantlog.cause if plantlog else None
    if cause_data and any(cause_data.values()):
        if cause:
            for k, v in cause_data.items():
                setattr(cause, k, v)
            cause.save()
        else:
            cause = CauseChoice.objects.create(**cause_data)

    # ---------- PLANT LOG ----------
    if plantlog:
        plantlog.event = event
        plantlog.department_activity = activity
        plantlog.cause = cause
        plantlog.asset_line = log_data["asset_line"]
        plantlog.start_time = log_data["start_time"]
        plantlog.end_time = log_data.get("end_time")
        plantlog.remarks = log_data.get("remarks", "")
        plantlog.save()
    else:
        plantlog = PlantLog.objects.create(
            event=event,
            department_activity=activity,
            cause=cause,
            asset_line = log_data["asset_line"],
            start_time=log_data["start_time"],
            end_time=log_data.get("end_time"),
            remarks=log_data.get("remarks", ""),
            operator=user,
            supervisor=user if user.is_staff else None,
            shift_log=shift,
        )
    
    # ✅ Now update KPIs (only after successful save)
    shift.calculate_kpis_from_logs()
    shift.save()

    return plantlog

@login_required
@csrf_exempt
def composite_plantlog_view(request, pk=None, shift_id=None):
    now = timezone.localtime()

    # -------------------------------
    # Resolve Shift
    # -------------------------------
    if shift_id:
        shift = get_object_or_404(ShiftLog, id=shift_id)
    else:
        shift = ShiftLog.get_current_shift(
            plant="MAIN_PLANT",
            section="SectionA",
            sub_section="Line1",
            now=timezone.localtime()
        )

    instance = PlantLog.objects.filter(pk=pk).first()

    # 🚫 Block POST if shift is locked
    if request.method == "POST" and shift.is_locked:
        return HttpResponse(
            "<div class='alert alert-warning'>Shift is closed. Editing is disabled.</div>",
            status=403,
        )

    # ===============================
    # POST
    # ===============================
    if request.method == "POST":
        plantlog = None
        plantlog_id = request.POST.get("plantlog_id")

        if plantlog_id:
            plantlog = get_object_or_404(PlantLog, pk=plantlog_id)


        #common_department_form = CommonDepartmentForm(request.POST or None)

        event_form = EventLiteForm(request.POST)
        activity_form = ActivityLiteForm(request.POST)
        cause_form = CauseLiteForm(request.POST)
        #activity_form = ActivityLiteForm(
        #    request.POST,
        #    instance=plantlog.department_activity if plantlog else None,
        #    prefix="activity"
        #)
        #cause_form = CauseLiteForm(
        #    request.POST,
        #    instance=plantlog.cause if plantlog else None,
        #    prefix="cause"
        #)
        log_form = PlantLogCoreForm(request.POST)

        if not all([
            #common_department_form.is_valid(),
            event_form.is_valid(),
            activity_form.is_valid(),
            cause_form.is_valid(),
            log_form.is_valid(),
        ]):

            #department = common_department_form.cleaned_data["department"]

            activity = activity_form.save(commit=False)
            #activity.department = department
            activity.save()

            cause = cause_form.save(commit=False)
            #cause.department = department
            cause.save()

            return render(
                request,
                "logstats/forms/plantlog_form.html",
                {
                    "event_form": event_form,
                    "activity_form": activity_form,
                    "cause_form": cause_form,
                    "log_form": log_form,
                    "shift": shift,
                    "is_edit": bool(plantlog),
                    "is_shift_closed": shift.is_locked,
                },
                status=400,
            )

        try:
            create_or_update_composite_plantlog(
                event_data=event_form.cleaned_data,
                activity_data=activity_form.cleaned_data,
                cause_data=cause_form.cleaned_data,
                log_data=log_form.cleaned_data,
                user=request.user,
                shift=shift,
                plantlog=plantlog,
            )
        except PermissionDenied as e:
            return HttpResponse(
                f"<div class='alert alert-danger'>{e}</div>",
                status=403,
            )

        # Reset after success
        return render(
            request,
            "logstats/forms/plantlog_form.html",
            {
                "event_form": EventLiteForm(),
                "activity_form": ActivityLiteForm(),
                "cause_form": CauseLiteForm(),
                "log_form": PlantLogCoreForm(),
                "message": "Plant log saved successfully",
                "shift": shift,
                "is_edit": False,
                "is_shift_closed": shift.is_locked,
            },
        )

    # ===============================
    # GET
    # ===============================
    return render(
        request,
        "logstats/composite_log.html",
        {
            "event_form": EventLiteForm(instance=instance.event if instance else None),
            "activity_form": ActivityLiteForm(
                instance=instance.department_activity if instance else None
            ),
            "cause_form": CauseLiteForm(
                instance=instance.cause if instance else None
            ),
            "log_form": PlantLogCoreForm(instance=instance),
            "shift": shift,
            "is_edit": bool(instance),
            "is_shift_closed": shift.is_locked,
            "today": date.today(),
        },
    )


##@login_required
##@csrf_exempt
##def composite_plantlog_view(request, pk=None, shift_id=None):
##    now = timezone.localtime()

##    # -------------------------------
##    # Resolve Shift
##    # -------------------------------
##    if shift_id:
##        shift = get_object_or_404(ShiftLog, id=shift_id)
##    else:
##        shift_code, shift_date = get_shift_and_date(now)
##        shift, _ = ShiftLog.objects.get_or_create(
##            date=shift_date,
##            shift=shift_code,
##            defaults={"plant": "MAIN_PLANT"},
##        )

##    # -------------------------------
##    # Resolve existing PlantLog (edit)
##    # -------------------------------
##    instance = PlantLog.objects.filter(pk=pk).first()

##    # -------------------------------
##    # 🚫 Block POST if shift is closed
##    # -------------------------------
##    if request.method == "POST" and shift.is_locked:
##        return HttpResponse(
##            "<div class='alert alert-warning'>Shift is closed. Editing is disabled.</div>",
##            status=403,
##        )

##    # ===============================
##    # POST → Create / Update
##    # ===============================
##    if request.method == "POST":
##        plantlog = None
##        plantlog_id = request.POST.get("plantlog_id")

##        if plantlog_id:
##            plantlog = get_object_or_404(PlantLog, pk=plantlog_id)

##        event_form = EventLiteForm(request.POST)
##        #activity_form = ActivityLiteForm(request.POST)
##        #cause_form = CauseLiteForm(request.POST)
##        #activity_form = ActivityLiteForm(request.POST, prefix="activity")
##        #cause_form = CauseLiteForm(request.POST, prefix="cause")
##        activity_form = ActivityLiteForm(
##            instance=instance.department_activity if instance else None,
##            prefix="activity"
##        )

##        cause_form = CauseLiteForm(
##            instance=instance.cause if instance else None,
##            prefix="cause"
##        )
##        log_form = PlantLogCoreForm(request.POST)

##        if not all([
##            event_form.is_valid(),
##            activity_form.is_valid(),
##            cause_form.is_valid(),
##            log_form.is_valid(),
##        ]):
##            return render(
##                request,
##                "logstats/forms/plantlog_form.html",
##                {
##                    "event_form": event_form,
##                    "activity_form": activity_form,
##                    "cause_form": cause_form,
##                    "log_form": log_form,
##                    "shift": shift,
##                    "is_edit": bool(plantlog),
##                    "is_shift_closed": shift.is_locked, #shift.is_closed,
##                },
##                status=400,
##            )

##        print("request data received")
##        print(dict(request.POST))

##        try:
##            create_or_update_composite_plantlog(
##                event_data=event_form.cleaned_data,
##                activity_data=activity_form.cleaned_data,
##                cause_data=cause_form.cleaned_data,
##                log_data=log_form.cleaned_data,
##                user=request.user,
##                shift=shift,
##                plantlog=plantlog,
##            )
##        except PermissionDenied as e:
##            return HttpResponse(
##                f"<div class='alert alert-danger'>{e}</div>",
##                status=403,
##            )

##        # 🔥 Reset forms after success
##        return render(
##            request,
##            "logstats/forms/plantlog_form.html",
##            {
##                "event_form": EventLiteForm(),
##                "activity_form": ActivityLiteForm(),
##                "cause_form": CauseLiteForm(),
##                "log_form": PlantLogCoreForm(),
##                "message": "Plant log saved successfully",
##                "shift": shift,
##                "is_edit": False,
##                "is_shift_closed": shift.is_locked, #shift.is_closed,
##            },
##        )

##    # ===============================
##    # GET → Load form
##    # ===============================
##    event_form = EventLiteForm(instance=instance.event if instance else None)
##    #activity_form = ActivityLiteForm(
##    #    instance=instance.department_activity if instance else None
##    #)
##    #cause_form = CauseLiteForm(instance=instance.cause if instance else None)

##    activity_form = ActivityLiteForm(
##        instance=instance.department_activity if instance else None,
##        prefix="activity"
##    )

##    cause_form = CauseLiteForm(
##        instance=instance.cause if instance else None,
##        prefix="cause"
##    )
##    log_form = PlantLogCoreForm(instance=instance)

##    return render(
##        request,
##        "logstats/composite_log.html",
##        {
##            "event_form": event_form,
##            "activity_form": activity_form,
##            "cause_form": cause_form,
##            "log_form": log_form,
##            "shift": shift,
##            "is_edit": bool(instance),
##            "is_shift_closed": shift.is_locked,
##        },
##    )



#@login_required
#@csrf_exempt
#def composite_plantlog_view(request, pk=None, shift_id=None):
#    instance = PlantLog.objects.filter(pk=pk).first()

#    now = timezone.localtime()

#    if shift_id:
#        shift = get_object_or_404(ShiftLog, id=shift_id)
#    else:
#        shift_code, shift_date = get_shift_and_date(now)
#        shift, _ = ShiftLog.objects.get_or_create(
#            date=shift_date,
#            shift=shift_code,
#            defaults={"plant": "MAIN_PLANT"}
#        )
#    #print("Shift id")
#    #print(shift.id)

#    if request.method == "POST":
#        event_form = EventLiteForm(request.POST)
#        activity_form = ActivityLiteForm(request.POST)
#        cause_form = CauseLiteForm(request.POST)
#        log_form = PlantLogCoreForm(request.POST)

#        if all([
#            event_form.is_valid(),
#            activity_form.is_valid(),
#            cause_form.is_valid(),
#            log_form.is_valid(),
#        ]):
#            create_composite_plantlog(
#                event_data=event_form.cleaned_data,
#                activity_data=activity_form.cleaned_data,
#                cause_data=cause_form.cleaned_data,
#                log_data=log_form.cleaned_data,
#                user=request.user,
#                shift=shift,
#            )

#            # 🔥 RESET FORMS AFTER SUCCESS
#            return render(
#                request,
#                "logstats/forms/plantlog_form.html",
#                {
#                    "event_form": EventLiteForm(),
#                    "activity_form": ActivityLiteForm(),
#                    "cause_form": CauseLiteForm(),
#                    "log_form": PlantLogCoreForm(),
#                    "message": "Plant log saved successfully",
#                    "shift": shift,
#                    "is_edit": False,
#                },
#            )

#        # ❌ Validation failed → return forms WITH errors
#        return render(
#            request,
#            "logstats/forms/plantlog_form.html",
#            {
#                "event_form": event_form,
#                "activity_form": activity_form,
#                "cause_form": cause_form,
#                "log_form": log_form,
#            },
#            status=400
#        )

#    # 🔹 GET request
#    event_form = EventLiteForm(instance=instance.event if instance else None)
#    activity_form = ActivityLiteForm(instance=instance.department_activity if instance else None)
#    cause_form = CauseLiteForm(instance=instance.cause if instance else None)
#    log_form = PlantLogCoreForm(instance=instance)

#    return render(
#        request,
#        "logstats/composite_log.html",
#        {
#            "event_form": event_form,
#            "activity_form": activity_form,
#            "cause_form": cause_form,
#            "log_form": log_form,
#            "shift": shift,
#            "is_edit": False,
#        },
#    )


#def custom_log_analysis(request):
#    logs = []
#    charts = {}
#    total_downtime = 0
#    selected_shift = None

#    # ---- default: last 10 shifts ----
#    recent_shifts = ShiftLog.objects.order_by("-date", "-shift")[:10]

#    if request.method == "POST":
#        mode = request.POST.get("mode")

#        # ==============================
#        # TIME RANGE MODE (existing)
#        # ==============================
#        if mode == "time":
#            start = datetime.fromisoformat(request.POST["start_time"])
#            end = datetime.fromisoformat(request.POST["end_time"])

#            logs = PlantLog.objects.filter(
#                start_time__gte=start,
#                start_time__lte=end
#            ).select_related("department_activity", "drive")

#        # ==============================
#        # SHIFT MODE (new)
#        # ==============================
#        elif mode == "shift":
#            shift_date = request.POST.get("shift_date")
#            shift_code = request.POST.get("shift_code")

#            selected_shift = ShiftLog.objects.filter(
#                date=shift_date,
#                shift=shift_code
#            ).first()

#            if selected_shift:
#                logs = PlantLog.objects.filter(
#                    shift_log=selected_shift
#                ).select_related("department_activity", "drive")

#        # ---- common KPI calculation ----
#        total_downtime = logs.aggregate(
#            total=Sum("duration_minutes")
#        )["total"] or 0

#        charts = (
#            logs.values(dept=F("department_activity__name"))
#            .annotate(minutes=Sum("duration_minutes"))
#            .order_by("-minutes")
#        )

#    return render(request, "logstats/custom_logs_ai.html", {
#        "logs": logs,
#        "charts": charts,
#        "total_downtime": total_downtime,
#        "recent_shifts": recent_shifts,
#        "selected_shift": selected_shift,
#    })

from django.db.models import Sum
from datetime import datetime

##def custom_log_analysis(request):
##    logs = []
##    charts = []
##    total_downtime = 0

##    if request.method == "POST":
##        start = datetime.fromisoformat(request.POST["start_time"])
##        end = datetime.fromisoformat(request.POST["end_time"])

##        logs_qs = PlantLog.objects.filter(
##            start_time__gte=start,
##            start_time__lte=end
##        )

##        total_downtime = (
##            logs_qs.aggregate(total=Sum("duration_minutes"))["total"] or 0
##        )

##        charts = (
##            logs_qs
##            .values("activity_type")
##            .annotate(minutes=Sum("duration_minutes"))
##            .order_by("-minutes")
##        )

##        logs = logs_qs.select_related(
##            "asset_state",
##            "logged_by"
##        )

##    return render(request, "logstats/custom_logs_ai.html", {
##        "logs": logs,
##        "charts": charts,
##        "total_downtime": total_downtime
##    })

from datetime import datetime, time, timedelta
from django.utils import timezone
from django.db.models import Sum
from django.shortcuts import render
from django.http import HttpResponse
import logging

logger = logging.getLogger(__name__)

def custom_log_analysis(request):

    logs = []
    shift_log = None
    from_dt = None
    to_dt = None
    shift_code = None
    shift_date = None
   
    pie_data = {"labels": [], "values": []}

    if request.method == "POST":

        for key, value in request.POST.items():
            print(f"{key} = {value}")

        mode = request.POST.get("mode")
        logger.info(f"MODE: {mode}")

        # =====================================================
        # SHIFT MODE (Fetch via FK — NOT time filter)
        # =====================================================
        if mode == "shift":

            shift_date = request.POST.get("date")
            shift_code = request.POST.get("shift")

            logger.info(f"Shift Date: {shift_date}")
            logger.info(f"Shift Code: {shift_code}")

            if shift_date and shift_code:

                shift_log = ShiftLog.objects.filter(
                    date=shift_date,
                    shift=shift_code
                ).select_related(
                    "operator_1",
                    "operator_2",
                    "supervisor"
                ).prefetch_related(
                    "plant_logs"
                ).first()

                if shift_log:
                    logger.info("ShiftLog found.")

                    # ✅ Fetch logs via relationship
                    logs_qs = shift_log.plant_logs.select_related(
                            #"drive",
                            "event"
                        ).order_by("start_time")

                    logs = logs_qs

                    logger.info(f"Logs found via FK: {logs_qs.count()}")

                    # Group by event_type instead of department_activity
                    summary = (
                        logs_qs
                        .values("event__event_type")
                        .annotate(total=Sum("duration_minutes"))
                        .order_by("-total")
                    )

                    pie_data["labels"] = [s["event__event_type"] for s in summary]
                    pie_data["values"] = [s["total"] for s in summary]

                else:
                    logger.warning("ShiftLog NOT found.")

        # =====================================================
        # CUSTOM TIME MODE (Still uses datetime filter)
        # =====================================================
        elif mode == "time":

            start_raw = request.POST.get("start_time")
            end_raw = request.POST.get("end_time")

            logger.info(f"Custom Time Range: {start_raw} -> {end_raw}")

            if start_raw and end_raw:

                from_dt = timezone.make_aware(datetime.fromisoformat(start_raw))
                to_dt = timezone.make_aware(datetime.fromisoformat(end_raw))

                logs_qs = PlantLog.objects.filter(
                    start_time__gte=from_dt,
                    start_time__lt=to_dt
                ).select_related(
                    "event",
                    "asset_state",
                    "operator",
                    "supervisor"
                ).order_by("start_time")

                logs = logs_qs

                print("Plantlogs found for query:", logs)

                summary = (
                    logs_qs
                    .values("event__event_type")   # if grouping by event
                    .annotate(total=Sum("duration_minutes"))
                    .order_by("-total")
                )

                pie_data["labels"] = [s["event__event_type"] for s in summary]
                pie_data["values"] = [s["total"] for s in summary]

            else:
                logger.warning("PlantLog NOT found.")

        # =====================================================
        # PDF EXPORT (SHIFT ONLY)
        # =====================================================
        if "export_pdf" in request.POST and mode == "shift" and shift_log:

            response = HttpResponse(content_type="application/pdf")
            response["Content-Disposition"] = "attachment; filename=shift_report.pdf"

            doc = SimpleDocTemplate(response, pagesize=pagesizes.A4)
            elements = []
            styles = getSampleStyleSheet()

            elements.append(Paragraph(
                f"{shift_log.plant} - Shift {shift_code} Report",
                styles["Heading1"]
            ))
            elements.append(Spacer(1, 0.3 * inch))

            elements.append(Paragraph(
                f"Date: {shift_date}",
                styles["Normal"]
            ))
            elements.append(Spacer(1, 0.2 * inch))

            kpi_data = [
                ["Total Trips", "Manual Stops", "Auto Stops"],
                [
                    shift_log.total_trips,
                    shift_log.manual_stops,
                    shift_log.auto_stops
                ]
            ]

            kpi_table = Table(kpi_data)
            kpi_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black)
            ]))

            elements.append(kpi_table)
            elements.append(Spacer(1, 0.3 * inch))

            log_data = [["Time", "Event", "Activity", "Duration"]]

            for log in logs:
                log_data.append([
                    log.start_time.strftime("%H:%M"),
                    #log.drive.drive_name if log.drive else "Misc",
                    log.event,
                    log.department_activity,
                    str(log.duration_minutes)
                ])

            log_table = Table(log_data, repeatRows=1)
            log_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black)
            ]))

            elements.append(log_table)

            doc.build(elements)
            return response

    return render(request, "logstats/custom_logs_ai.html", {
        "plant": shift_log.plant if shift_log else "MY___KI",
        "logs": logs,
        "shift_log": shift_log,
        "from_dt": from_dt,
        "to_dt": to_dt,
        "pie_data_json": pie_data,
        "shift_code": shift_code,
        "shift_date": shift_date,
    })


# logstats/views.py
@login_required
def plantlog_manual_entry(request, shift_id):
    shift = get_object_or_404(ShiftLog, id=shift_id)

    if shift.is_locked:
        return HttpResponseForbidden("Shift is locked")

    if request.method == "POST":
        form = ManualPlantLogForm(request.POST)
        if form.is_valid():
            plantlog = form.save(commit=False)
            plantlog.shift_log = shift
            plantlog.operator = request.user
            plantlog.save()

            #return redirect("logstats:operator_shift")
            return JsonResponse({"success": True})

        return JsonResponse({
            "success": False,
            "errors": form.errors
        })

    else:
        form = ManualPlantLogForm()

    return render(
        request,
        "logstats/forms/plantlog_form.html",
        {
            "form": form,
            "shift": shift
        }
    )

#@login_required
#@require_POST
#def plantlog_manual(request, shift_id):
#    shift = get_object_or_404(ShiftLog, id=shift_id, is_locked=False)

#    form = PlantLogForm(request.POST)

#    if form.is_valid():
#        obj = form.save(commit=False)
#        obj.shift_log = shift
#        obj.operator = request.user
#        obj.save()
#        return JsonResponse({"success": True})

#    return JsonResponse({"errors": form.errors}, status=400)


@login_required
def plantlog_edit(request, log_id):
    print("editing plantlog with log_id")
    print(log_id)
    plantlog = get_object_or_404(PlantLog, id=log_id)

    if plantlog.shift_log.is_locked:
        return HttpResponseForbidden("Shift is locked")

    if request.method == "POST":
        form = ManualPlantLogForm(request.POST, instance=plantlog)
        if form.is_valid():
            form.save()
            return redirect("logstats:operator_shift")
    else:
        form = ManualPlantLogForm(instance=plantlog)

    return render(
        request,
        "logstats/forms/plantlog_form.html",
        {
            "form": form,
            "is_edit": True,
            "plantlog": plantlog,
            "shift": plantlog.shift_log,
            "now": now()
        },
    )

@login_required
@require_POST
def plantlog_update(request, log_id):
    plantlog = get_object_or_404(PlantLog, id=log_id)

    if plantlog.shift_log.is_locked:
        return JsonResponse({"error": "Shift locked"}, status=403)

    form = ManualPlantLogForm(request.POST, instance=plantlog)

    if form.is_valid():
        form.save()
        return JsonResponse({"success": True})

    return JsonResponse({"success": False, "errors": form.errors}, status=400)


# logstats/views.py
@login_required
def event_form_view(request, shift_id):

    print("inside event_form_view")
    print("shift_id is")
    print(shift_id)

    shift = get_object_or_404(ShiftLog, id=shift_id)

    if request.method == "POST":
        form = EventForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.shift_log = shift
            obj.operator = request.user
            obj.save()
            return JsonResponse({"success": True})
    else:
        form = EventForm()

    return render(
        request,
        "logstats/forms/event_form.html",
        {
            "form": form,
            "shift": shift,   # ✅ THIS WAS MISSING
        },
    )


@login_required
def activity_form_view(request, shift_id):
    shift = get_object_or_404(ShiftLog, id=shift_id)

    form = ActivityForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.shift_log = shift
        obj.operator = request.user
        obj.save()
        return JsonResponse({"success": True})

    return render(
        request,
        "logstats/forms/activity_form.html",
        {
            "form": form,
            "shift": shift,   # ✅ THIS WAS MISSING
        },
    )


@login_required
def misc_form_view(request, shift_id):
    shift = get_object_or_404(ShiftLog, id=shift_id)

    form = MiscPlantLogForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.shift_log = shift
        obj.operator = request.user
        obj.save()
        return JsonResponse({"success": True})

        return render(
            request,
            "logstats/forms/misc_form.html",
            {
                "form": form,
                "shift": shift,   # ✅ THIS WAS MISSING
            },
        )


def can_log(user, department=None):
    return user.is_superuser or user.groups.filter(name__icontains="operator").exists()

@login_required
@require_POST
def submit_event(request, shift_id):
    print("inside submit_event_form")
    shift = get_object_or_404(ShiftLog, id=shift_id)
    now = timezone.localtime()

    event = Event.objects.create(
        event_type=request.POST["event_type"],
        drive_id=request.POST.get("drive") or None,
        plc_id=request.POST.get("plc") or None,
        timestamp=now,
        shift=shift.shift,
        shift_date=shift.date,
    )

    PlantLog.objects.create(
        shift_log=shift,
        event=event,
        start_time=now,
        operator=request.user,
        remarks="Manual event entry",
    )

    return JsonResponse({"status": "success"})


@login_required
@require_POST
def submit_activity(request, shift_id):
    now = timezone.localtime()
    shift = get_object_or_404(ShiftLog, id=shift_id)

    DepartmentActivity.objects.create(
        department=request.POST["department"],
        activity_type=request.POST["activity_type"],
        remarks=request.POST.get("remarks", ""),
        start_time=now,
        logged_by=request.user,
        shift=shift.shift,
        shift_date=shift.date,
    )

    return JsonResponse({"status": "success"})


@login_required
@require_POST
def submit_misc_log(request, shift_id):
    shift = get_object_or_404(ShiftLog, id=shift_id)
    now = timezone.localtime()

    PlantLog.objects.create(
        shift_log=shift,
        start_time=now,
        end_time=now,
        duration_minutes=0,
        remarks=request.POST["remarks"],
        operator=request.user,
    )

    return JsonResponse({"status": "success"})

##@login_required
##def operator_shift_view(request, shift_id=None):
##    now = timezone.localtime()
  
##    ##profile = request.user.profile

##    ##shift = ShiftLog.get_current_shift(
##    ##    plant=profile.plant,
##    ##    section=profile.section,
##    ##    sub_section=profile.sub_section,
##    ##    now=now
##    ##)

##    if shift_id:
##        shift = get_object_or_404(ShiftLog, id=shift_id)
##    else:
##        # Always use single source of truth
##        shift = ShiftLog.get_current_shift(
##            plant="MAIN_PLANT",
##            section="SectionA",
##            sub_section="Line1",
##            now=now
##        )

##    plant_logs = (
##        PlantLog.objects
##        .filter(shift_log=shift)
##        .select_related(
##            "shift_log",
##            "asset_state",
##            "asset_state__drive",
##            "asset_state__plc",
##            "cause",
##            "operator",
##            "supervisor",
##        )
##        .order_by("start_time", "id")
##    )

##    shift_gantt_data = get_shift_gantt_data(shift, plant_logs)

##    context = {
##        "shift": shift,
##        "plant_logs": plant_logs,
##        "shift_gantt_data": shift_gantt_data,
##        "now": now,
##    }

##    return render(request, "logstats/operator_shift.html", context)

@login_required
def operator_shift_view(request, shift_id=None):
    now = timezone.localtime()

    if shift_id:
        shift = get_object_or_404(ShiftLog, id=shift_id)
    else:
        shift = ShiftLog.get_current_shift(
            plant="MAIN_PLANT",
            section="SectionA",
            sub_section="Line1",
            now=now
        )

    # =========================
    # ALL LOGS FOR SHIFT
    # =========================
    plant_logs = (
        PlantLog.objects
        .filter(shift_log=shift)
        .select_related(
            "shift_log",
            "asset_state",
            "asset_state__drive",
            "asset_state__plc",
            "cause",
            "operator",
            "supervisor",
        )
        .order_by("start_time", "id")
    )

    # =========================
    # SPLIT BY LINE
    # =========================
    logs_A = plant_logs.filter(asset_line__in=["A", "BOTH"])
    logs_B = plant_logs.filter(asset_line__in=["B", "BOTH"])

    # =========================
    # GANTT PER LINE
    # =========================
    shift_gantt_data_A = get_shift_gantt_data(shift, logs_A)
    shift_gantt_data_B = get_shift_gantt_data(shift, logs_B)

    context = {
        "shift": shift,
        "logs_A": logs_A,
        "logs_B": logs_B,
        "shift_gantt_data_A": shift_gantt_data_A,
        "shift_gantt_data_B": shift_gantt_data_B,
        "now": now,
    }

    return render(request, "logstats/operator_shift.html", context)



@login_required
@require_POST
def update_plantlog_cause(request, log_id):
    log = get_object_or_404(PlantLog, id=log_id)

    if log.shift_log.is_locked:
        return JsonResponse({"status": "error", "message": "Shift locked"})

    cause_id = request.POST.get("cause")
    remarks = request.POST.get("cause_remarks", "").strip()

    print("cause_id")
    print(cause_id)
    print("remarks")
    print(remarks)

    if cause_id:
        log.cause = get_object_or_404(CauseChoice, id=cause_id)
    else:
        log.cause = None

    log.remarks = remarks
    log.save(update_fields=["cause", "remarks"])

    return JsonResponse({
        "status": "success",
        "cause": log.cause.description if log.cause else "",
        "remarks": log.remarks
    })

@login_required
def operator_shift_logs_partial(request, shift_id):
    shift = get_object_or_404(ShiftLog, id=shift_id)

    print("Inside operator_shift_logs_partial")
    print("Shift_id:",shift_id)

    line = request.GET.get("line")  # "A" or "B"

    print("line:", line)

    plant_logs = (
        PlantLog.objects
        .filter(shift_log=shift)
        .select_related(
            "shift_log",
            "department_activity",
            "event",
            "cause",
            "operator",
            "supervisor",
        )
        .order_by("start_time", "id")
    )

    # =========================
    # FILTER BY LINE
    # =========================
    if line == "A":
        plant_logs = plant_logs.filter(asset_line__in=["A", "BOTH"])
    elif line == "B":
        plant_logs = plant_logs.filter(asset_line__in=["B", "BOTH"])

    misc_causes = CauseChoice.objects.filter(
        drive__isnull=True,
        plc__isnull=True
    )

    return render(
        request,
        "logstats/partials/plant_logs.html",
        {
            "shift": shift,
            "plant_logs": plant_logs,
            "misc_causes": misc_causes,
            "line": line,  # optional if template needs it
        }
    )


##@login_required
##def operator_shift_logs_partial(request, shift_id):
##    shift = get_object_or_404(ShiftLog, id=shift_id)

##    plant_logs = (
##        PlantLog.objects
##        .filter(shift_log=shift)
##        .select_related(
##            "shift_log",
##            "department_activity",
##            "event",
##            "cause",
##            "operator",
##            "supervisor",
##        )
##        .order_by("start_time", "id")
##    )


##    misc_causes = CauseChoice.objects.filter(
##        drive__isnull=True,
##        plc__isnull=True
##    )

##    return render(
##        request,
##        "logstats/partials/plant_logs.html",
##        {
##            "shift": shift,
##            "plant_logs": plant_logs,
##            "misc_causes": misc_causes
##        }
##    )


#@login_required
#@require_POST
#def update_plantlog_cause(request, log_id):
#    plant_log = get_object_or_404(
#        PlantLog.objects.select_related("shift_log"),
#        id=log_id
#    )

#    if plant_log.shift_log and plant_log.shift_log.is_locked:
#        return JsonResponse({
#            "status": "error",
#            "message": "Shift is locked"
#        })

#    text = request.POST.get("other_cause", "").strip()
#    if not text:
#        return JsonResponse({
#            "status": "error",
#            "message": "Cause cannot be empty"
#        })

#    cause = plant_log.cause

#    if cause:
#        cause.description = text
#        cause.save()
#    else:
#        cause = CauseChoice.objects.create(
#            drive=plant_log.drive,
#            plc=plant_log.plc,
#            department=plant_log.department_activity,
#            code=f"CUSTOM_{plant_log.id}",
#            description=text
#        )
#        plant_log.cause = cause
#        plant_log.save(update_fields=["cause"])

#    return JsonResponse({
#        "status": "success",
#        "cause_display": cause.description
#    })

#@login_required
#def operator_shift_view(request, shift_id=None):
#    now = timezone.localtime()

#    # Resolve shift
#    if shift_id:
#        shift = get_object_or_404(ShiftLog, id=shift_id)
#    else:
#        shift_code = get_shift_from_time(now)
#        shift, _ = ShiftLog.objects.get_or_create(
#            date=now.date(),
#            shift=shift_code
#        )

#    plant_logs = (
#        PlantLog.objects
#        .filter(shift_log=shift)
#        .select_related(
#            "drive",
#            "plc",
#            "cause",
#            "operator",
#            "shift_log"
#        )
#        .order_by("start_time", "id")
#    )

#    context = {
#        "shift": shift,
#        "plant_logs": plant_logs,
#        "now": now,
#    }

#    # 🖥 Full page
#    return render(
#        request,
#        "logstats/operator_shift.html",
#        context
#    )

    ## 🔁 Partial refresh
    #if request.method == "POST":
    #    return render(
    #        request,
    #        "logstats/partials/plant_logs.html",
    #        context
    #    )



#@login_required
#@require_POST
#def operator_shift_logs_partial(request, shift_id):
#    shift = get_object_or_404(ShiftLog, id=shift_id)

#    plant_logs = (
#        PlantLog.objects
#        .filter(shift_log=shift)
#        .select_related("drive", "plc", "cause")
#        .order_by("start_time")
#    )

#    return render(
#        request,
#        "logstats/partials/plant_logs.html",
#        {
#            "shift": shift,
#            "plant_logs": plant_logs,
#        }
#    )

@login_required
@require_POST
def delete_plantlog_cause(request, log_id):
    plant_log = get_object_or_404(
        PlantLog.objects.select_related("shift_log"),
        id=log_id
    )

    if plant_log.shift_log and plant_log.shift_log.is_locked:
        return JsonResponse({
            "status": "error",
            "message": "Shift is locked"
        })

    if plant_log.cause:
        plant_log.cause.delete()
        plant_log.cause = None
        plant_log.save(update_fields=["cause"])

    return JsonResponse({"status": "success"})

@login_required
@require_POST
def update_shift_kpis(request, shift_id):
    shift = get_object_or_404(ShiftLog, id=shift_id)

    if shift.is_locked:
        return HttpResponse(
            "<div class='alert alert-warning'>Shift is locked</div>",
            status=403,
        )

    form = ShiftKPIForm(request.POST, instance=shift)

    if form.is_valid():
        form.save()

        # 🔥 Recalculate from logs before saving
        shift.calculate_kpis_from_logs()

        return render(
            request,
            "logstats/partials/shift_kpi_section.html",
            {
                "shift": shift,
                "message": "KPIs updated successfully",
            },
        )

    # If invalid → re-render with errors
    return render(
        request,
        "logstats/partials/shift_kpi_section.html",
        {
            "shift": shift,
            "form_errors": form.errors,
        },
        status=400,
    )

def shift_kpis_partial(request, shift_id):
    shift = get_object_or_404(ShiftLog, id=shift_id)
    return render(request, "logstats/partials/shift_kpis.html", {
        "shift": shift
    })


def line_dashboard_partial(request, shift_id):
    shift = get_object_or_404(ShiftLog, id=shift_id)
    line = request.GET.get("line")

    gantt_data = get_shift_gantt_data_for_line(shift, line)

    if line == "A":
        run_time = shift.total_run_time_min_A
        down_time = shift.total_down_time_min_A
        availability = shift.availability_percent_A
    else:
        run_time = shift.total_run_time_min_B
        down_time = shift.total_down_time_min_B
        availability = shift.availability_percent_B

    context = {
        "shift": shift,
        "line": line,
        "run_time": run_time,
        "down_time": down_time,
        "availability": availability,
        "gantt_data": gantt_data,
    }

    return render(request, "logstats/partials/line_dashboard.html", context)


def get_shift_time_range(date, shift_code):
    """
    Returns start and end datetime for a given date and shift code.
    Shift codes: 'A', 'B', 'C'
    """
    if shift_code == "A":
        start_time = time(6, 0)
        end_time = time(14, 0)
    elif shift_code == "B":
        start_time = time(14, 0)
        end_time = time(22, 0)
    else:  # 'C'
        start_time = time(22, 0)
        end_time = time(6, 0)

    start_dt = timezone.make_aware(datetime.combine(date, start_time))

    # If shift C, end is next day morning
    if shift_code == "C":
        end_dt = timezone.make_aware(datetime.combine(date + timedelta(days=1), end_time))
    else:
        end_dt = timezone.make_aware(datetime.combine(date, end_time))

    return start_dt, end_dt

def lock_shift(request, shift_id):
    shift = get_object_or_404(ShiftLog, id=shift_id)

    if not request.user.has_perm("plantlog.lock_shift"):
        return HttpResponseForbidden()

    shift.calculate_kpis_from_logs()
    shift.is_locked = True
    shift.save()

    shift.locked_at = timezone.now()
    shift.supervisor = request.user
    shift.save()

@login_required
def lock_shift_view(request, shift_id):
    shift = get_object_or_404(ShiftLog, id=shift_id)

    if shift.is_locked:
        return HttpResponse("Already locked")

    shift.lock_shift()

    return redirect("shift_detail", shift_id=shift.id)


