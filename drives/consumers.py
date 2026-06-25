# drives/consumers.py
#asgi.py → routing.py → consumers.py → utils.py → models
#from __future__ import annotations
import json
import ctypes
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from asgiref.sync import sync_to_async
from django.utils import timezone
from django.db import transaction
import httpx

# add these imports near the top of consumers.py
import threading
import multiprocessing
from multiprocessing import Process, Queue
import traceback

from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async

#from drives.poller import plc_poll_loop

#from .utils import map_plc_tags_with_lookup
##from core.models import PlcDevice, PlcTag, TagReading

#from core.utils.sensor_push import push_sensor_value

### ============================================================
###                   WEBSOCKET CONSUMER (REFACTORED)
### ============================================================

WS_GROUP = "plc_updates"

class PlcLiveConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        """When client connects, only join group and accept."""
        await self.accept()
        print("[WS] Client connected")

        await self.channel_layer.group_add(WS_GROUP, self.channel_name)
        ## Start your PLC poller
        #loop = asyncio.get_event_loop()
        #loop.create_task(plc_poll_loop())    # This runs FOREVER in background

    async def disconnect(self, close_code):
        """Leave the group on disconnect."""
        print("[WS] Client disconnected")
        await self.channel_layer.group_discard(WS_GROUP, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        """Handle CHAT only. No PLC commands now."""
        print("[WS RAW]", text_data)

        try:
            data = json.loads(text_data)

            # CHAT support
            if "chat" in data:
                await self.channel_layer.group_send(
                    WS_GROUP,
                    {
                        "type": "chat_event",
                        "user": data.get("user", "User"),
                        "chat": data["chat"],
                    }
                )
                return

            # “fetch_now” is now DISABLED (poller handles it globally)
            if "command" in data:
                await self.send(json.dumps({
                    "error": "Manual PLC fetch disabled — background poller is active."
                }))
                return

        except Exception as e:
            await self.send(json.dumps({"error": str(e)}))

    # ---------------------------------------------------------
    # GROUP HANDLERS
    # ---------------------------------------------------------

    async def chat_event(self, event):
        await self.send(text_data=json.dumps({
            "chat": event["chat"],
            "user": event["user"]
        }))

    #async def mod_message(self, event):
    #    """Receiver for PLC updates pushed from background poller."""
    #    await self.send(text_data=json.dumps({
    #        "message": event["message"]
    #    }))

    async def mod_message(self, event):
        await self.send(text_data=json.dumps({
            "type": "mod_message",   # 👈 ADD THIS
            "payload": event["message"]
        }))

    async def broadcast(self, event):
        await self.send(text_data=json.dumps({
            "type": "sensor",   # 👈 ADD THIS
            "payload": event["data"]
        }))
