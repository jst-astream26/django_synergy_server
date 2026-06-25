# dj_synergy_project/sensors/views.py

import os
from django.shortcuts import redirect, render, get_object_or_404
from django.http import JsonResponse
#from core.models import Sensor, SensorReading, DashboardSlot, UserDashboardPreference, LoginOTP

from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_POST
import json
import datetime
from django.utils.timezone import now
from datetime import timedelta
from django.utils import timezone
from django.db.models import Avg
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from django.contrib.auth import authenticate, login, logout

#from django.contrib.auth.models import User

from django.contrib.auth import get_user_model

User = get_user_model()

from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.conf import settings
from django.contrib import messages
import random

from django.views.decorators.clickjacking import xframe_options_exempt

# sensors/views.py
from django.db.models import Q
#from .ai_utils import predict_motor_state

from django.template.loader import render_to_string

import random
import string

from django.apps import apps
import logging
logger = logging.getLogger(__name__)


Sensor = apps.get_model("core", "Sensor")
SensorReading = apps.get_model("core", "SensorReading")
DashboardSlot = apps.get_model("core", "DashboardSlot")
UserDashboardPreference = apps.get_model("core", "UserDashboardPreference")
LoginOTP = apps.get_model("core", "LoginOTP")

@csrf_exempt
@require_POST
def update_thresholds(request, sensor_id):
    try:
        data = json.loads(request.body.decode("utf-8"))
        over = data.get("overcurrent_threshold")
        under = data.get("undercurrent_threshold")

        sensor = Sensor.objects.get(sensor_id=sensor_id)
        sensor.overcurrent_threshold = over
        sensor.undercurrent_threshold = under
        sensor.save(update_fields=["overcurrent_threshold", "undercurrent_threshold"])

        return JsonResponse({"status": "ok"})
    except Sensor.DoesNotExist:
        return JsonResponse({"error": "Sensor not found"}, status=404)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@login_required
def dashboard_partial(request):
    order_param = request.GET.get("order", "")
    order = [x for x in order_param.split(",") if x]
    print(f"Dashboard partial being called...")
    all_sensors = list(Sensor.objects.all())
    ordered_sensors = []

    for sid in order:
        s = Sensor.objects.filter(sensor_id=sid).first()
        if s:
            ordered_sensors.append(s)

    for s in all_sensors:
        if s not in ordered_sensors:
            ordered_sensors.append(s)

    slots = {f"slot{i}": s for i, s in enumerate(ordered_sensors, start=1)}
    return render(request, "sensors/dashboard_slots.html", {"slots": slots, "sensors": all_sensors})

def sensor_history_api(request):
    sensor_id = request.GET.get("sensor_id")
    before = request.GET.get("before")
    limit = int(request.GET.get("limit", 20))

    try:
        sensor = Sensor.objects.get(sensor_id=sensor_id)
    except Sensor.DoesNotExist:
        return JsonResponse({"error": "Sensor not found"}, status=404)

    qs = SensorReading.objects.filter(sensor=sensor).order_by("-timestamp")

    if before:
        # only fetch older readings
        qs = qs.filter(timestamp__lt=before)

    readings = qs[:limit]

    data = []
    for r in readings:
        local_time = timezone.localtime(r.timestamp)
        data.append({
            "timestamp": local_time.strftime("%H:%M:%S"),
            "date": local_time.strftime("%d-%b-%Y"),
            "values": {
                "current_value": r.current_value,
                "voltage": r.voltage,
                "current_r": r.current_r,
                "current_y": r.current_y,
                "current_b": r.current_b,
                "voltage_r": r.voltage_r,
                "voltage_y": r.voltage_y,
                "voltage_b": r.voltage_b,
                "temperature": r.temperature,
                "single_value": r.single_value,
            }
        })

    return JsonResponse({"readings": list(reversed(data))})

def generate_captcha():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        captcha_input = request.POST.get("captcha")
        captcha_session = request.session.get("captcha")

        if captcha_input != captcha_session:
            messages.error(request, "Invalid CAPTCHA. Please try again.")
            request.session["captcha"] = generate_captcha()
            return render(request, "sensors/login.html", {"captcha": request.session["captcha"]})

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect("sensors:home")
        else:
            messages.error(request, "Invalid credentials")

    request.session["captcha"] = generate_captcha()
    return render(request, "sensors/login.html", {"captcha": request.session["captcha"]})

