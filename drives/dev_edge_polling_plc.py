# drives/dev_edge_polling_plc.py
import traceback
from datetime import datetime
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from core.models import (
    PlcDevice,
    PlcTag,
    TagReading,
    PlcSensorBridge,
    SensorReading,
)

from sensors.views import push_to_ws

from .utils import map_plc_tags_with_lookup

#def dev_polling_recv(plc_id_, recv_tags, recv_res):

#    channel_layer = get_channel_layer()

#    try:

#        print("[POLLER]: inside dev_polling_recv", plc_id_)

#        try:
#            plc = PlcDevice.objects.get(plc_id=plc_id_)
#        except PlcDevice.DoesNotExist:
#            print(f" PLC {plc_id_} deleted — stopping thread")
#            return

#        # 🔥 Poll PLC (this may open sockets)
#        result = poll_sync_db(plc, recv_tags, recv_res)

#        #print("[WS]: Data received from dev_polling_plc", result)

#        # 🔥 Send WebSocket message
#        try:
#            async_to_sync(channel_layer.group_send)(
#                "plc_updates",
#                {"type": "mod_message", "message": result}
#            )
#        except Exception as e:
#            print("PLC sending to websocket failed:", e)

#    except Exception as e:
#        print(f"PLC {plc_id_} loop ERROR:", e)
#        traceback.print_exc()


###async_to_sync(channel_layer.group_send)(
###    "plc_updates",
###    {
###        "type": "mod_message",
###        "message": {
###            "plc_id": 1,
###            "plc_name": "TEST PLC",
###            "timestamp": "2026-07-08T20:30:00",
###            "status": "ok",
###            "mapped_array": [1] * 100,
###            "values": {
###                "Tag1": 100,
###                "Tag2": 200,
###                "Tag3": 300,
###            },
###        },
###    },
###)

###print("Dummy WebSocket message sent.")

##def dev_polling_recv(
##    plc_id_,
##    recv_tags,
##    recv_res,
##    sampled_at=None
##):

##    channel_layer = get_channel_layer()

##    try:

##        print("[POLLER]: inside dev_polling_recv", plc_id_)

##        # ---------------------------------------
##        # Resolve PLC
##        # ---------------------------------------
##        try:
##            plc = PlcDevice.objects.get(plc_id=plc_id_)

##        except PlcDevice.DoesNotExist:

##            print(f"PLC {plc_id_} deleted — stopping thread")

##            return

##        # ---------------------------------------
##        # Parse sampled_at received from edge
##        # ---------------------------------------

##        is_live = True

##        if sampled_at:

##            try:

##                if isinstance(sampled_at, str):

##                    sampled_at = parse_datetime(sampled_at)

##                if sampled_at is not None:

##                    age = abs(timezone.now() - sampled_at)

##                    if age > timedelta(seconds=10):

##                        is_live = False

##                        print(
##                            f"[STALE PACKET] PLC={plc.plc_name} "
##                            f"Sampled={sampled_at} "
##                            f"Age={age}"
##                        )

##            except Exception as e:

##                print(
##                    "[TIMESTAMP ERROR]",
##                    e
##                )

##                # If timestamp cannot be parsed,
##                # assume packet is live.
##                is_live = True

##        # ---------------------------------------
##        # Save to database
##        # (history is always saved)
##        # ---------------------------------------

##        result = poll_sync_db(
##            plc,
##            recv_tags,
##            recv_res,
##            sampled_at
##        )

##        # Attach sampled timestamp
##        if sampled_at is not None:

##            result["sampled_at"] = sampled_at.isoformat()

##        # ---------------------------------------
##        # Send only LIVE packets to dashboard
##        # ---------------------------------------

##        if is_live:

##            try:

##                async_to_sync(channel_layer.group_send)(

##                    "plc_updates",

##                    {
##                        "type": "mod_message",
##                        "message": result
##                    }

##                )

##            except Exception as e:

##                print(
##                    "PLC sending to websocket failed:",
##                    e
##                )

##        else:

##            print(
##                f"[HISTORY ONLY] "
##                f"PLC={plc.plc_name} "
##                f"packet archived, dashboard not updated."
##            )

##    except Exception as e:

##        print(
##            f"PLC {plc_id_} loop ERROR:",
##            e
##        )

##        traceback.print_exc()

