"""
ASGI config for project project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.1/howto/deployment/asgi/
"""

import os
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from django.core.asgi import get_asgi_application

# Import all app websocket patterns directly
from drives.routing import websocket_urlpatterns as drives_ws
from sensors.routing import websocket_urlpatterns as sensors_ws

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')

# Combine them directly here
application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": AuthMiddlewareStack(
        URLRouter(
            drives_ws + sensors_ws  # Add more app routes as needed
        )
    ),
})


#### project/asgi.py
###import os
###import django
###import asyncio
###from django.core.asgi import get_asgi_application
###from channels.routing import ProtocolTypeRouter, URLRouter
###from channels.auth import AuthMiddlewareStack

###from starlette.applications import Starlette

###os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project.settings")
###django.setup()

#### Import after django.setup
###from drives.routing import websocket_urlpatterns as drives_ws
###from sensors.routing import websocket_urlpatterns as sensors_ws
###from drives.poller import plc_poll_loop


#### ---------------------------------------------------
#### LIFESPAN USING STARLETTE (modern correct method)
#### ---------------------------------------------------
###async def lifespan(app):
###    print("ASGI lifespan starting…")

###    # Start background PLC poller
###    asyncio.create_task(plc_poll_loop())
###    print("PLC Background Poller started")

###    yield  # <-- required for startup/shutdown

###    print("ASGI lifespan shutting down…")


###lifespan_app = Starlette(lifespan=lifespan)


#### ---------------------------------------------------
#### ASGI APPLICATION
#### ---------------------------------------------------
###application = ProtocolTypeRouter({
###    "lifespan": lifespan_app,

###    "http": get_asgi_application(),

###    "websocket": AuthMiddlewareStack(
###        URLRouter(drives_ws + sensors_ws)
###    ),
###})



## project/asgi.py
#import os
#import django
#import asyncio
#from django.core.asgi import get_asgi_application
#from channels.routing import ProtocolTypeRouter, URLRouter
#from channels.auth import AuthMiddlewareStack

#from starlette.applications import Starlette

#os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project.settings")
#django.setup()

## Import after django.setup
#from drives.routing import websocket_urlpatterns as drives_ws
#from sensors.routing import websocket_urlpatterns as sensors_ws
#from drives.poller import plc_poll_loop


## ---------------------------------------------------
## LIFESPAN USING STARLETTE (modern correct method)
## ---------------------------------------------------
#async def lifespan(app):
#    print("ASGI lifespan starting…")

#    # Start background PLC poller
#    asyncio.create_task(plc_poll_loop())
#    print("PLC Background Poller started")

#    yield  # <-- required for startup/shutdown

#    print("ASGI lifespan shutting down…")


#lifespan_app = Starlette(lifespan=lifespan)


## ---------------------------------------------------
## ASGI APPLICATION
## ---------------------------------------------------
#application = ProtocolTypeRouter({
#    "lifespan": lifespan_app,

#    "http": get_asgi_application(),

#    "websocket": AuthMiddlewareStack(
#        URLRouter(drives_ws + sensors_ws)
#    ),
#})



#import os
#import asyncio
#from django.core.asgi import get_asgi_application
#from channels.routing import ProtocolTypeRouter, URLRouter
#from channels.auth import AuthMiddlewareStack
##from core.routing import websocket_urlpatterns

## Import all app websocket patterns directly
#from drives.routing import websocket_urlpatterns as drives_ws
#from sensors.routing import websocket_urlpatterns as sensors_ws

## import AFTER Django initializes
#os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project.settings")
#django_asgi_app = get_asgi_application()

## Import your background task from drives/
#from drives.poller import plc_poll_loop

##async def lifespan(scope, receive, send):

##    if scope["type"] == "lifespan":
##        await send({"type": "lifespan.startup"})

##        # Start your PLC poller
##        loop = asyncio.get_event_loop()
##        loop.create_task(plc_poll_loop())    # This runs FOREVER in background

##        await send({"type": "lifespan.startup.complete"})

##        # Keep waiting for shutdown
##        while True:
##            message = await receive()
##            if message["type"] == "lifespan.shutdown":
##                await send({"type": "lifespan.shutdown.complete"})
##                return


#application = ProtocolTypeRouter({
#    #"http": get_asgi_application(),
#    "http": django_asgi_app,  
    
#    "websocket": AuthMiddlewareStack(
#        #URLRouter(
#        #    drives_ws + sensors_ws  # Add more app routes as needed
#        #)
#        URLRouter([
#            *drives_ws,
#            *sensors_ws,
#        ])
#    ),

#    #"lifespan": lifespan,
#})