def get_active_users(request):
    """Return list of users active within the last 5 minutes."""
    now = timezone.now()
    active_users = User.objects.filter(last_login__gte=now - timedelta(minutes=5))
    data = {"users": [u.username for u in active_users]}
    return JsonResponse(data)

@csrf_exempt
@login_required
def save_sensor_order(request):
    if request.method == "POST":
        data = json.loads(request.body)
        order = data.get("order", [])
        pref, _ = UserDashboardPreference.objects.get_or_create(user=request.user)
        selected = pref.selected_sensors or {}
        selected["order"] = order
        pref.selected_sensors = selected
        pref.save()
        pref.refresh_from_db()  # ✅ ensure latest commit before broadcasting

        # Broadcast to dashboard group so all connected dashboards refresh slots
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            "dashboards",
            {
                "type": "send_update",      # this triggers DashboardConsumer.send_update
                "data": {
                    "action": "order_update",
                    "order": order,
                },
            }
        )
        return JsonResponse({"status": "ok", "order": order})
    else:
        return JsonResponse({"status": "error"}, status=400)
    #return redirect("dashboard")

@login_required
def get_sensor_order(request):
    pref, _ = UserDashboardPreference.objects.get_or_create(user=request.user)
    order = pref.selected_sensors.get("order")
    print("order:")
    print(order)
    if not order:
        print("get_sensor_order: order could not be fetch")
        order = list(Sensor.objects.values_list("sensor_id", flat=True)[:3])
        pref.selected_sensors["order"] = order
        pref.save()
    return JsonResponse({"order": order})

def ai_analysis_view(request, sensor_id):
    sensor = Sensor.objects.get(sensor_id=sensor_id)
    results = None
    readings = None

    if request.method == "POST":
        start_date = request.POST.get("start_date")
        end_date = request.POST.get("end_date")
        param = request.POST.get("parameter")

        # Convert to datetime
        start_dt = timezone.datetime.strptime(start_date, "%d-%m-%Y")
        end_dt = timezone.datetime.strptime(end_date, "%d-%m-%Y")

        # Filter data from DB
        readings = SensorReading.objects.filter(
            sensor=sensor,
            timestamp__range=(start_dt, end_dt)
        ).order_by("timestamp")

        # Collect three-phase current data
        currents_R = [r.current_r for r in readings if r.current_r is not None]
        currents_Y = [r.current_y for r in readings if r.current_y is not None]
        currents_B = [r.current_b for r in readings if r.current_b is not None]

        ## Run AI model
        #results = predict_motor_state(currents_R, currents_Y, currents_B)

    return render(request, "sensors/ai_analysis.html", {
        "sensor": sensor,
        "results": results,
        "readings": readings,
    })

def documents_browser(request):
    base_path = settings.MEDIA_ROOT

    def build_tree(path):
        tree = {"name": os.path.basename(path), "path": os.path.relpath(path, base_path), "type": "folder", "children": []}
        try:
            for entry in sorted(os.listdir(path)):
                full_path = os.path.join(path, entry)
                if entry.endswith(":Zone.Identifier"):  # skip junk files
                                    continue
                if os.path.isdir(full_path):
                    tree["children"].append(build_tree(full_path))
                else:
                    tree["children"].append({
                        "name": entry,
                        "path": os.path.relpath(full_path, base_path),
                        "type": "file"
                    })
        except PermissionError:
            pass
        return tree

    folders = []
    for entry in sorted(os.listdir(base_path)):
        full_path = os.path.join(base_path, entry)
        if os.path.isdir(full_path):
            folders.append(build_tree(full_path))

    return render(request, "sensors/documents_browser.html", {"folders": folders})

def home(request):
    return render(request, "sensors/homepage.html", {"server_time": now()})


def register_view(request):
    if request.method == "POST":
        username = request.POST["username"]
        email = request.POST["email"]
        password = request.POST["password"]

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists")
        else:
            user = User.objects.create_user(username=username, email=email, password=password)
            messages.success(request, "Registration successful! Please login.")
            return redirect("login")

    return render(request, "sensors/register.html")

