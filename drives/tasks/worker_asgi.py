import os
import asyncio
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project.settings")

application = get_asgi_application()

from drives.tasks.background_worker import background_poller

async def app(scope, receive, send):
    # immediately start background poll loop when worker starts
    loop = asyncio.get_event_loop()
    loop.create_task(background_poller())

    # Worker runs forever
    while True:
        await asyncio.sleep(3600)

