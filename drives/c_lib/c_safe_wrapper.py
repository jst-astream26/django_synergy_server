# core/c_lib/c_safe_wrapper.py
import ctypes
import threading
from multiprocessing import Process, Queue
from pathlib import Path
from .c_child_runner import run_in_child

C_LOCK = threading.Lock()
DEFAULT_TIMEOUT = 10

def safe_call(lib_obj, lib_path, tag_list, timeout=DEFAULT_TIMEOUT):

    tag_list = [int(x) for x in tag_list]
    n = len(tag_list)

    # ---------------- FAST DIRECT CALL ----------------
    if lib_obj:
        try:
            with C_LOCK:
                ct_tag_arr = (ctypes.c_int * n)(*tag_list)
                ct_res_arr = (ctypes.c_int * n)()

                ret = lib_obj.tcp_main(ct_tag_arr, n, ct_res_arr)

                print("[C DIRECT OK]")
                print("[WS GROUP]: Result array received from native C call")
                for i in range(ct_len):
                    print("[WS GROUP]:", int(ct_res_arr[i]))
                return [int(ct_res_arr[i]) for i in range(n)]
        except Exception as e:
            print("[C DIRECT ERROR]", e)

    # ---------------- CHILD PROCESS -------------------
    q = Queue()
    p = Process(target=run_in_child, args=(Path(lib_path), tag_list, q))
    p.start()
    p.join(timeout)

    if p.is_alive():
        p.terminate()
        p.join()
        print("[C CHILD TIMEOUT]")
        return None

    if not q.empty():
        res = q.get()
        return res["ret"] if res.get("ok") else None

    print("[C CHILD NO RESPONSE]")
    return None