def logout_view(request):
    logout(request)
    return redirect("sensors:home")

#@login_required
@login_required(login_url='/login/')
def dashboard(request):
    pref, _ = UserDashboardPreference.objects.get_or_create(user=request.user)
    selected = pref.selected_sensors or {}

    # Safely extract order list
    order = selected.get("order", [])
    print("Sensor order from preferences:", order)

    # Get all sensors and reorder according to saved order
    all_sensors = list(Sensor.objects.all())
    ordered_sensors = []

    # Add sensors in saved order first
    for sensor_id in order:
        s = Sensor.objects.filter(sensor_id=sensor_id).first()
        if s:
            ordered_sensors.append(s)

    # Add remaining sensors (not in saved order) at the end
    for s in all_sensors:
        if s not in ordered_sensors:
            ordered_sensors.append(s)

    # Dynamically create slots for *all* sensors
    slots = {}
    for i, sensor in enumerate(ordered_sensors, start=1):
        slots[f"slot{i}"] = sensor

    context = {
        "slots": slots,          # dict of slotN: Sensor
        "sensors": all_sensors,  # full list
        "order": order,          # saved order
    }

    print("Dashboard.html called from sensors/views")
    return render(request, "sensors/dashboard.html", context)

@login_required
def update_dashboard_choice(request):
    if request.method == "POST":
        slot = request.POST["slot"]
        sensor_id = request.POST["sensor_id"]

        pref, _ = UserDashboardPreference.objects.get_or_create(user=request.user)
        pref.selected_sensors[slot] = sensor_id
        pref.save()

    return redirect("dashboard")

@login_required
def add_slot(request):
    """Add a new dashboard slot for this user."""
    last_slot = DashboardSlot.objects.filter(user=request.user).order_by("-slot").first()
    next_slot = (last_slot.slot + 1) if last_slot else 1
    DashboardSlot.objects.create(user=request.user, slot=next_slot)
    return redirect("dashboard")

@xframe_options_exempt
@login_required
def sensor_detail(request, sensor_id):
    sensor = get_object_or_404(Sensor, sensor_id=sensor_id)
    return render(request, "sensors/sensor_detail.html", {
        "sensor": sensor,
        "sensor_id": sensor.sensor_id,
    })

# Password reset with OTP
def password_reset_request(request):
    if request.method == "POST":
        email = request.POST["email"]
        try:
            user = User.objects.get(email=email)
            otp = str(random.randint(100000, 999999))
            LoginOTP.objects.create(user=user, code=otp)

            send_mail(
                "Your OTP Code",
                f"Use this code to reset your password: {otp}",
                settings.DEFAULT_FROM_EMAIL,
                [email],
            )
            request.session["reset_user_id"] = user.id
            return redirect("password_reset_confirm")
        except User.DoesNotExist:
            messages.error(request, "No user with this email.")
    return render(request, "sensors/password_reset.html")

def password_reset_confirm(request):
    if request.method == "POST":
        code = request.POST["otp"]
        new_password = request.POST["password"]

        user_id = request.session.get("reset_user_id")
        if not user_id:
            messages.error(request, "Session expired. Try again.")
            return redirect("password_reset")

        user = User.objects.get(id=user_id)
        otp_entry = LoginOTP.objects.filter(user=user, code=code).order_by("-created_at").first()
        if otp_entry and otp_entry.is_valid():
            user.set_password(new_password)
            user.save()
            messages.success(request, "Password reset successful! Please login.")
            return redirect("login")
        else:
            messages.error(request, "Invalid or expired OTP")
    return render(request, "sensors/password_reset_confirm.html")

# sensors/services.py

from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.utils import timezone