def dev_polling_recv(
    plc_id_,
    recv_tags,
    recv_res,
    sampled_at=None
):

    channel_layer = get_channel_layer()

    try:

        print("[POLLER]: inside dev_polling_recv", plc_id_)

        # ---------------------------------------
        # Resolve PLC
        # ---------------------------------------

        try:

            plc = PlcDevice.objects.get(
                plc_id=plc_id_
            )

        except PlcDevice.DoesNotExist:

            print(
                f"PLC {plc_id_} deleted — stopping thread"
            )

            return

        # ---------------------------------------
        # Parse sampled_at
        # ---------------------------------------

        if sampled_at:

            try:

                if isinstance(sampled_at, str):

                    sampled_at = parse_datetime(sampled_at)

            except Exception as e:

                print(
                    "[TIMESTAMP ERROR]",
                    e
                )

                sampled_at = timezone.now()

        else:

            sampled_at = timezone.now()

        # ---------------------------------------
        # Save + update live values
        # ---------------------------------------

        result = poll_sync_db(
            plc,
            recv_tags,
            recv_res,
            sampled_at
        )

        if result is None:

            return

        result["sampled_at"] = sampled_at.isoformat()

        # ---------------------------------------
        # ALWAYS update dashboard
        # ---------------------------------------

        try:

            async_to_sync(
                channel_layer.group_send
            )(
                "plc_updates",
                {
                    "type": "mod_message",
                    "message": result
                }
            )

        except Exception as e:

            print(
                "[WEBSOCKET ERROR]",
                e
            )

    except Exception as e:

        print(
            f"PLC {plc_id_} loop ERROR:",
            e
        )

        traceback.print_exc()

def poll_sync_db(plc, recv_tags, recv_res, sampled_at=None):
   
    try:
        # Fetch tags
        tags = list(PlcTag.objects.filter(tag_plc=plc))

        if not tags:
            print(f"[PLC ERROR] No tags for {plc.plc_name}")
            return  {
                "plc_id": plc.plc_id,
                "plc_name": plc.plc_name,
                "timestamp": str(datetime.now()),
                "status": "failed",
                "mapped_array": [-1] * 100,
                "values": {}
            }

        # Prepare arrays
        tag_arr = [int(t.tag_mem_address) for t in tags]
        ct_query_len = len(tag_arr)

        #print("[WS RAW]", tag_arr)


        # ----------------------------------
        # BUILD NEW result_arr FROM EDGE
        # Missing tags → -1
        # ----------------------------------

        try:

            recv_lookup = {}

            if recv_tags is not None and recv_res is not None:

                recv_lookup = {

                    int(mem_addr): value

                    for mem_addr, value in zip(
                        recv_tags,
                        recv_res
                    )
                }

            result_arr = [

                recv_lookup.get(
                    int(tag.tag_mem_address),
                    -1
                )

                for tag in tags
            ]

        except Exception as e:

            print(
                "[EDGE MAP ERROR]",
                e
            )

            # full failure → mark all invalid

            result_arr = [

                -1

                for _ in tags
            ]

        # -----------------------------
        # PLC STATUS RESOLUTION
        # -----------------------------
        now = timezone.now()

        ###print("POLL START", plc.plc_id, threading.get_ident())

        if recv_res is None:
            if plc.plc_status == "normal":
                plc.fault_detected_at = now

            plc.plc_status = "no_signal"
            plc.recovered_at = None

        else:
            if plc.plc_status != "normal":
                plc.recovered_at = now

            plc.plc_status = "normal"
            plc.fault_detected_at = None

        plc.save(update_fields=[
            "plc_status",
            "fault_detected_at",
            "recovered_at"
        ])

        # Evaluate result
        if (recv_res is None): ###or (len(recv_res) <= ct_query_len): ##if polled tags is less than plc tags in database 
            print("[WS RAW]: MISMATCH between received and existing tag values, returning...")
            #return
            return {
                "plc_id": plc.plc_id,
                "plc_name": plc.plc_name,
                "timestamp": str(datetime.now()),
                "status": "failed",
                "mapped_array": [-1] * ct_query_len,
                "values": {}
            }

        # ----------------------------
        # LOAD SENSOR MAPPINGS ONCE
        # ----------------------------
        bridge_map = {}
        bridges = PlcSensorBridge.objects.filter(
            plcBridge_tag__in=tags
        ).select_related("plcBridge_sensor", "plcBridge_tag")
        ###..."Give all records where plcBridge_tag is present in the list tags"......#####

        #print("[WS RAW]: Bridges from PlcSensorBridge")
        #print("[WS RAW]:",bridges)


        for b in bridges:
            bridge_map[b.plcBridge_tag_id] = b.plcBridge_sensor

        # ---------------------------------------
        # SAVE TAG UPDATES + READINGS IN DB
        # ---------------------------------------
        #now = timezone.now()
        #now = timezone.now().replace(microsecond=0) #to avoid race condition in threads, microsec. not checked
        tag_readings = []
        sensor_readings = []

        if sampled_at is None:
            sample_time = timezone.now().replace(microsecond=0)
        else:
            sample_time = sampled_at.replace(microsecond=0)

        try:
            with transaction.atomic():
                for tag, value in zip(tags, result_arr):

                    value = -1 if value is None else value
                    
                    tag.tag_cur_value = value

                    tag.save(
                        update_fields=[
                            "tag_cur_value"
                        ]
                    )

                    # Sensor mapped?
                    if tag.pk in bridge_map:
                        sensor = bridge_map[tag.pk]

                        sensor_readings.append(
                            SensorReading(
                                sensor=sensor,
                                ##current_value=value,
                                single_value=value,
                                timestamp=sample_time #####now
                            )
                        )
                        
                        push_to_ws(
                            sensor,
                            value,
                            sample_time
                        )

                    else:
                        tag_readings.append(
                            TagReading(
                                tag=tag,
                                current_value=value,
                                timestamp=sample_time #####now
                            )
                        )

                TagReading.objects.bulk_create(tag_readings, batch_size=300)

                ##SensorReading.objects.bulk_create(sensor_readings, batch_size=300)
                SensorReading.objects.bulk_create(
                    sensor_readings,
                    batch_size=300,
                    ignore_conflicts=True   # 🔥 prevents crash
                )

        except Exception as e:
            print("[DB ERROR]", e)

        # ------------------------------
        # MAPPED ARRAY FOR CANVAS
        # ------------------------------
        try:
            mapped_array = map_plc_tags_with_lookup(
                plc.plc_name,
                [
                    #{"mem_address": t.tag_mem_address, "value": v}
                    #for t, v in zip(tags, result_arr)
                    {"tag_mem_address": t.tag_mem_address, "tag_cur_value": v}
                    for t, v in zip(tags, result_arr)
                ],
                max_length=100
            )
        except Exception as e:
            print(f"[MAP ERROR] {plc.plc_name}: {e}")
            mapped_array = [-1] * 100

        return {
            "plc_id": plc.plc_id,
            "plc_name": plc.plc_name,
                # PLC sampling time, NOT server receive time
            "timestamp": (
                sample_time.isoformat()
                if sample_time
                else timezone.now().isoformat()
            ),

            "status": "ok",
            "mapped_array": mapped_array,
            "values": dict(zip([t.tag_name for t in tags], result_arr))
        }

    except Exception as e:
        print(f"[PLC ERROR] Hard failure {getattr(plc, 'plc_name', plc)}: {e}")
        traceback.print_exc()
        return {
            "plc_id": getattr(plc, 'plc_id', None),
            "plc_name": getattr(plc, 'plc_name', str(plc)),
            "timestamp": (
                sample_time.isoformat()
                if "sample_time" in locals() and sample_time
                else timezone.now().isoformat()
            ),

            "status": "failed",          
            "mapped_array": [-1] * 100,
            "values": {}
        }

