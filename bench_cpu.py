"""Bound this process to N logical processors and time the three demo photos."""
import os
import sys
from time import perf_counter
from io import BytesIO

n = int(sys.argv[1])
os.environ["FRIES_THREADS"] = str(n)
if sys.platform == "win32":
    import ctypes as ct
    from ctypes import wintypes as win

    ct.windll.kernel32.GetCurrentProcess.restype = win.HANDLE
    process = win.HANDLE(ct.windll.kernel32.GetCurrentProcess())
    mask = sum(1 << i for i in range(0, 2*n, 2)) if os.cpu_count() >= 2*n else (1<<n)-1
    if not ct.windll.kernel32.SetProcessAffinityMask(process, ct.c_size_t(mask)):
        raise ct.WinError()

    class Memory(ct.Structure):
        _fields_ = [("cb", win.DWORD), ("faults", win.DWORD), ("peak", ct.c_size_t), ("rest", ct.c_size_t*7)]

    def rss():
        m = Memory()
        assert ct.windll.psapi.GetProcessMemoryInfo(process, ct.byref(m), ct.sizeof(m))
        return m.peak / 1024**2
else:
    import resource
    cores = sorted(os.sched_getaffinity(0))
    assert len(cores) >= n
    os.sched_setaffinity(0, cores[:n])

    def rss():
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024

import storage
import vision

for i in range(2):
    for name, path in storage.EXAMPLES.items():
        image = storage.open_photo(path.read_bytes())
        image.thumbnail((1280, 1280))
        data = BytesIO()
        image.save(data, "JPEG", quality=85)
        start = perf_counter()
        result = vision.analyse(storage.open_photo(data.getvalue()))
        print(n, i, name, len(result), round(perf_counter()-start, 2), "s", round(rss()), "MiB peak", flush=True)