def push_to_ws(sensor, value, timestamp=None):
    """
    Lightweight WebSocket push for PLC (NO DB writes).
    """

    if timestamp is None:
        timestamp = timezone.now()

    # ----------------------------
    # STATUS CALCULATION (same logic)
    # ----------------------------
    if value > sensor.overcurrent_threshold:
        status = "overcurrent"
    elif value < sensor.undercurrent_threshold:
        status = "trip"
    else:
        status = "normal"

    ## ----------------------------
    ## TIME DELAY CHECK (1 sec)
    ## ----------------------------
    #if sensor.last_updated:
    #    time_diff = (timestamp - sensor.last_updated).total_seconds()

    #    if time_diff < 1:
    #        return  # ⛔ skip (too frequent)

    # ----------------------------
    # UPDATE SENSOR MODEL (only if changed)
    # ----------------------------
    if (sensor.last_status != status) or (sensor.last_value != value):
        sensor.last_status = status
        sensor.last_value = value
        sensor.last_updated = timestamp
        sensor.save(update_fields=["last_status", "last_value", "last_updated"])

    # ----------------------------
    # COMMON PAYLOAD
    # ----------------------------
    payload = {
        "sensor_id": sensor.sensor_id,
        "sensor_type": sensor.sensor_type,
        ##"value": value,
        ##"values": value,
        "status": status,
        "values": [value],
        "timestamp": timestamp.isoformat(),
        "monthly_avg": None,  # PLC doesn't need this
    }

    channel_layer = get_channel_layer()

    # ----------------------------
    # 1. STATUS GROUP (same as API)
    # ----------------------------
    async_to_sync(channel_layer.group_send)(
        "sensor_updates",
        {
            "type": "send_sensor_update",
            "data": {
                "sensor_id": sensor.sensor_id,
                "status": status,
                ##"value": value,
                "values": value,
                "sensor_type": sensor.sensor_type,
            },
        },
    )

    # ----------------------------
    # 2. DASHBOARD GROUP
    # ----------------------------
    async_to_sync(channel_layer.group_send)(
        "dashboards",
        {
            "type": "send_update",
            "data": payload,
        },
    )

    # ----------------------------
    # 3. SENSOR-SPECIFIC GROUP
    # ----------------------------
    async_to_sync(channel_layer.group_send)(
        f"sensor_{sensor.sensor_id}",
        {
            #"type": "sensor_update",
            "type": "send_sensor_update",
            "data": {
                "sensor_id": sensor.sensor_id,
                "sensor_type": sensor.sensor_type,
                "status": status,
                "values": [value],
                "timestamp": timestamp.isoformat(),
            },
        },
    )

    # ----------------------------
    # 4. PLANT DASHBOARD-SPECIFIC GROUP
    # ----------------------------

    async_to_sync(channel_layer.group_send)(
        "plc_updates",
        {
            "type": "broadcast",   # single handler
            "data": {
                "id": sensor.sensor_id,
                "value": value,
                "status": status,
                "ts": timestamp.isoformat(),                
            }
        }
    )
    #async_to_sync(channel_layer.group_send)(
    #    "plc_updates",
    #    {
    #        "type": "broadcast",   # single handler
    #        "data": {
    #            "type": "sensor",   # 👈 actual message type
    #            "payload": {
    #                "id": sensor.sensor_id,
    #                "value": value,
    #                "status": status,
    #                "ts": timestamp.isoformat(),
    #            }
    #        }
    #    }
    #)