def archive_poll_sync_db(plc, recv_tags, recv_res, sampled_at=None):

    try:

        tags = list(
            PlcTag.objects.filter(
                tag_plc=plc
            )
        )

        if not tags:

            print(f"[ARCHIVE] No tags for {plc.plc_name}")

            return

        try:

            recv_lookup = {}

            if recv_tags is not None and recv_res is not None:

                recv_lookup = {

                    int(addr): value

                    for addr, value in zip(
                        recv_tags,
                        recv_res
                    )

                }

            result_arr = [

                recv_lookup.get(
                    int(tag.tag_mem_address),
                    -1
                )

                for tag in tags

            ]

        except Exception as e:

            print(
                "[ARCHIVE MAP ERROR]",
                e
            )

            result_arr = [

                -1

                for _ in tags

            ]

        bridge_map = {}

        bridges = PlcSensorBridge.objects.filter(
            plcBridge_tag__in=tags
        ).select_related(
            "plcBridge_sensor",
            "plcBridge_tag"
        )

        for b in bridges:

            bridge_map[
                b.plcBridge_tag_id
            ] = b.plcBridge_sensor

        if sampled_at is None:

            sample_time = timezone.now().replace(
                microsecond=0
            )

        else:

            sample_time = sampled_at.replace(
                microsecond=0
            )

        tag_readings = []
        sensor_readings = []

        with transaction.atomic():

            for tag, value in zip(
                tags,
                result_arr
            ):

                value = -1 if value is None else value

                # DO NOT update tag_cur_value

                if tag.pk in bridge_map:

                    sensor = bridge_map[tag.pk]

                    sensor_readings.append(

                        SensorReading(

                            sensor=sensor,

                            single_value=value,

                            timestamp=sample_time

                        )

                    )

                else:

                    tag_readings.append(

                        TagReading(

                            tag=tag,

                            current_value=value,

                            timestamp=sample_time

                        )

                    )

            TagReading.objects.bulk_create(
                tag_readings,
                batch_size=300
            )

            SensorReading.objects.bulk_create(
                sensor_readings,
                batch_size=300,
                ignore_conflicts=True
            )

        print(
            f"[ARCHIVE] PLC {plc.plc_name} archived successfully."
        )

    except Exception as e:

        print(
            "[ARCHIVE ERROR]",
            e
        )

        traceback.print_exc()