# drives/views.py
###from http.client import HTTPResponse
###from multiprocessing import context
###from django.shortcuts import HttpResponse
###from django.shortcuts import render
###from django.template import loader
###from django.db import transaction
###import json
###from django.core.serializers import serialize
###from django.forms import modelformset_factory
###import uuid
###from django.urls import reverse
###from django.views.decorators.csrf import csrf_exempt, csrf_protect
###from django.views.decorators.csrf import requires_csrf_token
###from django.views.decorators.csrf import ensure_csrf_cookie
###from django.shortcuts import redirect
###from django.test import TestCase, Client
###from django.shortcuts import get_object_or_404
###from django.http import JsonResponse
####import cv2
###from django.http import StreamingHttpResponse
###import os
###import time

###from django.shortcuts import render
####import cv2
###from django.http import StreamingHttpResponse

###from django.views.decorators import gzip
###import threading
###import numpy as np

###from datetime import datetime
###from urllib.parse import urlparse

###import subprocess

####import os

####class VideoCameraPlay(View):
###from django.http import JsonResponse, HttpResponseBadRequest
###from django.views.decorators.http import require_POST
###from django.utils import timezone
###from django.db import transaction
###from .forms import LogReasonForm
####from core.models import LogSheet, AutoLogConfig
###from core.utils.utils import get_last_n_shifts, logs_to_pdf_response, get_shift_for_dt
####from core.models import DriveData  # adjust import if your drive model is named differently
###import json

###from django.apps import apps

###from .dev_edge_polling_plc import dev_polling_recv

###from django.utils import timezone
###from django.utils.dateparse import parse_datetime

###from core.models import PlcDevice

###from .dev_edge_polling_plc import archive_poll_sync_db

#######################################################################################################################
#######################################################################################################################

# ==========================================================
# Standard Library
# ==========================================================
import json
import os
import subprocess
import threading
import time
import uuid

from datetime import datetime
from http.client import HTTPResponse
from multiprocessing import context
from urllib.parse import urlparse

# ==========================================================
# Third-party Libraries
# ==========================================================
import numpy as np

# ==========================================================
# Django
# ==========================================================
from django.apps import apps
from django.core.serializers import serialize
from django.db import transaction
from django.forms import modelformset_factory

from django.http import (
    HttpResponse,
    HttpResponseBadRequest,
    JsonResponse,
    StreamingHttpResponse,
)

from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)

from django.template import loader
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from django.views.decorators import gzip
from django.views.decorators.csrf import (
    csrf_exempt,
    csrf_protect,
    ensure_csrf_cookie,
    requires_csrf_token,
)
from django.views.decorators.http import require_POST

# ==========================================================
# Local Application Imports
# ==========================================================
from core.models import PlcDevice
from core.utils.utils import (
    get_last_n_shifts,
    get_shift_for_dt,
    logs_to_pdf_response,
)

from .dev_edge_polling_plc import (
    archive_poll_sync_db,
    dev_polling_recv,
)

from .forms import LogReasonForm

# ==========================================================
# Optional / Commented Imports
# ==========================================================
# import cv2
# from core.models import DriveData
# from core.models import LogSheet, AutoLogConfig
# class VideoCameraPlay(View):

LogSheet = apps.get_model("core", "LogSheet")
AutoLogConfig = apps.get_model("core", "AutoLogConfig")
DriveData = apps.get_model("core", "DriveData")

def logs_page(request):
    cfg = AutoLogConfig.objects.first()
    return render(request, "drives/logs.html", {"autolog": cfg})

def api_current_candidate(request):
    # highest priority, current_value == 0
    drive = DriveData.objects.filter(current_value=0).order_by("-priority_score").first()
    if not drive:
        return JsonResponse({"status":"no_candidate"})
    # attempt to pick a "stopped since" timestamp on drive (if available)
    stopped_since = getattr(drive, "last_stopped", None) or getattr(drive, "last_updated", None)
    return JsonResponse({
        "status":"ok",
        "drive": {
            "id": drive.id,
            "name": getattr(drive, "drive_name", getattr(drive, "name", str(drive))),
            "priority_score": drive.priority_score,
            "current_value": drive.current_value,
            "stopped_since": stopped_since.isoformat() if stopped_since else None
        }
    })

@require_POST
def api_create_log(request):
    try:
        payload = json.loads(request.body.decode())
    except:
        return HttpResponseBadRequest("Invalid JSON")

    drive_id = payload.get("drive_id")
    if not drive_id:
        return HttpResponseBadRequest("Missing drive_id")

    drive = get_object_or_404(DriveData, pk=drive_id)
    start = payload.get("start_time")
    end = payload.get("end_time")
    reason = payload.get("reason", "")
    auto_generated = bool(payload.get("auto_generated", False))

    with transaction.atomic():
        L = LogSheet.objects.create(
            drive=drive,
            start_time = timezone.datetime.fromisoformat(start) if start else timezone.now(),
            end_time = timezone.datetime.fromisoformat(end) if end else None,
            reason = reason,
            auto_generated = auto_generated,
            created_by = request.user if request.user.is_authenticated else None,
            shift = get_shift_for_dt(timezone.now())[0]
        )
    return JsonResponse({"status":"created", "log_id": L.id})

