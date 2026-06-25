# sensors/consumers.py
#from __future__ import annotations
import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
#from core.models import Sensor, SensorReading, DashboardSlot
from django.db.models import Avg
from django.utils import timezone
from datetime import timedelta
from asgiref.sync import sync_to_async
from django.conf import settings

from collections import defaultdict, deque
from typing import List, Dict, Any

from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

import asyncio
import datetime

from datetime import timedelta
from collections import defaultdict
from django.db.models import Avg, Case, When, F, FloatField

from collections import deque

import math

import logging
logger = logging.getLogger(__name__)

def clean_value(val):
    if val is None:
        return None
    if isinstance(val, float) and math.isnan(val):
        return None
    return float(val)

#from django.apps import apps

#Sensor = apps.get_model("core", "Sensor")
#SensorReading = apps.get_model("core", "SensorReading")
#DashboardSlot = apps.get_model("core", "DashboardSlot")

# sensors/consumers.py
class SensorConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        from core.models import Sensor, SensorReading, DashboardSlot
        await self.channel_layer.group_add("sensor_updates", self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard("sensor_updates", self.channel_name)

    async def send_sensor_update(self, event):
        await self.send_json(event["data"])

def broadcast_sensor_update(sensor_id):
    #"""
    #Sends updated sensor data (value + type + timestamp)
    #to all WebSocket clients in the 'sensor_updates' group.
    #"""
    from core.models import Sensor, SensorReading, DashboardSlot
    layer = get_channel_layer()

    try:
        sensor = Sensor.objects.get(sensor_id=sensor_id)
        latest_reading = SensorReading.objects.filter(sensor=sensor).order_by('-timestamp').first()

        if not latest_reading:
            return

        if sensor.sensor_type == "single_phase":
            value = getattr(latest_reading, "current_value", None)
        elif sensor.sensor_type == "temperature":
            value = getattr(latest_reading, "temperature", None)
        elif sensor.sensor_type == "three_phase":
            value = getattr(latest_reading, "current_r", None)
        elif sensor.sensor_type == "single_value":
            value = getattr(latest_reading, "single_value", None)
        #else:
        #    value = getattr(latest_reading, "value", None)

        if value is None:
            return

        status = getattr(sensor, "last_status", None)

        payload = {
            "sensor_id": sensor.sensor_id,
            "sensor_type": sensor.sensor_type,
            "status": status,
            "value": value,
            "timestamp": latest_reading.timestamp.strftime("%H:%M:%S"),
        }

        async_to_sync(layer.group_send)(
            "sensor_updates",
            {"type": "send_sensor_update", "data": payload},
        )

        print(f" Broadcasted update for {sensor.sensor_id}: {value}")

    except Exception as e:
        print(f"[Broadcast Error] {e}")


class SensorStatusConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        from core.models import Sensor, SensorReading, DashboardSlot
        await self.channel_layer.group_add("sensor_updates", self.channel_name)
        await self.accept()

        # 🟢 Fetch statuses asynchronously
        sensors = await self.get_all_sensor_statuses()
        await self.send_json({
            "type": "initial_status",
            "data": sensors
        })

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard("sensor_updates", self.channel_name)

    async def send_sensor_update(self, event):
        await self.send_json(event)

    @database_sync_to_async
    def get_all_sensor_statuses(self):
        #"""
        #Run ORM queries in a thread-safe way for async context.
        #"""
        from core.models import Sensor, SensorReading, DashboardSlot
        sensors_data = []
        sensors = Sensor.objects.all()

        for s in sensors:
            latest_reading = SensorReading.objects.filter(sensor=s).order_by('-timestamp').first()
            value = None
            if latest_reading:
                if s.sensor_type == "three_phase":
                    value = getattr(latest_reading, "current_r", None)
                elif s.sensor_type == "single_phase":
                    value = getattr(latest_reading, "current_value", None)
                elif s.sensor_type == "temperature":
                    value = getattr(latest_reading, "temperature", None)
                elif s.sensor_type == "single_value":
                    value = getattr(latest_reading, "single_value", None)

            sensors_data.append({
                "sensor_id": s.sensor_id,
                "status": s.last_status or "normal",
                "sensor_type": s.sensor_type,
                "value": value,
            })

            #print(f"Sensors status data")
            #print(sensors_data)
        return sensors_data

# -------------------------
# Moving-average helpers
# -------------------------
def sma_list(values: List[float], window: int) -> List[float]:
    """Simple moving average - returns list aligned with input (None for missing)."""
    out = []
    q = deque()
    s = 0.0
    for i, v in enumerate(values):
        if v is None:
            out.append(None)
            continue
        q.append(v)
        s += v
        if len(q) > window:
            s -= q.popleft()
        if len(q) == 0:
            out.append(None)
        else:
            out.append(round(s / len(q), 4))
    return out


def ema_list(values: List[float], span: int) -> List[float]:
    """Exponential moving average - returns list aligned with input (None for missing)."""
    out = []
    alpha = 2 / (span + 1)
    prev = None
    for v in values:
        if v is None:
            out.append(None)
            continue
        if prev is None:
            prev = v  # initialize EMA with first available value
        else:
            prev = alpha * v + (1 - alpha) * prev
        out.append(round(prev, 4))
    return out


def dma_list(values: List[float], window: int) -> List[float]:
    """
    Double moving average: compute SMA(window) then SMA(2) of that result (mimics pandas rolling(...).mean().rolling(2).mean()).
    Returns list aligned with input.
    """
    first = sma_list(values, window)
    # second stage: simple SMA with window=2 but treat None specially
    out = []
    q = deque()
    s = 0.0
    count = 0
    for x in first:
        if x is None:
            out.append(None)
            continue
        q.append(x)
        s += x
        count += 1
        if len(q) > 2:
            s -= q.popleft()
            count -= 1
        if count == 0:
            out.append(None)
        else:
            out.append(round(s / count, 4))
    return out


def compute_mas_for_keys(readings: List[Dict[str, Any]], keys: List[str], sma_win=50, ema_span=20, dma_win=100):
    """
    readings: list of dicts each with 'values' => {key: float, ...}, ordered oldest -> newest
    keys: list of value keys to compute for
    Returns dicts: sma_map[key] -> list aligned with readings, etc.
    """
    # build per-key value lists (None where missing)
    per_key_vals = {k: [] for k in keys}
    for r in readings:
        vals = r.get("values", {})
        for k in keys:
            v = vals.get(k)
            # coerce to float if possible else None
            try:
                per_key_vals[k].append(float(v) if v is not None else None)
            except Exception:
                per_key_vals[k].append(None)

    sma_map = {}
    ema_map = {}
    dma_map = {}
    for k in keys:
        vals = per_key_vals[k]
        sma_map[k] = sma_list(vals, sma_win)
        ema_map[k] = ema_list(vals, ema_span)
        dma_map[k] = dma_list(vals, dma_win)

    return sma_map, ema_map, dma_map


# -------------------------
# Normalization helper
# -------------------------
def normalize_values_by_type(sensor_type: str, reading: "SensorReading") -> Dict[str, Any]:
    #"""
    #Given a SensorReading instance, return a dict mapping field names to numeric values,
    #depending on sensor_type.
    #"""
    from core.models import Sensor, SensorReading, DashboardSlot
    if sensor_type == "three_phase":
        return {
            "current_r": reading.current_r,
            "current_y": reading.current_y,
            "current_b": reading.current_b,
            "voltage_r": reading.voltage_r,
            "voltage_y": reading.voltage_y,
            "voltage_b": reading.voltage_b,
        }
    elif sensor_type == "single_phase":
        return {
            "current_value": reading.current_value,
            "voltage": reading.voltage,
        }
    elif sensor_type == "temperature":
        return {
            "temperature": reading.temperature,
        }
    elif sensor_type == "single_value":
        return {
            "value": reading.single_value,
        }
    else:
        # fallback: try to return anything meaningful
        d = {}
        # include any known fields if present
        for field in ("current_value", "voltage", "current_r", "current_y", "current_b",
                      "voltage_r", "voltage_y", "voltage_b", "temperature", "single_value"):
            d[field] = getattr(reading, field, None)
        return d


# -------------------------
# SensorDetailConsumer
# -------------------------
class SensorDetailConsumer(AsyncWebsocketConsumer):
    #"""
    #Sends:
    #  - metadata (one-time): sensor image, description, thresholds...
    #  - history: readings[] where each reading includes 'values' dict and per-key sma/ema/dma aligned lists
    #  - update: when new reading arrives (consumed from group_send), includes values and current sma/ema/dma for latest point
    #"""

    async def connect(self):
        from core.models import Sensor, SensorReading, DashboardSlot
        self.sensor_id = self.scope["url_route"]["kwargs"]["sensor_id"]
        self.group_name = f"sensor_{self.sensor_id}"

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        # fetch sensor object (async)
        try:
            self.sensor = await self.get_sensor()
        except Sensor.DoesNotExist:
            await self.close()
            return

        # send metadata and history
        await self.send_metadata()
        await self.send_history()

        ##navigation bar & clock
        #self.keep_running = True
        #self.time_task = self.channel_layer.loop.create_task(self.send_time_updates())

    async def disconnect(self, close_code):
        #self.keep_running = False
        self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def send_time_updates(self):
        while self.keep_running:
            now = datetime.now().strftime("%H:%M:%S")
            await self.send(text_data=json.dumps({
                "type": "server_time",
                "data": {"time": now}
            }))
            await sleep(1)
            
    # ---------------- metadata ----------------
    async def send_metadata(self):
        from core.models import Sensor, SensorReading, DashboardSlot
        # build image URL safely (don't call settings synchronously here)
        img_url = None
        if self.sensor.image:
            # Use the storage URL (image.url accesses storage backend; doing inside sync_to_async is safer,
            # but it is acceptable to access .name & prepend MEDIA_URL)
            img_url = await self.get_image_url()

        payload = {
            "type": "metadata",
            "data": {
                "sensor_id": self.sensor.sensor_id,
                "sensor_type": self.sensor.sensor_type,
                "description": self.sensor.description,
                "location": self.sensor.location,
                "image": img_url,
                "characteristics": [
                    self.sensor.characteristic1,
                    self.sensor.characteristic2,
                    self.sensor.characteristic3,
                    self.sensor.characteristic4,
                ],
                "thresholds": {
                    "under": self.sensor.undercurrent_threshold,
                    "over": self.sensor.overcurrent_threshold,
                },
                "panel_height": self.sensor.panel_height,
            },
        }
        await self.send(text_data=json.dumps(payload))

    async def send_history(self):
        from core.models import Sensor, SensorReading, DashboardSlot

        readings = await self.get_recent_readings()
        avg = await self.get_avg_value()

        ## -----------------------------------
        ## STEP 1: BUILD STRUCTURED INPUT
        ## -----------------------------------
        #structured = []
        #keys = []
        ##structured_raw = []

        ##print("[SENSOR DETAILS]: sensor_type:", self.sensor.sensor_type)

        #for r in readings:
        #    vals = normalize_values(self.sensor.sensor_type, r)

        #    # Convert list → dict format expected by compute_mas_for_keys
        #    # For single_value → only one key
        #    if self.sensor.sensor_type == "single_value":
        #        values_dict = {"v": vals[0] if vals else None}
        #        keys = ["v"]
        #    else:
        #        # Example for multi-value sensors
        #        values_dict = {f"v{i}": v for i, v in enumerate(vals)}
        #        keys = list(values_dict.keys())

        #    structured.append({
        #        "values": values_dict
        #    })

        ##print("[SENSOR DETAILS]: structured values dict:", structured)

        # -----------------------------------
        # STEP 0: DEFINE KEYS SAFELY
        # -----------------------------------
        if self.sensor.sensor_type == "single_value":
            keys = ["v"]   ##### "v" is Just a string key label
        else:
            # fallback: assume max possible bands (safe default)
            keys = []

        # -----------------------------------
        # STEP 1: BUILD STRUCTURED INPUT
        # -----------------------------------
        structured = []

        for r in readings:
            vals = normalize_values(self.sensor.sensor_type, r)

            if self.sensor.sensor_type == "single_value":
                values_dict = {"v": vals[0] if vals else None}
            else:
                values_dict = {f"v{i}": v for i, v in enumerate(vals)}
        
                # ✅ define keys dynamically only once
                if not keys:
                    keys = list(values_dict.keys())

            structured.append({
                "values": values_dict
            })

        # -----------------------------------
        # EDGE CASE: NO READINGS
        # -----------------------------------
        if not structured:
            # avoid crash + send empty payload
            await self.send(text_data=json.dumps({
                "type": "history",
                "data": {
                    "sensor_type": self.sensor.sensor_type,
                    "thresholds": {
                        "under": self.sensor.undercurrent_threshold,
                        "over": self.sensor.overcurrent_threshold,
                        "avg": avg or 0.0,
                    },
                    "readings": []
                }
            }))
            return

        # -----------------------------------
        # STEP 2: COMPUTE MAS
        # -----------------------------------
        sma_map, ema_map, dma_map = compute_mas_for_keys(
            structured,
            keys
        )

        
        # -----------------------------------
        # STEP 2: COMPUTE MAS
        # -----------------------------------
        sma_map, ema_map, dma_map = compute_mas_for_keys(
            structured,
            keys
        )

        # -----------------------------------
        # STEP 3: BUILD PAYLOAD
        # -----------------------------------
        payload = {
            "type": "history",
            "data": {
                "sensor_type": self.sensor.sensor_type,
                "thresholds": {
                    "under": self.sensor.undercurrent_threshold,
                    "over": self.sensor.overcurrent_threshold,
                    "avg": avg or 0.0,
                },
                "readings": []
            },
        }

        for i, r in enumerate(readings):
            vals = normalize_values(self.sensor.sensor_type, r)

            # extract MA values
            if self.sensor.sensor_type == "single_value":
                sma50 = sma_map["v"][i]
                ema20 = ema_map["v"][i]
                dma100 = dma_map["v"][i]
            else:
                # multi-value case → send dict
                sma50 = {k: sma_map[k][i] for k in keys}
                ema20 = {k: ema_map[k][i] for k in keys}
                dma100 = {k: dma_map[k][i] for k in keys}

            payload["data"]["readings"].append({
                "timestamp": r.timestamp.isoformat(),
                #"values": [
                #    0.0 if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)
                #    for v in vals
                #],
                "values": [
                    None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)
                    for v in vals
                ],
                "sma50": clean_value(sma50),
                "ema20": clean_value(ema20),
                "dma100": clean_value(dma100),
            })

        from collections import deque

        self._ma_state = {}

        if self.sensor.sensor_type == "single_value":

            last_ema = ema_map["v"][-1] if ema_map["v"] else None

            self._ma_state["v"] = {
                "queue": deque(maxlen=100),
                "sum": 0.0,
                "ema": last_ema
            }

            # reuse computed values
            all_vals = [
                normalize_values(self.sensor.sensor_type, r)[0]
                for r in readings
            ]

            for v in all_vals:
                if v is None:
                    continue

                state = self._ma_state["v"]

                if len(state["queue"]) == state["queue"].maxlen:
                    removed = state["queue"][0]
                    state["sum"] -= removed

                state["queue"].append(v)
                state["sum"] += v

        await self.send(text_data=json.dumps(payload))

    async def send_sensor_update(self, event):
        #values = event["values"]
        #timestamp = event.get("timestamp", timezone.now().isoformat())

        data = event.get("data", {})
        values = data.get("values")
        timestamp = data.get("timestamp", timezone.now().isoformat())

        vals = normalize_values(self.sensor.sensor_type, values)

        # ----------------------------
        # INIT SAFE GUARD
        # ----------------------------
        if not hasattr(self, "_ma_state"):
            self._ma_state = {}

        # ----------------------------
        # SINGLE VALUE CASE
        # ----------------------------
        if self.sensor.sensor_type == "single_value":
            v = vals[0] if vals else None

            if "v" not in self._ma_state:
                self._ma_state["v"] = {
                    "queue": deque(maxlen=100),
                    "sum": 0.0,
                    "ema": None
                }

            state = self._ma_state["v"]

            sma50 = None
            ema20 = None
            dma100 = None

            if v is not None:
                # ---- QUEUE UPDATE ----
                if len(state["queue"]) == state["queue"].maxlen:
                    removed = state["queue"][0]
                    state["sum"] -= removed

                state["queue"].append(v)
                state["sum"] += v

                # ---- SMA ----
                if len(state["queue"]) > 0:
                    sma50 = state["sum"] / min(len(state["queue"]), 50)

                # ---- EMA ----
                alpha = 2 / (20 + 1)
                if state["ema"] is None:
                    state["ema"] = v
                else:
                    state["ema"] = alpha * v + (1 - alpha) * state["ema"]

                ema20 = state["ema"]

                # ---- DMA (SMA of SMA) ----
                if len(state["queue"]) >= 2:
                    last_vals = list(state["queue"])[-2:]
                    dma100 = sum(last_vals) / 2

        else:
            # fallback for multi-value sensors (optional later)
            sma50 = ema20 = dma100 = None

        # ----------------------------
        # BUILD PAYLOAD
        # ----------------------------
        #payload = {
        #    "type": "update",
        #    "data": {
        #        "sensor_type": self.sensor.sensor_type,
        #        "values": [
        #            None if v is None else float(v)
        #            for v in vals
        #        ],
        #        "timestamp": timestamp,
        #        "sma50": clean_value(sma50),
        #        "ema20": clean_value(ema20),
        #        "dma100": clean_value(dma100),
        #        "thresholds": {
        #            "under": self.sensor.undercurrent_threshold,
        #            "over": self.sensor.overcurrent_threshold,
        #        },
        #    },
        #}
        payload = {
            "type": "update",
            "data": {
                "reading": {   # 👈 match history item
                    "timestamp": timestamp,
                    "values": [
                        None if v is None else float(v)
                        for v in vals
                    ],
                    "sma50": clean_value(sma50),
                    "ema20": clean_value(ema20),
                    "dma100": clean_value(dma100),
                },
                "thresholds": {
                    "under": self.sensor.undercurrent_threshold,
                    "over": self.sensor.overcurrent_threshold,
                },
            },
        }

        await self.send(text_data=json.dumps(payload))


    #async def send_sensor_update(self, event):
    #    from core.models import Sensor, SensorReading, DashboardSlot
    #    values = event["values"]
    #    timestamp = event.get("timestamp", timezone.now().isoformat())
    #    #date = event.get("timestamp", timezone.now().strftime("%d-%b-%Y"))

    #    # get latest reading to include moving averages
    #    latest = await self.get_latest_reading()

    #    payload = {
    #        "type": "update",
    #        "data": {
    #            "sensor_type": self.sensor.sensor_type,
    #            "values": normalize_values(self.sensor.sensor_type, values),
    #            "timestamp": timestamp,
    #            "date": date,
    #            #"sma50": latest.sma_50 if latest else None,
    #            #"ema20": latest.ema_20 if latest else None,
    #            #"dma100": latest.dma_100 if latest else None,
    #            "thresholds": {
    #                "under": self.sensor.undercurrent_threshold,
    #                "over": self.sensor.overcurrent_threshold,
    #            },
    #        },
    #    }
    #    await self.send(text_data=json.dumps(payload))

    # --- DB Helpers ---
    @database_sync_to_async
    def get_latest_reading(self):
        from core.models import Sensor, SensorReading, DashboardSlot
        return SensorReading.objects.filter(sensor=self.sensor).order_by("-timestamp").first()

    # ---------------- group event handler for single reading update ----------------
    async def sensor_update(self, event):
        #"""
        #Handler name used by group_send from SensorConsumer or views.
        #Expect event['data'] to contain at least:
        #  { "timestamp": "...", "values": { key: val, ... } }
        #We'll compute the latest moving averages by re-querying last N readings.
        #"""
        from core.models import Sensor, SensorReading, DashboardSlot
        data = event.get("data", {})
        #values = data.get("values") or {}
        timestamp = data.get("timestamp") or timezone.now().isoformat()

        #print(f"Data received in SensorDetailConsumer: sensor_update")
        #print(data)

        ######..........Corrected code.........#################
        sensor_id = data.get("sensor_id")
        sensor_type = data.get("sensor_type")
        
        if not sensor_type and sensor_id:
            try:
                sensor = await database_sync_to_async(Sensor.objects.get)(sensor_id=sensor_id)
                sensor_type = sensor.sensor_type
            except Sensor.DoesNotExist:
                sensor_type = "unknown"
        else:
            sensor = await database_sync_to_async(Sensor.objects.get)(sensor_id=sensor_id)

        latest_reading =await get_SensorReading_payload(sensor) #######SensorReading.objects.filter(sensor=sensor).order_by('-timestamp').first()

        if not latest_reading:
            return

        if sensor.sensor_type == "single_phase":
            value = {  "current_value": getattr(latest_reading, "current_value", None),
                     "voltage": getattr(latest_reading, "voltage", None), }
            key_value = {  "current_value": getattr(latest_reading, "current_value", None),}
        elif sensor.sensor_type == "temperature":
            value = {  "temperature": getattr(latest_reading, "temperature", None), }
            key_value = value
        elif sensor.sensor_type == "three_phase":
            value = { "current_r": getattr(latest_reading, "current_r", None),
                     "current_y": getattr(latest_reading, "current_y", None),
                     "current_b": getattr(latest_reading, "current_b", None),
                     "voltage_r": getattr(latest_reading, "voltage_r", None),
                     "voltage_y": getattr(latest_reading, "voltage_y", None),
                     "voltage_b": getattr(latest_reading, "voltage_b", None),}
            key_value = {  "current_r": getattr(latest_reading, "current_r", None),}
        elif sensor.sensor_type == "single_value":
            value = {  "single_value": getattr(latest_reading, "single_value", None), }
            key_value = value
         ######..........Corrected code.........#################

        # append to DB was likely already done by sensor writer; recalc last N by querying DB
        readings_qs = await self.get_recent_readings(limit=2000)

        # build normalized dicts as in send_history
        normalized = []
        for r in readings_qs:
            normalized.append({
                "timestamp": r.timestamp.isoformat(),
                "values": normalize_values_by_type(self.sensor.sensor_type, r),
            })

        # recompute keys and mas
        keys =list(normalized[0]["values"].keys()) if normalized else list(key_value.keys())
        sma_map, ema_map, dma_map = compute_mas_for_keys(normalized, keys, sma_win=50, ema_span=20, dma_win=100)

        # grab last entry's mas (if exists)
        latest_idx = len(normalized) - 1
        mas_latest = {}
        if latest_idx >= 0:
            for k in keys:                
                mas_latest[k] = {
                    "sma_50": sma_map.get(k, [None])[latest_idx] if latest_idx < len(sma_map.get(k, [])) else None,
                    "ema_20": ema_map.get(k, [None])[latest_idx] if latest_idx < len(ema_map.get(k, [])) else None,
                    "dma_100": dma_map.get(k, [None])[latest_idx] if latest_idx < len(dma_map.get(k, [])) else None,
                }

        # compute average for payload (server-side)
        avg_value = await self.get_avg_value()

        payload = {
            "type": "update",
            "data": {
                "sensor_type": self.sensor.sensor_type,
                "values": value,
                "timestamp": timestamp,
                "mas": mas_latest,
                "thresholds": {
                    "under": self.sensor.undercurrent_threshold,
                    "over": self.sensor.overcurrent_threshold,
                    "avg": avg_value or 0.0,
                },
            },
        }
        #print("payload sent to sensordetail_page")
        #print(payload)
        await self.send(text_data=json.dumps(payload))

    # ---------------- DB helpers (async-safe) ----------------
    @database_sync_to_async
    def get_sensor(self) -> "Sensor":
        from core.models import Sensor
        #return Sensor.objects.get(pk=self.sensor_id)
        return Sensor.objects.get(sensor_id=self.sensor_id)
    #def get_sensor(self) -> Sensor:
    #    return Sensor.objects.get(sensor_id=self.sensor_id)

    @database_sync_to_async
    def get_image_url(self) -> str:
        """
        Return image URL or None. Accessing storage url is sync.
        """
        from core.models import Sensor, SensorReading, DashboardSlot
        if not self.sensor.image:
            return None
        # prefer .url if storage backend supports it
        try:
            return self.sensor.image.url
        except Exception:
            # fallback to name + MEDIA_URL (avoid importing settings here synchronously)
            return getattr(self.sensor.image, "name", None)

    @database_sync_to_async
    #def get_recent_readings(self, limit: int = 100) -> List[SensorReading]:
    #def get_recent_readings(self, limit: int = 100) -> List["SensorReading"]:
    def get_recent_readings(self, limit: int = 500):
        #"""
        #Return list of SensorReading instances ordered oldest -> newest
        #"""
        from core.models import Sensor, SensorReading, DashboardSlot
        qs = SensorReading.objects.filter(sensor__sensor_id=self.sensor_id).order_by("-timestamp")[:limit]
        #print("[SENSOR DETAILS]: for sensor id:", self.sensor_id)
        #print("[SENSOR DETAILS]: recent readings:", qs)

        lst = list(qs)
        #lst.reverse()
        return lst

    @database_sync_to_async
    def get_avg_value(self):
        from core.models import Sensor, SensorReading, DashboardSlot
        qs = SensorReading.objects.filter(sensor__sensor_id=self.sensor_id)
        stype = self.sensor.sensor_type
        if stype == "temperature":
            return qs.aggregate(avg=Avg("temperature"))["avg"]
        elif stype == "single_phase":
            return qs.aggregate(avg=Avg("current_value"))["avg"]
        elif stype == "three_phase":
            # average of R+Y+B currents (if present) over entries: compute average of current_r only as representative
            return qs.aggregate(avg=Avg("current_r"))["avg"]
        elif stype == "single_value":
            #print("[SENSOR_DETAILS]: Avg value of sensor:",self.sensor_id )
            #print("[SENSOR_DETAILS]:", qs.aggregate(avg=Avg("single_value"))["avg"])
            return qs.aggregate(avg=Avg("single_value"))["avg"]
        return None


