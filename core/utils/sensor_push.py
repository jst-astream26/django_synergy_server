import json
import requests
from django.conf import settings
from django.urls import reverse

########.........This code uses http loopback to django, it slows project, hence not used. Now push_to_ws() in sensors.views is used in plc_polling.py in its place.....#####

def push_sensor_value(sensor_id, payload: dict):
    """
    POST sensor reading to the existing uniform endpoint.
    """
    #url = f"{settings.SENSOR_API_BASE_URL}/api/sensor/{sensor_id}/data/"
    print("[CORE UTILS]: Data received", payload)

    url = settings.SENSOR_API_BASE_URL + reverse("sensors:sensor_data", args=[sensor_id])

    try:
        print("[CORE UTILS]: Posting data to sensor",sensor_id)
        requests.post(url, json=payload, timeout=1.0)
    except Exception as e:
        print("Failed to POST sensor data:", e)

