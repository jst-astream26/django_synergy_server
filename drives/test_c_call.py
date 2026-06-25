# test_c_call.py
import ctypes, pathlib
HERE = pathlib.Path(__file__).resolve().parent
lib = ctypes.CDLL(str(HERE / "libCCR111.so"))
lib.tcp_main.restype = ctypes.c_int
lib.tcp_main.argtypes = [ctypes.POINTER(ctypes.c_int32), ctypes.c_int, ctypes.POINTER(ctypes.c_int32)]

tags = [1,2,3,4,5]   # small test memory addresses expected by C
ct_tag_arr = (ctypes.c_int32 * len(tags))(*tags)
ct_res_arr = (ctypes.c_int32 * len(tags))()
ret = lib.tcp_main(ct_tag_arr, len(tags), ct_res_arr)
print("ret:", ret)
print("res:", [int(ct_res_arr[i]) for i in range(len(tags))])

