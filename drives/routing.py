# drives/routing.py
# drives/routing.py
from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    #re_path(r"ws/drives/plc/$", consumers.PlcLiveConsumer.as_asgi()),
    re_path(r'^ws/drives/plc/?$', consumers.PlcLiveConsumer.as_asgi()),
    #re_path(r"ws/drives/datalog/$", consumers.DataLogConsumer.as_asgi()),
    #re_path(r"ws/drives/eventlog/$", consumers.EventLogConsumer.as_asgi()),
]