def api_get_logs_shift(request):
    which = request.GET.get("which")
    if which == "last3":
        ranges = get_last_n_shifts(3)
        out = []
        for label, s, e in ranges:
            logs = LogSheet.objects.filter(start_time__gte=s, start_time__lte=e).order_by("-start_time")
            out.append({
                "label": label,
                "start": s.isoformat(),
                "end": e.isoformat(),
                "logs": [{"id": l.id, "drive": str(l.drive), "start": l.start_time.isoformat(), "end": (l.end_time.isoformat() if l.end_time else None), "reason": l.reason} for l in logs]
            })
        return JsonResponse({"status":"ok", "shifts": out})
    # optional start/end query params
    start = request.GET.get("start")
    end = request.GET.get("end")
    if start and end:
        s = timezone.datetime.fromisoformat(start)
        e = timezone.datetime.fromisoformat(end)
        qs = LogSheet.objects.filter(start_time__gte=s, start_time__lte=e)
    else:
        qs = LogSheet.objects.order_by("-start_time")[:100]
    data = [{"id": l.id, "drive": str(l.drive), "start": l.start_time.isoformat(), "end": (l.end_time.isoformat() if l.end_time else None), "reason": l.reason, "auto": l.auto_generated} for l in qs]
    return JsonResponse({"status":"ok", "logs": data})

@require_POST
def api_export_pdf(request):
    try:
        payload = json.loads(request.body.decode())
    except:
        return HttpResponseBadRequest("Invalid JSON")
    ids = payload.get("log_ids", [])
    if not ids:
        return HttpResponseBadRequest("Missing log_ids")
    logs = LogSheet.objects.filter(id__in=ids).order_by("start_time")
    return logs_to_pdf_response(logs, title="Selected Drive Logs")

def plc_room(request):
    """Render the PLC live monitoring page."""
    return render(request, 'drives/room.html')

def room_look1(request):
    return render(request, 'modTest/room.html')

def index(request):
    return render(request, "modTest/index.html")

def room(request, room_name):
    return render(request, "modTest/room - look2 - plc.html", {"room_name": room_name})

@csrf_exempt
def receive_plc_data_live(request):

    # ------------------------
    # AUTH CHECK
    # ------------------------
    if request.headers.get("X-EDGE-KEY") != os.getenv("EDGE_API_KEY"):

        return JsonResponse(
            {"error": "Unauthorized"},
            status=401
        )

    # ------------------------
    # METHOD CHECK
    # ------------------------
    if request.method != "POST":

        return JsonResponse(
            {"error": "POST required"},
            status=405
        )

    try:

        data = json.loads(request.body)

        plc_id = data["plc_id"]

        recv_tags = data.get(
            "recv_tags",
            []
        )

        recv_res = data.get(
            "recv_res",
            []
        )

        sampled_at = data.get(
            "sampled_at"
        )

        dev_polling_recv(
            plc_id,
            recv_tags,
            recv_res,
            sampled_at
        )

        return JsonResponse(
            {
                "status": "ok"
            }
        )

    except Exception as e:

        traceback.print_exc()

        return JsonResponse(
            {
                "status": "failed",
                "error": str(e)
            },
            status=500
        )


@csrf_exempt
def receive_plc_data_archive(request):

    # ------------------------
    # AUTH CHECK
    # ------------------------
    if request.headers.get("X-EDGE-KEY") != os.getenv("EDGE_API_KEY"):

        return JsonResponse(
            {"error": "Unauthorized"},
            status=401
        )

    # ------------------------
    # METHOD CHECK
    # ------------------------
    if request.method != "POST":

        return JsonResponse(
            {"error": "POST required"},
            status=405
        )

    try:

        data = json.loads(request.body)

        plc_id = data["plc_id"]

        recv_tags = data.get(
            "recv_tags",
            []
        )

        recv_res = data.get(
            "recv_res",
            []
        )

        sampled_at = data.get(
            "sampled_at"
        )

        # ---------------------------------------
        # Resolve PLC
        # ---------------------------------------
        try:

            plc = PlcDevice.objects.get(
                plc_id=plc_id
            )

        except PlcDevice.DoesNotExist:

            return JsonResponse(
                {
                    "status": "failed",
                    "error": f"PLC {plc_id} not found"
                },
                status=404
            )

        # ---------------------------------------
        # Parse sampled_at
        # ---------------------------------------

        if sampled_at:

            try:

                if isinstance(sampled_at, str):

                    sampled_at = parse_datetime(
                        sampled_at
                    )

            except Exception:

                sampled_at = timezone.now()

        else:

            sampled_at = timezone.now()

        # ---------------------------------------
        # Archive only
        # ---------------------------------------

        archive_poll_sync_db(
            plc,
            recv_tags,
            recv_res,
            sampled_at
        )

        return JsonResponse(
            {
                "status": "ok"
            }
        )

    except Exception as e:

        traceback.print_exc()

        return JsonResponse(
            {
                "status": "failed",
                "error": str(e)
            },
            status=500
        )


##@csrf_exempt
##def receive_plc_data(request):

##    # ------------------------
##    # AUTH CHECK
##    # ------------------------
##    if request.headers.get(
##        "X-EDGE-KEY"
##    ) != os.getenv(
##        "EDGE_API_KEY"
##    ):

##        return JsonResponse(
##            {
##                "error": "Unauthorized"
##            },
##            status=401
##        )

##    # ------------------------
##    # METHOD CHECK
##    # ------------------------
##    if request.method != "POST":

##        return JsonResponse(
##            {
##                "error": "POST required"
##            },
##            status=405
##        )

##    try:

##        data = json.loads(
##            request.body
##        )

##        plc_id = data["plc_id"]

##        recv_tags = data.get(
##            "recv_tags",
##            []
##        )

##        recv_res = data.get(
##            "recv_res",
##            []
##        )

##        dev_polling_recv(
##            plc_id,
##            recv_tags,
##            recv_res
##        )

##        return JsonResponse(
##            {
##                "status": "ok"
##            }
##        )

##    except Exception as e:

##        return JsonResponse(
##            {
##                "status": "failed",
##                "error": str(e)
##            },
##            status=500
##        )


