from django.core.management.base import BaseCommand
from drives.poller import start_plc_poller
import time

class Command(BaseCommand):
    help = "Run PLC polling service"

    def handle(self, *args, **options):
        self.stdout.write("Starting PLC Poller service...")
        start_plc_poller()

        # Keep process alive
        while True:
            time.sleep(10)


##from django.core.management.base import BaseCommand
##import asyncio
##from drives.poller_worker import main

##class Command(BaseCommand):
##    help = "Runs background PLC polling worker"

##    def handle(self, *args, **kwargs):
##        asyncio.run(main())