##def normalize_values(sensor_type, r: "SensorReading"):
#def normalize_values(sensor_type, r):
#    """Return ordered list of values from a SensorReading."""
#    from core.models import Sensor, SensorReading, DashboardSlot
#    if sensor_type == "temperature":
#        return [r.temperature]
#    elif sensor_type == "single_phase":
#        return [r.current_value, r.voltage]
#    elif sensor_type == "three_phase":
#        return [
#            r.current_r, r.current_y, r.current_b,
#            r.voltage_r, r.voltage_y, r.voltage_b,
#        ]
#    elif sensor_type == "single_value":
#        return [r.single_value]
#    return []

##improvised for different value type
def normalize_values(sensor_type, r):
    from core.models import Sensor, SensorReading, DashboardSlot

    if r is None:
        return []

    # ----------------------------
    # 🔥 CASE 1: RAW VALUE (int/float)
    # ----------------------------
    if isinstance(r, (int, float)):
        return [r]

    # ----------------------------
    # 🔥 CASE 2: LIST (future safe)
    # ----------------------------
    if isinstance(r, (list, tuple)):
        return list(r)

    # ----------------------------
    # 🔥 CASE 3: SensorReading object
    # ----------------------------
    if sensor_type == "temperature":
        return [r.temperature]

    elif sensor_type == "single_phase":
        return [r.current_value, r.voltage]

    elif sensor_type == "three_phase":
        return [
            r.current_r, r.current_y, r.current_b,
            r.voltage_r, r.voltage_y, r.voltage_b,
        ]

    elif sensor_type == "single_value":
        return [r.single_value]

    return []

