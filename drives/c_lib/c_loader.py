# core/c_lib/c_loader.py
import pathlib
import ctypes

HERE = pathlib.Path(__file__).resolve().parent

def load_lib(filename):
    path = HERE / filename
    try:
        lib = ctypes.CDLL(str(path))
        lib.tcp_main.restype = ctypes.c_int
        lib.tcp_main.argtypes = [
            ctypes.POINTER(ctypes.c_int),
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_int),
        ]
        print(f"[C-LIB] Loaded {filename}")
        return lib
    except Exception as e:
        print(f"[C-LIB] ERROR loading {filename}: {e}")
        return None

c_lib_111 = load_lib("libCCR111.so")
c_lib_112 = load_lib("libNFCR112.so")

