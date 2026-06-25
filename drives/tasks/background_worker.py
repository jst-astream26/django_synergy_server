
import asyncio
from channels.layers import get_channel_layer
from drives.poller import poll_all_plcs_sync   # your sync poller

async def background_poller():
    channel_layer = get_channel_layer()
    print("[POLL-WORKER] Background PLC poller started")

    loop = asyncio.get_event_loop()

    while True:
        try:
            # run sync PLC polling using thread
            data = await loop.run_in_executor(None, poll_all_plcs_sync)

            # send to websocket group
            await channel_layer.group_send(
                "plc_updates",
                {
                    "type": "mod_message",
                    "message": data
                }
            )

        except Exception as e:
            print("[POLL-WORKER] ERROR:", e)

        await asyncio.sleep(10)
