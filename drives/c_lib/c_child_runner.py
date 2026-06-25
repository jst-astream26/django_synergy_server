# core/c_lib/c_child_runner.py
import ctypes, traceback

def run_in_child(lib_path, tag_list, queue):
    try:
        lib = ctypes.CDLL(str(lib_path))
        lib.tcp_main.restype = ctypes.c_int
        lib.tcp_main.argtypes = [
            ctypes.POINTER(ctypes.c_int),
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_int),
        ]

        n = len(tag_list)
        ct_tag_arr = (ctypes.c_int * n)(*tag_list)
        ct_res_arr = (ctypes.c_int * n)()

        ret = lib.tcp_main(ct_tag_arr, n, ct_res_arr)

        queue.put({
            "ok": True,
            "ret": [int(ct_res_arr[i]) for i in range(n)],
            "retcode": int(ret)
        })

    except Exception as e:
        queue.put({
            "ok": False,
            "error": str(e),
            "trace": traceback.format_exc()
        })