@csrf_exempt
@require_POST
def sensor_data(request, sensor_id):
    try:
        data = json.loads(request.body.decode("utf-8"))
        #print(f"Sensor {sensor_id} received data:", data)
        print(f"Sensor {sensor_id} received data:")
        sensor, created = Sensor.objects.get_or_create(sensor_id=sensor_id)

        timestamp_now = timezone.now()

        latest_value = None

        #print(sensor.sensor_type)
        if created and not sensor.sensor_type:
            sensor.sensor_type = "single_value"  # default
            sensor.save()

        field = None
        if sensor.sensor_type == "single_phase":
            latest_value = data.get("value")
            reading = SensorReading.objects.create(
                sensor=sensor,
                current_value=data.get("value"),
                voltage=data.get("voltage"),
                #timestamp=timestamp_now,
            )
            field = "current_value"

        elif sensor.sensor_type == "temperature":
            latest_value = data.get("value")
            reading = SensorReading.objects.create(
                sensor=sensor,
                temperature=data.get("value"),
                #timestamp=timestamp_now,
            )
            field = "temperature"

        elif sensor.sensor_type == "three_phase":
            # Take average of three-phase currents for simplicity
            currents = [data.get("current_r"), data.get("current_y"), data.get("current_b")]
            currents = [c for c in currents if c is not None]
            latest_value = sum(currents) / len(currents) if currents else None
            reading = SensorReading.objects.create(
                sensor=sensor,
                current_r=data.get("current_r"),
                current_y=data.get("current_y"),
                current_b=data.get("current_b"),
                voltage_r=data.get("voltage_r"),
                voltage_y=data.get("voltage_y"),
                voltage_b=data.get("voltage_b"),
                #timestamp=timestamp_now,
            )
            field = "current_r"

        elif sensor.sensor_type == "single_value":
            latest_value = data.get("value")
            reading = SensorReading.objects.create(
                sensor=sensor,
                single_value=data.get("value"),
                #timestamp=timestamp_now,
            )
            field = "single_value"

        if not field:
            return JsonResponse({"error": f"Unknown sensor_type {sensor.sensor_type}"}, status=400)

        # ✅ Determine and update status based on thresholds
        if latest_value is not None:
            if latest_value > sensor.overcurrent_threshold:
                new_status = "overcurrent"
            elif latest_value < sensor.undercurrent_threshold:
                new_status = "trip"
            else:
                new_status = "normal"

            print(f"New status of sensor")
            print(new_status)
            # Update sensor model if status/value changed
            if (sensor.last_status != new_status) or (sensor.last_value != latest_value):
                sensor.last_status = new_status
                sensor.last_value = latest_value
                sensor.last_updated = timestamp_now
                sensor.save(update_fields=["last_status", "last_value", "last_updated"])

                # ✅ Broadcast status update to SensorStatusConsumer
                channel_layer = get_channel_layer()
                async_to_sync(channel_layer.group_send)(
                    "sensor_updates",
                    {
                        "type": "send_sensor_update",
                        "data": {
                            "sensor_id": sensor.sensor_id,
                            "status": sensor.last_status,
                            "value": sensor.last_value,
                            "sensor_type": sensor.sensor_type,
                        },
                    },
                )


        # Compute monthly average
        now = timezone.now()
        monthly_avg = SensorReading.objects.filter(
            sensor=sensor,
            timestamp__month=now.month,
            timestamp__year=now.year,
        ).aggregate(avg=Avg(field))["avg"]

        payload = {
                    "sensor_id": sensor_id,
                    "sensor_type": sensor.sensor_type,
                    "value": sensor.last_value,
                    "timestamp": reading.timestamp.strftime("%H:%M:%S"), ##reading.timestamp.strftime("%H:%M:%S"),
                    "monthly_avg": monthly_avg,
        }

        # Broadcast
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            "dashboards",
            {
                "type": "send_update",
                "data": payload,
            },
        )
        # Send to sensor-specific group (for detail pages)
        async_to_sync(channel_layer.group_send)(
            f"sensor_{sensor_id}",
            {"type": "send_sensor_update", "data": payload,},
        )
        return JsonResponse({"status": "ok"})

    except Exception as e:
        print("Error in sensor_data:", str(e))
        return JsonResponse({"error": str(e)}, status=400)

def sensor_history(request, sensor_id):
    sensor = get_object_or_404(Sensor, id=sensor_id)
    readings = sensor.readings.order_by("-timestamp")[:200]  # last 200 points
    data = [{"timestamp": r.timestamp.isoformat(), "value": r.value} for r in readings]
    return JsonResponse(data, safe=False)

@csrf_exempt
@require_POST
def update_sensor_settings(request, sensor_id):
    sensor = get_object_or_404(Sensor, id=sensor_id)
    data = json.loads(request.body)

    if "undercurrent_threshold" in data:
        sensor.undercurrent_threshold = data["undercurrent_threshold"]
    if "overcurrent_threshold" in data:
        sensor.overcurrent_threshold = data["overcurrent_threshold"]
    if "buzzer_enabled" in data:
        sensor.buzzer_enabled = data["buzzer_enabled"]

    sensor.save()
    return JsonResponse({"status": "ok", "sensor": {
        "id": sensor.id,
        "undercurrent_threshold": sensor.undercurrent_threshold,
        "overcurrent_threshold": sensor.overcurrent_threshold,
        "buzzer_enabled": sensor.buzzer_enabled
    }})