# -------------------------
# Helper: convert reading timestamp into local (settings.TIME_ZONE) formatted strings
# -------------------------
def _format_local_timestamp(dt):
    """
    Return tuple (time_str, date_str) for a timezone-aware datetime `dt`
    converted to settings.TIME_ZONE.
    """
    if dt is None:
        return (None, None)
    local_dt = timezone.localtime(dt)  # convert to TIME_ZONE
    return (local_dt.strftime("%H:%M:%S"), local_dt.strftime("%d-%b-%Y"))


@database_sync_to_async
def get_SensorReading_payload(sensor):
    #"""
    #Return the latest SensorReading instance (or None).
    #Kept as sync DB call wrapped by database_sync_to_async in callers.
    #"""
    from core.models import Sensor, SensorReading, DashboardSlot
    return SensorReading.objects.filter(sensor=sensor).order_by('-timestamp').first()

#@database_sync_to_async
#def get_SensorReading_payload(sensor):
#    reading  = SensorReading.objects.filter(sensor=sensor).order_by('-timestamp').first()
#    return reading

@database_sync_to_async
def build_sensor_payload(hours=24, interval_minutes=1, offline_threshold=60):
    #"""
    #Build a continuous time-based payload for all sensors.
    #Shows real timestamps (even if some are missing).
    #"""
    from core.models import Sensor, SensorReading, DashboardSlot
    from datetime import timedelta
    from collections import defaultdict
    from django.db.models import Avg, Case, When, F, FloatField

    history = {}
    now_utc = timezone.now()
    now_local = timezone.localtime(now_utc)

    sensors = Sensor.objects.all()
    start_time_local = now_local - timedelta(hours=hours)
    start_time_utc = start_time_local.astimezone(datetime.timezone.utc)

    # Create fixed time grid (in UTC for consistent querying)
    time_grid = [
        (start_time_utc + timedelta(minutes=i))
        for i in range(0, int(hours * 60), interval_minutes)
    ]

    ##########.........Modified code.......#########
    # -------- BULK LOAD (ONLY ONE DB QUERY) --------
    all_readings = (
        SensorReading.objects
        .filter(timestamp__gte=start_time_utc)
        .select_related("sensor")
        .order_by("timestamp")
    )

    sensor_readings_map = defaultdict(list)

    for r in all_readings:
        sensor_readings_map[r.sensor_id].append(r)

    month_start_local = now_local.replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    month_start_utc = month_start_local.astimezone(datetime.timezone.utc)

    month_readings_all = (
        SensorReading.objects
        .filter(timestamp__gte=month_start_utc)
        .select_related("sensor")
        .values("sensor_id")
        .annotate(
            monthly_avg=Avg(
                Case(
                    # ---- choose correct column dynamically ----
                    When(sensor__sensor_type="single_phase",
                            then=F("current_value")),

                    When(sensor__sensor_type="temperature",
                            then=F("temperature")),

                    When(sensor__sensor_type="three_phase",
                            then=F("current_r")),

                    When(sensor__sensor_type="single_value",
                            then=F("single_value")),

                    output_field=FloatField(),
                )
            )
        )
    )

    monthly_avg_map = {
        row["sensor_id"]: round(row["monthly_avg"], 2)
        for row in month_readings_all
        if row["monthly_avg"] is not None
    }

    for sensor in sensors:

        readings = sensor_readings_map.get(sensor.sensor_id, [])

        # Map timestamps to nearest interval bucket
        value_map = {}
        for r in readings:
            bucket = r.timestamp.replace(second=0, microsecond=0)
            value_map[bucket] = r

        readings_list = []
        for t in time_grid:
            local_t = timezone.localtime(t)
            r = value_map.get(t)
            values = None
            if r:
                values = {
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

            readings_list.append({
                "timestamp": local_t.isoformat(),
                "date": local_t.strftime("%d-%b-%Y"),
                "values": values,  # can be None (no reading)
            })

        # Offline check
        is_offline = False
        #if readings.exists():
        #    most_recent = readings[-1]
        #    is_offline = (now_utc - most_recent.timestamp).total_seconds() > offline_threshold

        if readings:   # list check instead of exists()
            most_recent = readings[-1]   # last item in ordered list
            is_offline = (
                now_utc - most_recent.timestamp
            ).total_seconds() > offline_threshold

        # Monthly average
        monthly_avg = monthly_avg_map.get(sensor.sensor_id)
                    
        history[sensor.sensor_id] = {
            "sensor_id": sensor.sensor_id,
            "sensor_type": sensor.sensor_type,
            "location": sensor.location,
            "description": sensor.description,
            "image": sensor.image.url if sensor.image else None,
            "characteristics": [
                sensor.characteristic1,
                sensor.characteristic2,
                sensor.characteristic3,
                sensor.characteristic4,
            ],
            "thresholds": {
                "under": sensor.undercurrent_threshold,
                "over": sensor.overcurrent_threshold,
            },
            "panel_height": sensor.panel_height,
            "readings": readings_list,
            "is_offline": is_offline,
            "monthly_avg": monthly_avg,
        }

        #print(f"History readingslist sent:")
        #print(readings_list)
        
    return history

class DashboardConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        from core.models import Sensor, SensorReading, DashboardSlot
        await self.channel_layer.group_add("dashboards", self.channel_name)
        await self.accept()

        # Send real-time timeline data
        history = await build_sensor_payload(hours=24, interval_minutes=1, offline_threshold=60)
        await self.send(text_data=json.dumps({
            "type": "history",
            "data": history
        }))

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard("dashboards", self.channel_name)

    async def send_update(self, event):
        from core.models import Sensor, SensorReading, DashboardSlot
        data = event["data"]
        sensor_id = data.get("sensor_id")
        sensor_type = data.get("sensor_type")
        
        action = data.get("action", None)

        # 🟢 Case 1: Handle dashboard reorder updates
        if action == "order_update":
            print(f"Inside DashboardConsumer for action order_update for sensor bar change")
            # Broadcast order change to frontend dashboards
            await self.send(text_data=json.dumps({
                "type": "order_update",
                "order": data.get("order", [])
            }))
            return  # ✅ Stop here (no sensor lookup)

        # 🟢 Case 2: Normal live sensor update
        sensor_id = data.get("sensor_id")
        sensor_type = data.get("sensor_type")

        if not sensor_id:
            # safety: skip invalid update
            return

        try:
            sensor = await database_sync_to_async(Sensor.objects.get)(sensor_id=sensor_id)
        except Sensor.DoesNotExist:
            return

        #if not sensor_type and sensor_id:
        #    try:
        #        sensor = await database_sync_to_async(Sensor.objects.get)(sensor_id=sensor_id)
        #        sensor_type = sensor.sensor_type
        #    except Sensor.DoesNotExist:
        #        return
        #else:
        #    sensor = await database_sync_to_async(Sensor.objects.get)(sensor_id=sensor_id)

        latest_reading = await get_SensorReading_payload(sensor)
        if not latest_reading:
            return

        if sensor.sensor_type == "single_phase":
            values = {"current_value": latest_reading.current_value, "voltage": latest_reading.voltage}
        elif sensor.sensor_type == "temperature":
            values = {"temperature": latest_reading.temperature}
        elif sensor.sensor_type == "three_phase":
            values = {
                "current_r": latest_reading.current_r,
                "current_y": latest_reading.current_y,
                "current_b": latest_reading.current_b,
                "voltage_r": latest_reading.voltage_r,
                "voltage_y": latest_reading.voltage_y,
                "voltage_b": latest_reading.voltage_b,
            }
        elif sensor.sensor_type == "single_value":
            values = {"single_value": latest_reading.single_value}
        else:
            values = {}

        local_time = timezone.localtime(latest_reading.timestamp)
        payload = {
            "type": "update",
            "data": {
                "sensor_id": sensor.sensor_id,
                "sensor_type": sensor.sensor_type,
                "values": values,
                "timestamp": local_time.isoformat(),  # <-- full real timestamp
                "date": local_time.strftime("%d-%b-%Y"),
                "timestamp_iso": local_time.isoformat(),   # <-- helpful for JS Date()
                "is_offline": False,
            },
        }
        #print(f"Update readings sent:")
        #print(payload)
        await self.send(text_data=json.dumps(payload))

        

