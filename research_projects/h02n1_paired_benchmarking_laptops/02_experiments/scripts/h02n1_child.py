"""h02n1_child.py - one timed trial (protocol_lock.md, Appendix C "Một lượt").

Run by the parent as:  python h02n1_child.py --workload W --n N --warmup K --sub S [--cpu C]
The child does not know whether it is side A or side B: the two sides of an A/A comparison receive identical
command lines (the pin cpu aside, on the optional Windows machine). The same code path serves SEQ, RMIT and DUET.

Protocol with the parent, on stdin / stdout:
  1. (Windows only) pin to one logical CPU and read the mask back
  2. build the workload data from fixed constants, run K warm-up iterations
  3. print READY, wait for the line GO on stdin
  4. read time.time_ns, process_time_ns, perf_counter_ns; run N iterations, reading perf_counter_ns after every
     sub-block of S iterations; read process_time_ns
  5. print one JSON line (durations in integer nanoseconds, work-check code, peak memory) and exit 0
Between the two clock reads of step 4 there is only the iteration loop and the sub-block stamp.

The mode `--mode probe` (used by IC3 only) answers PING lines with the child's clock readings.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import hashlib
import json
import math
import os
import sqlite3
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h02n1_lib as L  # noqa: E402

TABLE64_SYMBOLS = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
TABLE64 = bytes(TABLE64_SYMBOLS[b & 63] for b in range(256))


def seed_bytes(name):
    return ("h02n1|%s|%d" % (name, L.DATA_SEED)).encode("utf-8")


def code_of(name, warmup, n, payload):
    h = hashlib.sha256()
    h.update(("%s|warmup=%d|n=%d|" % (name, warmup, n)).encode("utf-8"))
    h.update(payload)
    return h.hexdigest()


class SqliteAgg:
    name = "sqlite_agg"

    def __init__(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, grp INTEGER, val INTEGER)")
        self.conn.executemany("INSERT INTO t VALUES (?, ?, ?)",
                              ((i, i % 100, (i * 7919) % 1000) for i in range(20000)))
        self.conn.commit()
        self.sql = "SELECT grp, COUNT(*), SUM(val), AVG(val) FROM t WHERE val > ? GROUP BY grp"
        self.arg = (499,)
        self.rows = None

    def step(self):
        self.rows = self.conn.execute(self.sql, self.arg).fetchall()

    def payload(self):
        return repr(self.rows).encode("utf-8")


class JsonRoundtrip:
    name = "json_roundtrip"

    def __init__(self):
        rng = L.SplitMix64(L.DATA_SEED)
        self.obj = {}
        for g in range(20):                                   # 20 groups x 20 records x 5 leaves = 2000 leaves
            recs = []
            for r in range(20):
                recs.append({"a": rng.randbelow(10**6), "b": rng.random() * 1000.0, "c": "s%06d" % rng.randbelow(10**6),
                             "d": bool(rng.randbelow(2)), "e": [rng.randbelow(100)]})
            self.obj["g%02d" % g] = recs
        self.out = None

    def step(self):
        self.out = json.loads(json.dumps(self.obj))

    def payload(self):
        return json.dumps(self.out, sort_keys=True).encode("utf-8")


class ZlibRoundtrip:
    name = "zlib_roundtrip"

    def __init__(self):
        self.buf = hashlib.shake_256(seed_bytes(self.name)).digest(256 * 1024).translate(TABLE64)
        self.comp = None
        self.dec = None

    def step(self):
        self.comp = zlib.compress(self.buf, 6)
        self.dec = zlib.decompress(self.comp)

    def payload(self):
        return hashlib.sha256(self.comp).digest() + hashlib.sha256(self.dec).digest() + str(len(self.comp)).encode("ascii")


class Sha256Chain:
    name = "sha256_chain"

    def __init__(self):
        self.buf = hashlib.shake_256(seed_bytes(self.name)).digest(1024 * 1024)
        self.h = b"\x00" * 32

    def step(self):
        self.h = hashlib.sha256(self.buf + self.h).digest()

    def payload(self):
        return self.h


class PyNBody:
    name = "py_nbody"
    DT = 0.001
    STEPS = 200

    def __init__(self):
        rng = L.SplitMix64(L.DATA_SEED)
        self.m = [1.0, 1e-3, 2e-3, 1.5e-3, 5e-4]
        self.x, self.y, self.z, self.vx, self.vy, self.vz = [0.0], [0.0], [0.0], [0.0], [0.0], [0.0]
        px = py = pz = 0.0
        for i, r in enumerate((1.0, 1.8, 3.2, 5.5)):
            th = 2.0 * math.pi * rng.random()
            v = math.sqrt(1.0 / r)
            self.x.append(r * math.cos(th))
            self.y.append(r * math.sin(th))
            self.z.append(0.05 * (rng.random() - 0.5))
            self.vx.append(-v * math.sin(th))
            self.vy.append(v * math.cos(th))
            self.vz.append(0.0)
            mi = self.m[i + 1]
            px += mi * self.vx[-1]
            py += mi * self.vy[-1]
            pz += mi * self.vz[-1]
        self.vx[0], self.vy[0], self.vz[0] = -px / self.m[0], -py / self.m[0], -pz / self.m[0]
        self.pairs = [(i, j) for i in range(5) for j in range(i + 1, 5)]

    def step(self):
        x, y, z, vx, vy, vz, m = self.x, self.y, self.z, self.vx, self.vy, self.vz, self.m
        dt = self.DT
        sqrt = math.sqrt
        pairs = self.pairs
        for _ in range(self.STEPS):
            for i, j in pairs:
                dx = x[i] - x[j]
                dy = y[i] - y[j]
                dz = z[i] - z[j]
                d2 = dx * dx + dy * dy + dz * dz
                mag = dt / (d2 * sqrt(d2))
                mi = m[i] * mag
                mj = m[j] * mag
                vx[i] -= dx * mj
                vy[i] -= dy * mj
                vz[i] -= dz * mj
                vx[j] += dx * mi
                vy[j] += dy * mi
                vz[j] += dz * mi
            for i in range(5):
                x[i] += dt * vx[i]
                y[i] += dt * vy[i]
                z[i] += dt * vz[i]

    def payload(self):
        return repr((self.x, self.y, self.z)).encode("ascii")


class SleepCtl:
    """Control workload for IC13: the timed region is one sleep of exactly 1.000 s; no warm-up."""
    name = "sleep_ctl"

    def step(self):
        time.sleep(1.0)

    def payload(self):
        return b"sleep_ctl|1"


WORKLOAD_CLASSES = {c.name: c for c in (SqliteAgg, JsonRoundtrip, ZlibRoundtrip, Sha256Chain, PyNBody, SleepCtl)}


def peak_rss_bytes():
    """Peak resident memory of this process in bytes. macOS reports ru_maxrss in bytes, Linux in KiB."""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            psapi = ctypes.windll.psapi
            psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), wintypes.DWORD]
            pmc = PMC()
            pmc.cb = ctypes.sizeof(PMC)
            if psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                return int(pmc.PeakWorkingSetSize)
        except Exception:
            pass
        return None
    import resource
    v = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(v) if sys.platform == "darwin" else int(v) * 1024


def pin_to_cpu(cpu):
    """Windows only: set the affinity mask of this process to one logical CPU and read it back."""
    import ctypes
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    k32.GetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
    h = k32.GetCurrentProcess()
    mask = 1 << cpu
    if not k32.SetProcessAffinityMask(h, mask):
        return mask, None
    pm, sm = ctypes.c_size_t(), ctypes.c_size_t()
    if not k32.GetProcessAffinityMask(h, ctypes.byref(pm), ctypes.byref(sm)):
        return mask, None
    return mask, int(pm.value)


def run_probe():
    for line in sys.stdin:
        cmd = line.strip()
        if cmd == "QUIT":
            break
        if cmd == "PING":
            sys.stdout.write(json.dumps({"perf_ns": time.perf_counter_ns(), "time_ns": time.time_ns()}) + "\n")
            sys.stdout.flush()
    return 0


def run_trial(args):
    mask_set = mask_read = None
    if args.cpu is not None:
        if sys.platform != "win32":
            sys.stderr.write("--cpu is only supported on Windows\n")
            return 2
        mask_set, mask_read = pin_to_cpu(args.cpu)
    if args.n % args.sub != 0:
        sys.stderr.write("n must be a multiple of sub\n")
        return 2
    w = WORKLOAD_CLASSES[args.workload]()
    step = w.step
    for _ in range(args.warmup):
        step()
    sys.stdout.write("READY\n")
    sys.stdout.flush()
    line = sys.stdin.readline()
    if line.strip() != "GO":
        return 3
    n_blocks = args.n // args.sub
    sub = args.sub
    marks = []
    start_time = time.time_ns()
    c0 = time.process_time_ns()
    p0 = time.perf_counter_ns()
    last = p0
    perf = time.perf_counter_ns
    for _b in range(n_blocks):
        for _i in range(sub):
            step()
        now = perf()
        marks.append(now - last)
        last = now
    c1 = time.process_time_ns()
    out = {"workload": args.workload, "n": args.n, "warmup": args.warmup, "sub": args.sub, "pid": os.getpid(),
           "start_perf_ns": p0, "start_time_ns": start_time, "wall_ns": last - p0, "cpu_ns": c1 - c0,
           "subblocks_ns": marks, "code": code_of(args.workload, args.warmup, args.n, w.payload()),
           "peak_rss_bytes": peak_rss_bytes(), "cpu_set_mask": mask_set, "cpu_read_mask": mask_read}
    sys.stdout.write(json.dumps(out, separators=(",", ":")) + "\n")
    sys.stdout.flush()
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="run", choices=("run", "probe"))
    ap.add_argument("--workload", choices=sorted(WORKLOAD_CLASSES))
    ap.add_argument("--n", type=int)
    ap.add_argument("--warmup", type=int, default=0)
    ap.add_argument("--sub", type=int)
    ap.add_argument("--cpu", type=int, default=None)
    args = ap.parse_args()
    if args.mode == "probe":
        return run_probe()
    if args.workload is None or args.n is None or args.sub is None:
        sys.stderr.write("--workload, --n and --sub are required\n")
        return 2
    return run_trial(args)


if __name__ == "__main__":
    sys.exit(main())
