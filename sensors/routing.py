# dj_synergy_project/sensors/routing.py

from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r"^ws/dashboard/$", consumers.DashboardConsumer.as_asgi()),
    re_path(r"^ws/sensors/$", consumers.SensorStatusConsumer.as_asgi()),
    re_path(r"^ws/sensor/(?P<sensor_id>[^/]+)/$", consumers.SensorDetailConsumer.as_asgi()),

    ## Dashboard WebSocket (both /ws/dashboard and /ws/dashboard/)
    #re_path(r"^ws/dashboard/?$", consumers.DashboardConsumer.as_asgi()),

    ## Sensor list/status WebSocket
    #re_path(r"^ws/sensors/$", consumers.SensorStatusConsumer.as_asgi()),

    ## Individual sensor WebSocket (for sensor detail page)
    #re_path(r"^ws/sensor/(?P<sensor_id>[^/]+)/$", consumers.SensorDetailConsumer.as_asgi()),
]


#from django.urls import re_path
#from . import consumers

#websocket_urlpatterns = [
#    ## Device (ESP8266 / sensors) connections
#    #re_path(r"^ws/sensor/(?P<sensor_id>\w+)/$", consumers.SensorConsumer.as_asgi()),

#    # Dashboard connections
#    re_path(r"^ws/dashboard/$", consumers.DashboardConsumer.as_asgi()),
#    re_path(r"ws/sensors/$", consumers.SensorStatusConsumer.as_asgi()),
#    re_path(r"ws/sensor/(?P<sensor_id>[^/]+)/$", consumers.SensorDetailConsumer.as_asgi()),
#]

############################ Working 3..........as in consumers..............##############
#websocket_urlpatterns = [
#    re_path(r"^ws/sensor/$", consumers.SensorConsumer.as_asgi()),
#    re_path(r"^ws/dashboard/$", consumers.DashboardConsumer.as_asgi()),
#]
##########################################################################################


#websocket_urlpatterns = [
#    re_path(r'ws/sensors/$', consumers.SensorConsumer.as_asgi()),
#]
