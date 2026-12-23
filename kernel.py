import ctypes as C
import sys, numpy as np
from pathlib import Path

ext = {"win32": "dll", "darwin": "dylib"}.get(sys.platform, "so")
lib = C.CDLL(str(Path(__file__).resolve().parent / "native" / ("core." + ext)))
P, I, D = C.c_void_p, C.c_int, C.c_double
lib.within.argtypes = [P, I, I, D, D, D, D]
lib.route.argtypes = [P, I, I, I, P, P]
lib.spans.argtypes = [P, I, I, D, P, I]
lib.row.argtypes = [D, D, D, D, P, I]


def route(paths, pos):
    if not paths:
        return []
    ends = np.array([[p[0], p[-1]] for p in paths], np.int32)
    out = np.empty(len(paths), np.int32)
    used = np.zeros(len(paths), np.uint8)
    if lib.route(
        ends.ctypes.data, len(paths), *pos, out.ctypes.data, used.ctypes.data
    ) != len(paths):
        raise ValueError("Too many paths in one region.")
    return [paths[i // 2][::-1] if i % 2 else paths[i // 2] for i in out.tolist()]


def spans(mask, pitch):
    m = np.ascontiguousarray(mask, np.uint8)
    out = np.empty((max(32, len(m) * 3), 4), np.int32)
    for _ in range(2):
        n = lib.spans(
            m.ctypes.data, *m.shape[::-1], max(1, pitch), out.ctypes.data, len(out)
        )
        if n < 0 or n > 100000:
            raise ValueError("Excessive fragmentation.")
        if n <= len(out):
            return out[:n].tolist()
        out = np.empty((n, 4), np.int32)
    raise ValueError("Unstable stitch count")


def row(a, b, step, phase):
    out = (D * 2048)()
    n = lib.row(a, b, step, phase, out, len(out))
    if n < 0:
        raise ValueError("Excessive row length.")
    return out[:n]
