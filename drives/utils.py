# drives/utils.py
#from core.models import PlcDevice, PlcTag, TagReading
#asgi.py → routing.py → consumers.py → utils.py → models

#from django.apps import apps

#def get_models():
#    Sensor = apps.get_model('core', 'Sensor')
#    SensorReading = apps.get_model('core', 'SensorReading')
#    DashboardSlot = apps.get_model('core', 'DashboardSlot')
#    return Sensor, SensorReading, DashboardSlot

PLC_LOOKUPS = {
    "CCR": {
        #mem_address: index
        35: 0, 234: 1, 38: 2, 237: 3, 43: 4, 242: 5, 49: 6, 248: 7, 54: 8,
        253: 9, 60: 10, 259: 11, 71: 12, 270: 13, 324: 14, 308: 15, 332: 16,
        316: 17, 284: 18, 79: 19, 278: 20, 305: 21, 338: 22, 2159: 23,
        2039: 24, 2042: 25, 2130: 26, 2133: 27, 2047: 28, 2139: 29, 2091: 30,
        2179: 31, 3218: 32, 3202: 33, 3228: 34, 3210: 35, 3236: 36

        # ... add more mapping as per actual PLC memory map
    },
    "NFCR": {
        3: 0, 1504: 1, 13: 2, 1514: 3, 23: 4, 1524: 5, 96: 6, 97: 7, 36: 8,
        60: 9, 47: 10, 72: 11, 3504: 12, 3511: 13, 85: 14, 408194: 15, 408200: 16,
        408140: 17, 408402: 18, 408136: 19, 408134: 20
        # ... and so on
    }
}

def map_plc_tags_with_lookup(plc_name, plc_tags, max_length=100):
    from core.models import PlcDevice, PlcTag, TagReading  # <-- import inside function

    lookup = PLC_LOOKUPS.get(plc_name)
    if not lookup:
        print(f"[WARN] No lookup defined for PLC: {plc_name}")
        return [-1] * max_length

    ct_tag_arr = [-1] * max_length

    for tag in plc_tags:
        try:
            mem_addr = (
                tag.get('tag_mem_address')
                if isinstance(tag, dict)
                else getattr(tag, 'tag_mem_address', None)
            )

            value = (
                tag.get('tag_cur_value')
                if isinstance(tag, dict)
                else getattr(tag, 'tag_cur_value', None)
            )

            if mem_addr in lookup:
                index = lookup[mem_addr]
                if 0 <= index < max_length:
                    ct_tag_arr[index] = value
                else:
                    print(f"[WARN] Index {index} out of range for {mem_addr}")

        except Exception as e:
            print(f"[MAP ERROR] {plc_name} | {e}")

    return ct_tag_arr
