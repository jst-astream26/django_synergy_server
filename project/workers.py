#########################################################################
#####.......Didn't work properly due to while loop in plc_poll_loop.....
#########################################################################


# project/workers.py
import os
import django
import asyncio
import signal
import sys

#import os, sys
print("WORKING DIR:", os.getcwd())
print("SYS.PATH:", sys.path)

# -------------------------------
# Django setup
# -------------------------------
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project.settings")
django.setup()

from drives.poller import plc_poll_loop   # your async loop


# -------------------------------
# Graceful shutdown handler
# -------------------------------
running = True

def stop_worker(signum, frame):
    global running
    print(" STOP signal received! Stopping PLC worker...")
    running = False


signal.signal(signal.SIGTERM, stop_worker)
signal.signal(signal.SIGINT, stop_worker)


# -------------------------------
# Worker main
# -------------------------------
async def main():
    print(" PLC Background Worker started")

    while running:
        try:
            await plc_poll_loop()
        except Exception as e:
            print("Poller error:", e)

        await asyncio.sleep(0.1)

    print(" Worker stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print(" Interrupted by user")
        sys.exit(0)
