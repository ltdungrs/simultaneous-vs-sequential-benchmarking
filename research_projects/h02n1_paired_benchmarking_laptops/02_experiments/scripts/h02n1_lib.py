"""h02n1_lib.py - shared library of the H02N1 measurement scripts (protocol_lock.md, Appendix C).

Standard library only (Python 3.10 or newer). Written from scratch for this project.
Nothing here reads, imports or calls any file of the retired measurement method; the folder name of that method
is assembled in exactly one place (old_method_dirname) and nowhere else.

Layout of this file
  1. constants (every threshold is a named constant; every gate is a function so that 00_selftest.py can test it
     on both sides of its threshold)
  2. units and clocks (all clock reads are integer nanoseconds; ns_to_s is the only conversion to seconds)
  3. random numbers, seeds, schedule
  4. estimators, error measures, bootstrap, labels (pure functions, used by IC10 and later by compute_metrics.py)
  5. files: LF writing, hashing, packaging, verification
  6. machine reads: power, load, idle, state
  7. staging folder, ledger, lock, recovery
  8. trial runner (parent side of the child protocol), triple runner
"""
from __future__ import annotations

import calendar
import datetime
import functools
import hashlib
import json
import math
import os
import platform
import queue
import re
import shutil
import struct
import subprocess
import sys
import threading
import time

# ----------------------------------------------------------------------------------------------------------------
# 1. constants
# ----------------------------------------------------------------------------------------------------------------
SEC = 1_000_000_000                       # nanoseconds per second (integer)
PROJECT = "h02n1_paired_benchmarking_laptops"

T0_S = 2.0                                # target seconds of one timed trial (Appendix C)
R_TRIALS = 10                             # trials per side in one comparison (R)
SUBBLOCKS_A = 20                          # sub-blocks of side A: N_A / 20 iterations each
WARMUP_DIV = 4                            # warm-up = 0.25 * N_A iterations, both sides
INJECT_NUM, INJECT_DEN = 21, 20           # N_B = 1.05 * N_A  (21 sub-blocks)
CTL_NUM, CTL_DEN = 3, 2                   # IC control: N_B = 1.5 * N_A (30 sub-blocks)
SKEW_LIMIT_NS = 40_000_000                # 40 ms start-skew limit (V3, IC8)
TRIAL_TIMEOUT_S = 20                      # hard timeout of one trial, seconds, passed straight to the wait calls (V2)
WAIT_SLICE_S = 10                         # longest single blocking wait before the parent re-reads the session clock
SESSION_WATCHDOG_NS = 68 * 60 * SEC       # V7
IC_WATCHDOG_NS = 19 * 60 * SEC
V4_LIMIT_NS = 100_000_000                 # 0.1 s (V4)
TRIPLES_PER_SESSION = 15
DUET_EXTRA_PAIRS = 3                      # at most 3 extra pair-trials per comparison (V3)
PYTHONHASHSEED_VALUE = "0"
DATA_SEED = 20261224                      # fixed seed of every workload's built data
BOOT_SEED = 20261224
BOOT_B = 10000
ADV_LO_P, ADV_HI_P = 0.0125, 0.9875       # 97.5% interval for ADV / REV
EQ_LO_P, EQ_HI_P = 0.03, 0.97             # 94% interval for EQ
SESOI = 1.5
MAX_SESSIONS = 8
TARGET_COMPLETE = 6
MAX_IC_COUNTED = 3
MAX_DAYS = 21
MAX_PER_DAY = 2
MIN_GAP_NS = 60 * 60 * SEC
COMPLETE_MIN_VALID = 12
COMPLETE_MIN_AA = 8
TECH_STOP_VALID = 8
MIN_AA_FOR_LABEL = 48
CLASS_MIN_AA = 12
IDLE_PRESENT_S = 120                      # label CO NGUOI when the smallest idle reading is below this
BUSY_OTHER_CPU = 100.0                    # label NEN BAN when the median of "other processes' %CPU" is at least this
PROC_BUSY_PCT = 50.0
DISK_MIN_GIB = 1
IC_MEM_LIMIT_BYTES = 256 * 2**20
IC_SYNC_PAIRS = 20
IC_SYNC_MIN_OK = 19
IC_DUR_N = 3
IC_SKEWCTL_PAIRS = 5
IC_SKEWCTL_DELAY_S = 0.200
IC_CAL_TRIALS = 3
IC_CODE_TRIALS = 2                        # extra trials that fix the reference code of 1.05 N_A and 1.5 N_A
IC3_ROUNDS = 20
N_READS = 4                              # readings per triple (power, load, other-process CPU, idle)

WORKLOADS = ("sqlite_agg", "json_roundtrip", "zlib_roundtrip", "sha256_chain", "py_nbody")
CONTROL_WORKLOAD = "sleep_ctl"
IC10_WORKLOAD = "sha256_chain"            # the protocol does not name the IC10 / IC8 / IC14 workload (see report)
CODE_NAME = "NO-QUESTIONS-1"

SEVEN_SCRIPTS = ("h02n1_lib.py", "h02n1_child.py", "00_selftest.py", "01_state_check.py",
                 "02_instrument_check.py", "03_session.py", "04_verify_raw.py")
SCRIPTS_HASH_FILE = "SCRIPTS_SHA256.txt"

# windows pin cpus: indices 4 and 8 of 12 (Appendix C); other CPU counts use the even indices nearest n/3 and 2n/3
WIN_DEFAULT_LOGICAL = 12


def old_method_dirname() -> str:
    """Name of the retired method's folder; used only to build the grep of pre-flight row 3 (Appendix C, J1)."""
    return "_".join(("h02", "cross", "hardware", "latency"))


# ----------------------------------------------------------------------------------------------------------------
# 2. units and clocks
# ----------------------------------------------------------------------------------------------------------------
def ns_to_s(ns) -> float:
    """The one and only place where nanoseconds become seconds."""
    return ns / SEC


def machine_id() -> str:
    if sys.platform == "darwin":
        return "mac"
    if sys.platform == "win32":
        return "y545"
    raise RuntimeError("unsupported platform %r: the protocol covers macOS (mac) and Windows (y545) only" % sys.platform)


def _win():
    import ctypes
    from ctypes import wintypes
    return ctypes, wintypes, ctypes.windll.kernel32


def clock_pair_ns():
    """Return (counts_sleep_ns, ignores_sleep_ns) read as close together as possible (V4, V7).
    mac: CLOCK_MONOTONIC_RAW (counts sleep) and CLOCK_UPTIME_RAW (does not).
    y545: QueryPerformanceCounter (counts sleep) and QueryUnbiasedInterruptTime (does not)."""
    if sys.platform == "darwin":
        a = time.clock_gettime_ns(time.CLOCK_MONOTONIC_RAW)
        b = time.clock_gettime_ns(time.CLOCK_UPTIME_RAW)
        return a, b
    if sys.platform == "win32":
        ctypes, wintypes, k32 = _win()
        freq = ctypes.c_longlong()
        cnt = ctypes.c_longlong()
        if not k32.QueryPerformanceFrequency(ctypes.byref(freq)) or freq.value <= 0:
            raise OSError("QueryPerformanceFrequency failed")
        if not k32.QueryPerformanceCounter(ctypes.byref(cnt)):
            raise OSError("QueryPerformanceCounter failed")
        unb = ctypes.c_ulonglong()
        if not k32.QueryUnbiasedInterruptTime(ctypes.byref(unb)):
            raise OSError("QueryUnbiasedInterruptTime failed")
        return cnt.value * SEC // freq.value, unb.value * 100      # unbiased interrupt time is in 100 ns units
    raise RuntimeError("unsupported platform")


def sleep_counting_ns() -> int:
    return clock_pair_ns()[0]


def v4_sleep_diff_ns(start_pair, end_pair) -> int:
    """Time the machine slept between two clock_pair_ns() readings: delta(counting) - delta(not counting)."""
    return (end_pair[0] - start_pair[0]) - (end_pair[1] - start_pair[1])


def gate_v4_ok(diff_ns) -> bool:
    return abs(diff_ns) <= V4_LIMIT_NS


def gate_skew_ok(skew_ns) -> bool:
    return abs(skew_ns) <= SKEW_LIMIT_NS


def gate_watchdog_expired(elapsed_ns, limit_ns) -> bool:
    return elapsed_ns >= limit_ns


def gate_disk_ok(free_bytes) -> bool:
    return free_bytes // 2**30 >= DISK_MIN_GIB


def gate_ic2(resolution_s, monotonic) -> bool:
    return bool(monotonic) and resolution_s <= 1e-6


def gate_ic3(ok_rounds) -> bool:
    return ok_rounds == IC3_ROUNDS


def gate_ic4_n(n_a) -> bool:
    return n_a % SUBBLOCKS_A == 0 and n_a >= 100


def gate_ic4_time(median_ns) -> bool:
    return 1_600_000_000 <= median_ns <= 2_500_000_000


def gate_ic6(ratio) -> bool:
    return 0.80 <= ratio <= 1.20


def gate_ic7(peak_bytes) -> bool:
    return peak_bytes <= IC_MEM_LIMIT_BYTES


def gate_ic8(ok_pairs) -> bool:
    return ok_pairs >= IC_SYNC_MIN_OK


def gate_ic10_aa(ratio) -> bool:
    return 0.80 <= ratio <= 1.25


def gate_ic10_inj(ratio) -> bool:
    return 1.25 <= ratio <= 1.80


def gate_ic11(ns) -> bool:
    return 30 * SEC <= ns <= 240 * SEC


def gate_ic13(ns) -> bool:
    return 990_000_000 <= ns <= 1_250_000_000


def gate_ic14(skew_ns) -> bool:
    return 180_000_000 <= skew_ns <= 400_000_000


def gate_session_complete(valid, aa_valid, all_ran) -> bool:
    return bool(all_ran) and valid >= COMPLETE_MIN_VALID and aa_valid >= COMPLETE_MIN_AA


def utc_now_str() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def utc_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_date_str() -> str:
    return time.strftime("%Y-%m-%d")


def local_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


# ----------------------------------------------------------------------------------------------------------------
# 3. random numbers, seeds, schedule
# ----------------------------------------------------------------------------------------------------------------
MASK64 = (1 << 64) - 1


class SplitMix64:
    """Small, version-independent generator (the same stream on every Python build)."""

    def __init__(self, seed):
        self.s = seed & MASK64

    def next_u64(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & MASK64
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return z ^ (z >> 31)

    def randbelow(self, n):
        limit = (1 << 64) - ((1 << 64) % n)
        while True:
            v = self.next_u64()
            if v < limit:
                return v % n

    def random(self):
        return (self.next_u64() >> 11) / float(1 << 53)

    def shuffle(self, items):
        for i in range(len(items) - 1, 0, -1):
            j = self.randbelow(i + 1)
            items[i], items[j] = items[j], items[i]


def session_seed(machine, k) -> int:
    """First 8 bytes of SHA-256 of the string 'h02n1|<machine>|<k>' (k written as a plain decimal, no padding)."""
    return int.from_bytes(hashlib.sha256(("h02n1|%s|%d" % (machine, k)).encode("utf-8")).digest()[:8], "big")


LAYOUTS = ("SEQ", "RMIT", "DUET")
_PERMS = [("SEQ", "RMIT", "DUET"), ("SEQ", "DUET", "RMIT"), ("RMIT", "SEQ", "DUET"),
          ("RMIT", "DUET", "SEQ"), ("DUET", "SEQ", "RMIT"), ("DUET", "RMIT", "SEQ")]
MAX_DUET_ATTEMPTS = R_TRIALS + DUET_EXTRA_PAIRS


def make_schedule(seed, machine):
    """Random schedule of one session, generated before anything is measured and reproducible from the seed.
    15 triples = 5 workloads x (2 A/A + 1 injected), in random order. Per triple: a random permutation of the three
    layouts; SEQ: which side goes first; RMIT: which side goes first in each of 10 blocks; DUET: for each of the
    at most 13 pair attempts, who is launched first, who gets GO first, and (pinning, y545 only) the cpu split;
    single trials get a random one of the two pin cpus."""
    rng = SplitMix64(seed)
    items = []
    for w in WORKLOADS:
        items.append((w, "aa"))
        items.append((w, "aa"))
        items.append((w, "inj"))
    rng.shuffle(items)
    triples = []
    for idx, (w, kind) in enumerate(items):
        perm = list(_PERMS[rng.randbelow(6)])
        t = {
            "index": idx,
            "workload": w,
            "kind": kind,
            "layout_order": perm,
            "seq_first": "A" if rng.randbelow(2) == 0 else "B",
            "seq_cpu_bits": [rng.randbelow(2) for _ in range(2 * R_TRIALS)],
            "rmit_first": ["A" if rng.randbelow(2) == 0 else "B" for _ in range(R_TRIALS)],
            "rmit_cpu_bits": [rng.randbelow(2) for _ in range(2 * R_TRIALS)],
            "duet": [{"spawn_first": "A" if rng.randbelow(2) == 0 else "B",
                      "go_first": "A" if rng.randbelow(2) == 0 else "B",
                      "cpu_a_bit": rng.randbelow(2)} for _ in range(MAX_DUET_ATTEMPTS)],
        }
        triples.append(t)
    return {"machine": machine, "seed": seed, "triples": triples}


# ----------------------------------------------------------------------------------------------------------------
# 4. estimators, errors, bootstrap, labels
# ----------------------------------------------------------------------------------------------------------------
def mean(v):
    return math.fsum(v) / len(v)


def var1(v):
    """Sample variance, ddof = 1."""
    m = mean(v)
    return math.fsum((a - m) ** 2 for a in v) / (len(v) - 1)


def t_pdf(t, df):
    c = math.exp(math.lgamma((df + 1.0) / 2.0) - math.lgamma(df / 2.0)) / math.sqrt(df * math.pi)
    return c * (1.0 + t * t / df) ** (-(df + 1.0) / 2.0)


def t_cdf(t, df, panels=2000):
    """CDF of Student t by composite Simpson integration of the density from 0 to |t|."""
    if t == 0:
        return 0.5
    h = abs(t) / panels
    s = t_pdf(0.0, df) + t_pdf(abs(t), df)
    for i in range(1, panels):
        s += (4.0 if i % 2 else 2.0) * t_pdf(i * h, df)
    area = s * h / 3.0
    return 0.5 + area if t > 0 else 0.5 - area


@functools.lru_cache(maxsize=8192)
def t_quantile(p, df):
    """Quantile of Student t (numerical integration plus bisection); defined here for 0.5 < p < 1."""
    if not 0.5 < p < 1.0:
        raise ValueError("t_quantile needs 0.5 < p < 1")
    hi = 2.0
    while t_cdf(hi, df) < p:
        hi *= 2.0
        if hi > 1e6:
            raise ValueError("quantile out of range")
    lo = 0.0
    for _ in range(70):
        mid = (lo + hi) / 2.0
        if t_cdf(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def est_independent(x, y, level=0.95):
    """SEQ and RMIT estimator: theta = mean(y) - mean(x), Welch standard error and Welch-Satterthwaite df, t interval.
    x, y are natural logs of the timed durations of side A and side B. ddof = 1 in every variance."""
    nx, ny = len(x), len(y)
    a = var1(x) / nx
    b = var1(y) / ny
    theta = mean(y) - mean(x)
    se = math.sqrt(a + b)
    if se == 0.0:
        df = float(nx + ny - 2)
        return {"theta": theta, "se": 0.0, "df": df, "lo": theta, "hi": theta}
    df = (a + b) ** 2 / (a * a / (nx - 1) + b * b / (ny - 1))
    q = t_quantile(0.5 + level / 2.0, df)
    return {"theta": theta, "se": se, "df": df, "lo": theta - q * se, "hi": theta + q * se}


def est_paired(x, y, level=0.95):
    """DUET estimator: d_j = y_j - x_j, theta = mean(d), SE = s_d / sqrt(R), df = R - 1 (ddof = 1)."""
    d = [yy - xx for xx, yy in zip(x, y)]
    r = len(d)
    theta = mean(d)
    se = math.sqrt(var1(d) / r)
    df = float(r - 1)
    if se == 0.0:
        return {"theta": theta, "se": 0.0, "df": df, "lo": theta, "hi": theta}
    q = t_quantile(0.5 + level / 2.0, df)
    return {"theta": theta, "se": se, "df": df, "lo": theta - q * se, "hi": theta + q * se}


def estimate_layout(layout, wall_a_ns, wall_b_ns):
    """Ratio estimate of one comparison in one layout from the durations in ns (A first list, B second list)."""
    x = [math.log(v) for v in wall_a_ns]
    y = [math.log(v) for v in wall_b_ns]
    return est_paired(x, y) if layout == "DUET" else est_independent(x, y)


def mae(errors):
    return math.fsum(abs(e) for e in errors) / len(errors)          # divisor n: the true answer is known


def rmse(errors):
    return math.sqrt(math.fsum(e * e for e in errors) / len(errors))


def rho_of(abs_seq, abs_duet):
    return math.fsum(abs_seq) / math.fsum(abs_duet)                  # same n in both, so the 1/n cancels


def kappa_of(cells):
    """cells: iterable of (s2_d, s2_x, s2_y), each a variance with ddof = 1 over the 10 pairs of one DUET comparison."""
    num = math.fsum(c[0] for c in cells)
    den = math.fsum(c[1] + c[2] for c in cells)
    return num / den


def wilson(k, n, z=1.959963984540054):
    p = k / n
    d = 1.0 + z * z / n
    c = p + z * z / (2.0 * n)
    r = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))
    return (c - r) / d, (c + r) / d


def pct(sorted_values, p):
    """Linear-interpolation percentile of an ascending list (p in [0,1]); the rule used by the protocol simulation."""
    k = p * (len(sorted_values) - 1)
    lo = int(k)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (k - lo) * (sorted_values[hi] - sorted_values[lo])


def boot_replicate(groups, rng):
    """One bootstrap replicate. groups: one list per session of (abs_err_seq, abs_err_duet) of its valid A/A triples.
    A session with n_h >= 2 triples draws n_h - 1 of them with replacement (same triple for both layouts); a session
    with n_h < 2 keeps its triples unchanged. Returns (sum_seq, sum_duet, number_drawn)."""
    a = b = 0.0
    drawn = 0
    for g in groups:
        n = len(g)
        if n < 2:
            for x, y in g:
                a += x
                b += y
                drawn += 1
        else:
            for _ in range(n - 1):
                x, y = g[rng.randbelow(n)]
                a += x
                b += y
                drawn += 1
    return a, b, drawn


def bootstrap_ln_rho(groups, B=BOOT_B, seed=BOOT_SEED):
    rng = SplitMix64(seed)
    out = []
    for _ in range(B):
        a, b, _n = boot_replicate(groups, rng)
        if a > 0.0 and b > 0.0:
            out.append(math.log(a / b))
    out.sort()
    return out


def rho_intervals(sorted_ln_rho):
    """The two decision intervals and the descriptive 95% interval, on the rho scale."""
    f = math.exp
    return {
        "adv": (f(pct(sorted_ln_rho, ADV_LO_P)), f(pct(sorted_ln_rho, ADV_HI_P))),
        "eq": (f(pct(sorted_ln_rho, EQ_LO_P)), f(pct(sorted_ln_rho, EQ_HI_P))),
        "d95": (f(pct(sorted_ln_rho, 0.025)), f(pct(sorted_ln_rho, 0.975))),
    }


def label_machine(n_aa_valid, adv_interval, eq_interval):
    """Label of one machine, in the order of the protocol table: KHONG DU DU LIEU, EQ, ADV, REV, INC."""
    if n_aa_valid < MIN_AA_FOR_LABEL:
        return "KHÔNG ĐỦ DỮ LIỆU"
    if eq_interval[0] > 1.0 / SESOI and eq_interval[1] < SESOI:
        return "EQ"
    if adv_interval[0] > 1.0:
        return "ADV"
    if adv_interval[1] < 1.0:
        return "REV"
    return "INC"


def outcome_of_label(label):
    return {"ADV": "R-A", "REV": "R-B", "EQ": "R-C", "INC": "R-D", "KHÔNG ĐỦ DỮ LIỆU": "R-D"}[label]


def _median_sorted(s):
    m = len(s)
    return s[m // 2] if m % 2 else (s[m // 2 - 1] + s[m // 2]) / 2.0


def label_usage(idle_s_reads, other_cpu_reads):
    """Usage label of one triple from its four readings (None for NA), in the protocol's order. A missing reading
    gives KHÔNG RÕ whenever it could still change the label (P:163, 'thiếu số thì KHÔNG RÕ'):
      CÓ NGƯỜI if a known idle reading is below 120 s (a missing one can only add to that);
      otherwise KHÔNG RÕ if an idle reading is missing (it might be below 120 s);
      otherwise the median of the four other-process %CPU readings is bounded from below (missing = 0) and from above
      (missing = very large); NỀN BẬN if even the lower bound is at least 100, YÊN if even the upper bound is below 100,
      KHÔNG RÕ if the bounds fall on different sides."""
    idle = list(idle_s_reads)[:N_READS]
    idle += [None] * (N_READS - len(idle))
    cpu = list(other_cpu_reads)[:N_READS]
    cpu += [None] * (N_READS - len(cpu))
    known_idle = [v for v in idle if v is not None]
    if known_idle and min(known_idle) < IDLE_PRESENT_S:
        return "CÓ NGƯỜI"
    if len(known_idle) < N_READS:
        return "KHÔNG RÕ"
    known_cpu = [v for v in cpu if v is not None]
    missing = N_READS - len(known_cpu)
    lower = _median_sorted(sorted(known_cpu + [0.0] * missing))
    upper = _median_sorted(sorted(known_cpu + [1e18] * missing))
    if lower >= BUSY_OTHER_CPU:
        return "NỀN BẬN"
    if upper < BUSY_OTHER_CPU:
        return "YÊN"
    return "KHÔNG RÕ"


# ----------------------------------------------------------------------------------------------------------------
# 5. files: LF writing, hashing, packaging, verification
# ----------------------------------------------------------------------------------------------------------------
def scripts_dir():
    return os.path.dirname(os.path.abspath(__file__))


def topic_dir():
    return os.path.dirname(os.path.dirname(scripts_dir()))                       # research_projects/<topic>


def exp_dir():
    return os.path.dirname(scripts_dir())                                        # 02_experiments


def repo_root():
    return os.path.dirname(os.path.dirname(topic_dir()))


def raw_dir():
    return os.path.join(exp_dir(), "raw")


def rel_repo(path):
    return os.path.relpath(path, repo_root()).replace(os.sep, "/")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_text_lf(path, text):
    """UTF-8, no BOM, LF only. Refuses text that contains a carriage return."""
    if "\r" in text:
        raise ValueError("carriage return in text for %s" % path)
    with open(path, "wb") as f:
        f.write(text.encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())


def jdumps(obj):
    return json.dumps(obj, ensure_ascii=True, sort_keys=False, separators=(",", ":"))


def write_json(path, obj):
    """Write a JSON file atomically: a temporary file in the same folder, fsync, then rename over the target, so that an
    interruption can never leave a half-written file under the real name."""
    tmp = path + ".tmp"
    write_text_lf(tmp, json.dumps(obj, ensure_ascii=True, indent=1) + "\n")
    os.replace(tmp, path)


def hostname_sha256():
    """SHA-256 of the host name (the name itself is never stored; P:621)."""
    return sha256_bytes(platform.node().encode("utf-8"))


def append_jsonl(path, obj, sync=True):
    """Append one complete line in a single write, then fsync (checkpoint rule) unless sync is False."""
    line = jdumps(obj) + "\n"
    with open(path, "ab") as f:
        f.write(line.encode("utf-8"))
        f.flush()
        if sync:
            os.fsync(f.fileno())


def fsync_path(path):
    with open(path, "ab") as f:
        f.flush()
        os.fsync(f.fileno())


def read_jsonl(path):
    """Return (rows, truncated_count). A final line that does not parse (cut mid-write) is dropped and counted."""
    rows, bad = [], 0
    if not os.path.exists(path):
        return rows, bad
    with open(path, "rb") as f:
        data = f.read()
    lines = data.split(b"\n")
    for i, ln in enumerate(lines):
        if not ln.strip():
            continue
        try:
            rows.append(json.loads(ln.decode("utf-8")))
        except (ValueError, UnicodeDecodeError):
            bad += 1
    return rows, bad


def read_jsonl_ex(path):
    """Return (rows, bad_count, bad_only_last): bad lines are those that do not parse; bad_only_last is True when every
    bad line is the last non-empty line of the file (a line cut by an interruption)."""
    rows, bad_idx, n = [], [], 0
    if not os.path.exists(path):
        return rows, 0, True
    with open(path, "rb") as f:
        data = f.read()
    for ln in data.split(b"\n"):
        if not ln.strip():
            continue
        try:
            rows.append(json.loads(ln.decode("utf-8")))
        except (ValueError, UnicodeDecodeError):
            bad_idx.append(n)
        n += 1
    return rows, len(bad_idx), (not bad_idx) or bad_idx == [n - 1]


def script_hashes():
    d = scripts_dir()
    return {n: sha256_file(os.path.join(d, n)) for n in SEVEN_SCRIPTS}


def combined_scripts_hash(hashes=None):
    h = hashes if hashes is not None else script_hashes()
    return sha256_bytes("\n".join("%s %s" % (n, h[n]) for n in SEVEN_SCRIPTS).encode("utf-8"))


def read_scripts_lock():
    """Parse scripts/SCRIPTS_SHA256.txt into {name: hash}; raises if missing or malformed."""
    path = os.path.join(scripts_dir(), SCRIPTS_HASH_FILE)
    out = {}
    with open(path, "rb") as f:
        text = f.read().decode("utf-8")
    for ln in text.split("\n"):
        if not ln.strip():
            continue
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", ln)
        if not m:
            raise ValueError("malformed line in %s: %r" % (SCRIPTS_HASH_FILE, ln[:80]))
        out[m.group(2)] = m.group(1)
    return out


def scripts_lock_report():
    """(ok_count, total, problems). Compares the seven files on disk with SCRIPTS_SHA256.txt."""
    problems = []
    try:
        lock = read_scripts_lock()
    except (OSError, ValueError) as e:
        return 0, len(SEVEN_SCRIPTS), ["cannot read %s: %s" % (SCRIPTS_HASH_FILE, e)]
    now = {}
    ok = 0
    for n in SEVEN_SCRIPTS:
        try:
            now[n] = sha256_file(os.path.join(scripts_dir(), n))
        except OSError as e:
            problems.append("%s: unreadable (%s)" % (n, e))
            continue
        if lock.get(n) == now[n]:
            ok += 1
        else:
            problems.append("%s: hash differs from %s" % (n, SCRIPTS_HASH_FILE))
    extra = sorted(set(lock) - set(SEVEN_SCRIPTS))
    if extra:
        problems.append("unexpected names in %s: %s" % (SCRIPTS_HASH_FILE, ", ".join(extra)))
    return ok, len(SEVEN_SCRIPTS), problems


TEXT_SUFFIXES = (".json", ".jsonl", ".txt")


def pack_folder(folder):
    """Hash every file of a staged folder and write README.txt (full 64-hex values) and SHA256SUMS.txt.
    README.txt lists every file except itself and SHA256SUMS.txt; SHA256SUMS.txt lists every file except itself."""
    for n in ("README.txt", "SHA256SUMS.txt"):
        p = os.path.join(folder, n)
        if os.path.exists(p):
            os.remove(p)
    names = sorted(n for n in os.listdir(folder) if os.path.isfile(os.path.join(folder, n)))
    hashes = {n: sha256_file(os.path.join(folder, n)) for n in names}
    lines = ["H02N1 raw folder %s" % os.path.basename(folder.rstrip("/\\")),
             "Packed %s by the H02N1 measurement scripts. UTF-8, LF, no BOM. SHA-256 of every file (full 64 hex):" % utc_iso()]
    lines += ["%s  %s" % (hashes[n], n) for n in names]
    write_text_lf(os.path.join(folder, "README.txt"), "\n".join(lines) + "\n")
    hashes["README.txt"] = sha256_file(os.path.join(folder, "README.txt"))
    sums = ["%s  %s" % (hashes[n], n) for n in sorted(hashes)]
    write_text_lf(os.path.join(folder, "SHA256SUMS.txt"), "\n".join(sums) + "\n")
    return hashes


def parse_sums(text):
    out = {}
    for ln in text.split("\n"):
        if not ln.strip():
            continue
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", ln)
        if not m:
            raise ValueError("malformed SHA256SUMS line %r" % ln[:80])
        out[m.group(2)] = m.group(1)
    return out


REQUIRED = {
    "state": ("state.json", "cmd_outputs.txt", "README.txt", "SHA256SUMS.txt"),
    "ic": ("ic_result.json", "calibration.json", "trials.jsonl", "README.txt", "SHA256SUMS.txt"),
    "sess": ("session.json", "schedule.json", "trials.jsonl", "triples.jsonl", "diag.jsonl", "ledger.jsonl",
             "README.txt", "SHA256SUMS.txt"),
}
SESSION_JSON_KEYS = ("machine", "k", "seed", "fingerprint", "state_changed", "scripts_sha256", "python_version",
                     "git_commit", "start_utc", "start_local", "status", "reason", "truncated_lines", "started_by",
                     "hostname_sha256")


def folder_kind(name):
    for kind in ("state", "ic", "sess"):
        if name.startswith(kind + "_"):
            return kind
    return None


def verify_folder(folder):
    """Check one raw folder: manifest hashes, set of files, 0 CR bytes, files present, JSON/JSONL parse, schema keys.
    Returns (problems, info). Never computes an error, MAE, rho or any ratio."""
    problems = []
    info = {"files": 0, "valid_triples": None, "aa_valid": None, "status": None}
    name = os.path.basename(folder.rstrip("/\\"))
    kind = folder_kind(name)
    if kind is None:
        return ["folder name %r does not start with state_, ic_ or sess_" % name], info
    sums_path = os.path.join(folder, "SHA256SUMS.txt")
    if not os.path.exists(sums_path):
        return ["SHA256SUMS.txt missing"], info
    try:
        with open(sums_path, "rb") as f:
            manifest = parse_sums(f.read().decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        return ["SHA256SUMS.txt unreadable: %s" % e], info
    present = sorted(n for n in os.listdir(folder) if os.path.isfile(os.path.join(folder, n)))
    for n in REQUIRED[kind]:
        if n not in present:
            problems.append("missing file %s" % n)
    if sorted(set(manifest) | {"SHA256SUMS.txt"}) != present:
        problems.append("files on disk differ from the manifest: disk-only=%s manifest-only=%s" % (
            sorted(set(present) - set(manifest) - {"SHA256SUMS.txt"}), sorted(set(manifest) - set(present))))
    ok = 0
    for n, h in manifest.items():
        p = os.path.join(folder, n)
        if os.path.exists(p) and sha256_file(p) == h:
            ok += 1
        else:
            problems.append("hash mismatch or missing: %s" % n)
    info["files"] = ok
    for n in present:
        if n.endswith(TEXT_SUFFIXES):
            with open(os.path.join(folder, n), "rb") as f:
                data = f.read()
            if b"\r" in data:
                problems.append("carriage return byte in %s" % n)
            if data.startswith(b"\xef\xbb\xbf"):
                problems.append("BOM in %s" % n)
    if "README.txt" in present and "README.txt" in manifest:
        with open(os.path.join(folder, "README.txt"), "rb") as f:
            rd = f.read().decode("utf-8", "replace")
        for n, h in manifest.items():
            if n != "README.txt" and h not in rd:
                problems.append("README.txt lacks the full hash of %s" % n)
    try:
        if kind == "sess":
            with open(os.path.join(folder, "session.json"), "rb") as f:
                sj = json.loads(f.read().decode("utf-8"))
            for key in SESSION_JSON_KEYS:
                if key not in sj:
                    problems.append("session.json lacks key %s" % key)
            info["status"] = sj.get("status")
            if not re.fullmatch(r"[0-9a-f]{64}", str(sj.get("hostname_sha256", ""))):
                problems.append("session.json hostname_sha256 is not a 64-hex SHA-256")
            trip, bad_tr, last_tr = read_jsonl_ex(os.path.join(folder, "triples.jsonl"))
            total_bad = 0
            for n in ("triples.jsonl", "trials.jsonl", "diag.jsonl"):
                _r, nb, only_last = read_jsonl_ex(os.path.join(folder, n))
                total_bad += nb
                if nb > 1 or not only_last:
                    problems.append("%s has %d unparsable line(s), not only a cut last line" % (n, nb))
            if total_bad != sj.get("truncated_lines", 0):
                problems.append("unparsable last lines (%d) differ from truncated_lines in session.json (%s)" % (total_bad, sj.get("truncated_lines")))
            info["valid_triples"] = sum(1 for t in trip if t.get("valid"))
            info["aa_valid"] = sum(1 for t in trip if t.get("valid") and t.get("kind") == "aa")
            if sj.get("status") != "INTEGRITY-VOID" and "valid_triples" in sj and sj["valid_triples"] != info["valid_triples"]:
                problems.append("session.json says %s valid triples, triples.jsonl has %d" % (sj["valid_triples"], info["valid_triples"]))
            m = re.fullmatch(r"sess_([a-z0-9]+)_(\d+)_(\d{8}T\d{6}Z)", name)
            if not m:
                problems.append("folder name does not match sess_<machine>_<kk>_<UTC>")
            elif sj.get("machine") != m.group(1) or sj.get("k") != int(m.group(2)):
                problems.append("session.json machine/k differ from the folder name")
            json.loads(open(os.path.join(folder, "schedule.json"), "rb").read().decode("utf-8"))
            led, bad_led = read_jsonl(os.path.join(folder, "ledger.jsonl"))
            if bad_led:
                problems.append("ledger.jsonl has %d unparsable lines" % bad_led)
            mine = [r for r in led if r.get("event") == "STATUS" and r.get("k") == sj.get("k")]
            if not mine:
                problems.append("ledger copy has no STATUS line for session %s" % sj.get("k"))
            else:
                last = mine[-1]
                if last.get("status") != sj.get("status") or last.get("valid_triples") != sj.get("valid_triples"):
                    problems.append("ledger copy says %s with %s valid triples, session.json says %s with %s" % (
                        last.get("status"), last.get("valid_triples"), sj.get("status"), sj.get("valid_triples")))
        elif kind == "ic":
            with open(os.path.join(folder, "ic_result.json"), "rb") as f:
                ir = json.loads(f.read().decode("utf-8"))
            for key in ("machine", "items", "passed", "pass", "data_counted", "calibration_sha256", "hostname_sha256"):
                if key not in ir:
                    problems.append("ic_result.json lacks key %s" % key)
            info["status"] = "PASS" if ir.get("pass") else "FAIL"
            with open(os.path.join(folder, "calibration.json"), "rb") as f:
                cal = json.loads(f.read().decode("utf-8"))
            if sha256_file(os.path.join(folder, "calibration.json")) != ir.get("calibration_sha256"):
                problems.append("calibration.json hash differs from ic_result.json")
            _r, b2 = read_jsonl(os.path.join(folder, "trials.jsonl"))
            if b2:
                problems.append("trials.jsonl has %d unparsable lines" % b2)
            if "workloads" not in cal:
                problems.append("calibration.json lacks workloads")
        else:
            with open(os.path.join(folder, "state.json"), "rb") as f:
                st = json.loads(f.read().decode("utf-8"))
            for key in ("machine", "class", "fingerprint", "commands", "hostname_sha256"):
                if key not in st:
                    problems.append("state.json lacks key %s" % key)
            info["status"] = st.get("class")
    except (OSError, ValueError, UnicodeDecodeError) as e:
        problems.append("schema check failed: %s" % e)
    return problems, info


def committed_report(name, manifest_names, in_head, blob_hash_ok, sums_in_head):
    """Pure function behind `04_verify_raw.py --committed`: returns (ok, text).
    manifest_names: names listed in SHA256SUMS.txt; in_head: set of those present in HEAD;
    blob_hash_ok: set of those whose blob hash equals the manifest hash."""
    n = len(manifest_names)
    k_in = sum(1 for x in manifest_names if x in in_head)
    k_ok = sum(1 for x in manifest_names if x in blob_hash_ok)
    ok = k_in == n and k_ok == n and sums_in_head
    if ok:
        return True, "COMMITTED %s: %d/%d manifest files in HEAD, %d/%d blob hashes match, SHA256SUMS.txt in HEAD: yes" % (
            name, k_in, n, k_ok, n)
    missing = [x for x in manifest_names if x not in in_head]
    return False, "COMMIT INCOMPLETE %s: %d/%d manifest files in HEAD, %d/%d blob hashes match, SHA256SUMS.txt in HEAD: %s; missing: %s" % (
        name, k_in, n, k_ok, n, "yes" if sums_in_head else "no", ", ".join(missing) if missing else "none")


# ----------------------------------------------------------------------------------------------------------------
# 6. machine reads: commands, power, load, idle, state
# ----------------------------------------------------------------------------------------------------------------
def run_cmd(argv, timeout=20, env_extra=None):
    """Run a read-only command. Returns (rc, stdout_plus_stderr_bytes, error_text). Never raises."""
    env = dict(os.environ)
    env["LC_ALL"] = "C"
    if env_extra:
        env.update(env_extra)
    try:
        p = subprocess.run(argv, capture_output=True, timeout=timeout, env=env)
        return p.returncode, p.stdout + p.stderr, None
    except subprocess.TimeoutExpired:
        return None, b"", "timeout"
    except (OSError, ValueError) as e:
        return None, b"", "%s: %s" % (type(e).__name__, e)


def crlf_to_lf(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def parse_pmset_batt(text):
    """'AC', 'BATT', 'UPS' or 'NA' from the first line of `pmset -g batt`."""
    first = text.split("\n")[0]
    if "'AC Power'" in first:
        return "AC"
    if "'Battery Power'" in first:
        return "BATT"
    if "'UPS Power'" in first:
        return "UPS"
    return "NA"


def read_power():
    """'AC', 'BATT', 'UPS' or 'NA'. mac: first line of `pmset -g batt`; y545: GetSystemPowerStatus."""
    if sys.platform == "darwin":
        rc, out, err = run_cmd(["pmset", "-g", "batt"], timeout=10)
        if rc != 0:
            return "NA"
        return parse_pmset_batt(out.decode("utf-8", "replace"))
    if sys.platform == "win32":
        try:
            ctypes, wintypes, k32 = _win()

            class SPS(ctypes.Structure):
                _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                            ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                            ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]
            s = SPS()
            if not k32.GetSystemPowerStatus(ctypes.byref(s)):
                return "NA"
            return "AC" if s.ACLineStatus == 1 else ("BATT" if s.ACLineStatus == 0 else "NA")
        except Exception:
            return "NA"
    return "NA"


def read_power_retry(tries=3):
    """A failed read is retried at once (a failure is not a reading); three failures give 'NA'."""
    for _ in range(tries):
        p = read_power()
        if p != "NA":
            return p
    return "NA"


def hid_idle_ns_to_s(ns):
    return ns_to_s(ns)


def parse_hid_idle_ns(out_bytes):
    """HIDIdleTime (nanoseconds) from `ioreg -c IOHIDSystem` output, or None."""
    m = re.search(rb'"HIDIdleTime"\s*=\s*(\d+)', out_bytes)
    return int(m.group(1)) if m else None


def read_idle_s():
    """Seconds since the last key press or mouse move, or None. mac: HIDIdleTime of IOHIDSystem (nanoseconds)."""
    if sys.platform == "darwin":
        rc, out, err = run_cmd(["ioreg", "-c", "IOHIDSystem"], timeout=15)
        if rc != 0:
            return None
        v = parse_hid_idle_ns(out)
        return None if v is None else hid_idle_ns_to_s(v)
    if sys.platform == "win32":
        try:
            ctypes, wintypes, k32 = _win()

            class LII(ctypes.Structure):
                _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
            lii = LII()
            lii.cbSize = ctypes.sizeof(LII)
            if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
                return None
            k32.GetTickCount.restype = ctypes.c_uint
            ms = (k32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF
            return ns_to_s(ms * 1_000_000)
        except Exception:
            return None
    return None


def parse_ps_output(text, skip_pids):
    """Sum of %CPU of every listed process not in skip_pids, and the number at >= 50 %CPU. Input: `ps -A -o pid=,pcpu=`."""
    total, busy = 0.0, 0
    for ln in text.split("\n"):
        parts = ln.split()
        if len(parts) != 2:
            continue
        try:
            pid, cpu = int(parts[0]), float(parts[1])
        except ValueError:
            continue
        if pid in skip_pids:
            continue
        total += cpu
        if cpu >= PROC_BUSY_PCT:
            busy += 1
    return round(total, 1), busy


def read_other_cpu(own_pids):
    """(sum of %CPU of every process except ours, number of other processes at >= 50 %CPU) or (None, None).
    mac: `ps -A -o pid=,pcpu=`. No process name is requested or stored. y545: not specified by the protocol -> NA."""
    if sys.platform != "darwin":
        return None, None
    argv = ["ps", "-A", "-o", "pid=,pcpu="]
    try:
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             env=dict(os.environ, LC_ALL="C"))
        out, _ = p.communicate(timeout=15)
        if p.returncode != 0:
            return None, None
        skip = set(own_pids) | {p.pid}
    except (OSError, subprocess.TimeoutExpired):
        return None, None
    return parse_ps_output(out.decode("utf-8", "replace"), skip)


def read_diag(triple_index, read_index, own_pids):
    """One of the four readings of a triple. 'NA' for anything that cannot be read; no process name is stored."""
    power = read_power_retry()
    try:
        load1 = round(os.getloadavg()[0], 3)
    except (OSError, AttributeError):
        load1 = None
    cpu_sum, n_busy = read_other_cpu(own_pids)
    idle = read_idle_s()
    na = "NA"
    return {"triple": triple_index, "read": read_index, "utc": utc_iso(), "power": power,
            "load1": load1 if load1 is not None else na,
            "other_cpu_pct_sum": cpu_sum if cpu_sum is not None else na,
            "n_other_ge50": n_busy if n_busy is not None else na,
            "idle_s": round(idle, 3) if idle is not None else na}


def keep_awake_start():
    """Ask the OS not to sleep for the lifetime of this process (no setting is changed). Returns a handle or None."""
    if sys.platform == "darwin":
        try:
            p = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        except OSError:
            return None
        time.sleep(0.3)
        return p if p.poll() is None else None
    if sys.platform == "win32":
        try:
            ctypes, wintypes, k32 = _win()
            r = k32.SetThreadExecutionState(0x80000000 | 0x00000001)       # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
            return "es_continuous" if r else None
        except Exception:
            return None
    return None


def keep_awake_stop(handle):
    if hasattr(handle, "terminate"):
        try:
            handle.terminate()
        except OSError:
            pass


def py_ok():
    return sys.version_info >= (3, 10) and struct.calcsize("P") * 8 == 64


def os_version():
    if sys.platform == "darwin":
        return platform.mac_ver()[0] or "NA"
    return platform.version()


def win_pin_cpus(n_logical):
    """Two logical CPUs of two different physical cores: 4 and 8 of 12 (assumption UNVERIFIED on the machine);
    any other count: the even indices nearest n/3 and 2n/3."""
    if n_logical == WIN_DEFAULT_LOGICAL:
        return [4, 8]

    def even_near(v):
        c = int(round(v))
        return c if c % 2 == 0 else c - 1
    return [even_near(n_logical / 3.0), even_near(2.0 * n_logical / 3.0)]


# --- state check ------------------------------------------------------------------------------------------------
def mac_state_commands():
    return [["sw_vers"], ["sysctl", "-n", "machdep.cpu.brand_string"], ["sysctl", "-n", "hw.ncpu"],
            ["sysctl", "-n", "hw.perflevel0.physicalcpu"], ["sysctl", "-n", "hw.perflevel1.physicalcpu"],
            ["sysctl", "-n", "hw.memsize"], ["pmset", "-g", "batt"], ["pmset", "-g", "therm"], ["pmset", "-g"]]


def win_state_commands():
    ps = ["powershell", "-NoProfile", "-NonInteractive", "-Command"]
    return [["sc.exe", "qc", "DPS"], ["sc.exe", "query", "DPS"], ["sc.exe", "qc", "wuauserv"],
            ["sc.exe", "query", "wuauserv"], ["powercfg", "/getactivescheme"],
            ["powercfg", "/qh", "SCHEME_CURRENT", "SUB_PROCESSOR", "PERFBOOSTMODE"],
            ps + ["Get-MpPreference | Select-Object ScanScheduleDay"],
            ps + ["Get-ScheduledTask -TaskPath '\\Microsoft\\Windows\\Windows Defender\\' | Select-Object TaskName, State"],
            ["reg", "query", "HKLM\\SOFTWARE\\Microsoft\\WindowsUpdate\\UX\\Settings", "/v", "PauseUpdatesExpiryTime"],
            [sys.executable, "-c", "import sys,struct;print(sys.version.split()[0],struct.calcsize('P')*8)"],
            ["git", "--version"]]


def parse_mac_pmset_g(text):
    """Return (lowpowermode, powermode) from `pmset -g` text; powermode 'ABSENT' when the line does not exist."""
    low = None
    power = "ABSENT"
    for ln in text.split("\n"):
        parts = ln.split()
        if len(parts) >= 2 and parts[0] == "lowpowermode":
            low = parts[1]
        if len(parts) >= 2 and parts[0] == "powermode":
            power = parts[1]
    return low, power


def parse_sc_value(text, key):
    m = re.search(r"%s\s*:\s*(\d+)" % re.escape(key), text)
    return int(m.group(1)) if m else None


def parse_boost(text):
    m = re.search(r"Current AC Power Setting Index:\s*(0x[0-9a-fA-F]+)", text)
    return m.group(1).lower() if m else None


def read_machine_state(machine):
    """Read the machine state (read-only commands, no setting changed). Returns a dict with 'commands' (each with the
    SHA-256 of the exact output bytes, then the LF text), 'fields', 'fingerprint', 'class', 'class_detail'."""
    argvs = mac_state_commands() if machine == "mac" else win_state_commands()
    cmds = []
    for argv in argvs:
        rc, out, err = run_cmd(argv, timeout=30)
        text = crlf_to_lf(out.decode("utf-8", "replace"))
        cmds.append({"argv": argv, "rc": rc, "error": err, "bytes": len(out), "sha256_of_exact_bytes": sha256_bytes(out),
                     "text": text, "denied": ("Access is denied" in text)})
    fields = {"python_version": platform.python_version(), "os_version": os_version()}
    unreadable = []
    detail = []
    if machine == "mac":
        by = {" ".join(c["argv"]): c for c in cmds}
        low, powermode = parse_mac_pmset_g(by["pmset -g"]["text"]) if by["pmset -g"]["rc"] == 0 else (None, "ABSENT")
        fields["lowpowermode"] = low if low is not None else "UNREADABLE"
        fields["powermode"] = powermode
        fields["power_source"] = read_power_retry()
        if low is None:
            unreadable.append("lowpowermode")
        elif low != "0":
            detail.append("lowpowermode=%s" % low)
        fp = {"lowpowermode": fields["lowpowermode"], "os_version": fields["os_version"],
              "python_version": fields["python_version"], "scripts_sha256": combined_scripts_hash()}
    else:
        c_qc_dps, c_q_dps = cmds[0], cmds[1]
        c_qc_wu, c_q_wu = cmds[2], cmds[3]
        plan = cmds[4]
        boost = cmds[5]
        scan = cmds[6]
        tasks = cmds[7]
        pause = cmds[8]
        f = fields
        f["dps_start_type"] = parse_sc_value(c_qc_dps["text"], "START_TYPE")
        f["dps_state"] = parse_sc_value(c_q_dps["text"], "STATE")
        f["wuauserv_start_type"] = parse_sc_value(c_qc_wu["text"], "START_TYPE")
        m = re.search(r"GUID:\s*([0-9a-fA-F-]{36})", plan["text"])
        f["power_scheme_guid"] = m.group(1).lower() if m else None
        f["cpu_boost_ac_index"] = parse_boost(boost["text"])
        m = re.search(r"^\s*(\d+)\s*$", scan["text"], re.M)
        f["scan_schedule_day"] = int(m.group(1)) if m else None
        states = re.findall(r"^\S.*?\s+(Ready|Disabled|Running|Queued)\s*$", tasks["text"], re.M)
        f["defender_task_states"] = sorted(set(states)) if states else None
        f["update_pause_expiry"] = ("PRESENT" if "PauseUpdatesExpiryTime" in pause["text"] and "REG_SZ" in pause["text"]
                                    else ("ABSENT" if pause["rc"] not in (None, 0) else None))
        for key in ("dps_start_type", "dps_state", "wuauserv_start_type", "power_scheme_guid", "cpu_boost_ac_index",
                    "scan_schedule_day", "defender_task_states", "update_pause_expiry"):
            if f[key] is None:
                unreadable.append(key)
        if f["dps_start_type"] == 4 or f["dps_state"] == 1:
            detail.append("DPS stopped or disabled")
        if f["wuauserv_start_type"] == 4:
            detail.append("wuauserv disabled")
        if f["cpu_boost_ac_index"] == "0x00000000":
            detail.append("cpu boost off on AC")
        if f["scan_schedule_day"] == 8:
            detail.append("Defender ScanScheduleDay=8")
        if f["defender_task_states"] and "Disabled" in f["defender_task_states"]:
            detail.append("Defender task disabled")
        if f["update_pause_expiry"] == "PRESENT":
            detail.append("updates paused")
        for c in cmds:
            if c["denied"]:
                unreadable.append("access denied: " + c["argv"][0])
        fp = {"dps_start_type": f["dps_start_type"], "wuauserv_start_type": f["wuauserv_start_type"],
              "power_scheme_guid": f["power_scheme_guid"], "cpu_boost_ac_index": f["cpu_boost_ac_index"],
              "scan_schedule_day": f["scan_schedule_day"], "defender_task_states": f["defender_task_states"],
              "update_pause_expiry": f["update_pause_expiry"], "os_version": f["os_version"],
              "python_version": f["python_version"], "scripts_sha256": combined_scripts_hash()}
    if unreadable:
        cls = "UNREADABLE-FIELDS (%s)" % ", ".join(sorted(set(unreadable)))
    elif detail:
        cls = "MODIFIED (%s)" % ", ".join(detail)
    else:
        cls = "DEFAULT"
    return {"machine": machine, "utc": utc_iso(), "fields": fields, "fingerprint": fp, "class": cls, "commands": cmds}


def fingerprint_changes(reference, now):
    """Names of fingerprint fields that differ from the reference fingerprint."""
    return sorted(k for k in set(reference) | set(now) if reference.get(k) != now.get(k))


def calibration_drift(machine, cal, fingerprint):
    """Method-relevant state fields that differ between the instrument check that made the calibration and now (P:105-107):
    OS version and Python version on both machines, the CPU boost index on the Y545. Empty list: the next session may run;
    the session then carries state_changed = 1 when the state differs from the first session's fingerprint."""
    ref = (cal or {}).get("fingerprint") or {}
    return [f for f in METHOD_FIELDS[machine] if ref.get(f) != fingerprint.get(f)]


METHOD_FIELDS = {"mac": ("os_version", "python_version"),
                 "y545": ("os_version", "python_version", "cpu_boost_ac_index")}


# ----------------------------------------------------------------------------------------------------------------
# 7. staging folder, ledger, lock, recovery
# ----------------------------------------------------------------------------------------------------------------
def staging_root():
    return os.path.join(os.path.expanduser("~"), ".h02n1_staging")


def ensure_staging():
    os.makedirs(staging_root(), exist_ok=True)
    probe = os.path.join(staging_root(), ".write_probe")
    with open(probe, "wb") as f:
        f.write(b"x")
    os.remove(probe)
    return staging_root()


def ledger_path():
    return os.path.join(staging_root(), "ledger.jsonl")


def ledger_read(machine=None):
    rows, _bad = read_jsonl(ledger_path())
    return [r for r in rows if machine is None or r.get("machine") == machine]


def ledger_append(machine, event, **fields):
    ensure_staging()
    rows, _ = read_jsonl(ledger_path())
    row = {"seq": len(rows) + 1, "utc": utc_iso(), "machine": machine, "event": event}
    row.update(fields)
    append_jsonl(ledger_path(), row)
    return row


def pid_alive(pid):
    if pid is None or pid <= 0:
        return False
    if sys.platform == "win32":
        try:
            ctypes, wintypes, k32 = _win()
            h = k32.OpenProcess(0x1000, False, pid)
            if not h:
                return False
            code = ctypes.c_ulong()
            k32.GetExitCodeProcess(h, ctypes.byref(code))
            k32.CloseHandle(h)
            return code.value == 259
        except Exception:
            return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def lock_path():
    return os.path.join(staging_root(), "lock")


def lock_read():
    try:
        with open(lock_path(), "rb") as f:
            return json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError):
        return None


def lock_acquire(machine, kind):
    """Create the lock file exclusively. Returns (True, info) or (False, reason). A lock whose pid is dead is stale and is
    replaced (the interrupted session it belonged to must already have been packaged by recover())."""
    ensure_staging()
    for _ in range(2):
        try:
            fd = os.open(lock_path(), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            cur = lock_read()
            if cur and pid_alive(cur.get("pid")) and cur.get("pid") != os.getpid():
                return False, "lock held by pid %s (%s)" % (cur.get("pid"), cur.get("kind"))
            try:
                os.remove(lock_path())
            except OSError:
                pass
            continue
        with os.fdopen(fd, "wb") as f:
            f.write(json.dumps({"pid": os.getpid(), "machine": machine, "kind": kind, "utc": utc_iso()}).encode("utf-8"))
        return True, "lock acquired"
    return False, "could not take the lock"


def lock_release():
    cur = lock_read()
    if cur and cur.get("pid") == os.getpid():
        try:
            os.remove(lock_path())
        except OSError:
            pass


def lock_held_by_parent():
    cur = lock_read()
    return bool(cur) and cur.get("pid") == os.getppid() and pid_alive(cur.get("pid"))


def ledger_summary(machine):
    """Everything the cadence and stop rules need, read from the ledger (never from data)."""
    rows = ledger_read(machine)
    started = [r for r in rows if r["event"] == "STARTED"]
    status = {r["k"]: r for r in rows if r["event"] == "STATUS"}
    complete = sum(1 for r in status.values() if r.get("status") == "COMPLETE")
    ic_start = [r for r in rows if r["event"] == "IC" and r.get("phase") == "START" and r.get("counted")]
    ic_res = [r for r in rows if r["event"] == "IC" and r.get("phase") == "RESULT"]
    last_end = None
    for r in rows:
        if r["event"] == "STATUS" and r.get("end_epoch_ns") is not None:
            last_end = max(last_end or 0, r["end_epoch_ns"])
    today = local_date_str()
    first_start = min((r["start_epoch_ns"] for r in started if r.get("start_epoch_ns")), default=None)
    ordered = sorted(rows, key=lambda r: r["seq"])
    # P:604-605: three REFUSED (method) in a row stop the machine; it stays stopped until the one allowed fix, whose last step is a passing
    # instrument check. Read forwards: before the stop, a session or a refusal of the other kind ends the row; once stopped, nothing but a
    # passing instrument check lifts it (the refusal that the stop itself causes is of the other kind and must not lift it).
    consecutive_method, method_stop = 0, False
    for r in ordered:
        if r["event"] == "REFUSED" and r.get("type") == "method":
            consecutive_method += 1
            if consecutive_method >= 3:
                method_stop = True
        elif r["event"] in ("STARTED", "STATUS", "REFUSED"):
            if not method_stop:
                consecutive_method = 0
        elif r["event"] == "IC" and r.get("phase") == "RESULT" and r.get("passed") is True:
            consecutive_method, method_stop = 0, False
    valids = [status[k].get("valid_triples", 0) for k in sorted(status)]
    tech_low = len(valids) >= 2 and valids[-1] < TECH_STOP_VALID and valids[-2] < TECH_STOP_VALID
    return {"rows": rows, "n_started": len(started), "next_k": (max((r["k"] for r in started), default=0) + 1),
            "n_complete": complete, "n_ic_counted": len(ic_start), "ic_results": ic_res,
            "last_end_epoch_ns": last_end, "started_today": sum(1 for r in started if r.get("local_date") == today),
            "first_start_epoch_ns": first_start, "consecutive_method_refusals": consecutive_method,
            "method_stop": method_stop, "tech_stop_valid": tech_low, "started": started, "status": status}


def stop_reason(machine, now_epoch_ns):
    """Reason the machine's session series is over under the stop rule, or None."""
    s = ledger_summary(machine)
    if s["n_complete"] >= TARGET_COMPLETE:
        return "stop rule: %d COMPLETE sessions reached" % s["n_complete"]
    if s["n_started"] >= MAX_SESSIONS:
        return "stop rule: %d STARTED lines in the ledger" % s["n_started"]
    if s["first_start_epoch_ns"] is not None and now_epoch_ns - s["first_start_epoch_ns"] > MAX_DAYS * 86400 * SEC:
        return "stop rule: more than %d days since the first counted session" % MAX_DAYS
    if s["tech_stop_valid"]:
        return "technical stop: two consecutive sessions with fewer than %d valid triples of %d" % (TECH_STOP_VALID, TRIPLES_PER_SESSION)
    if s["method_stop"]:
        return "technical stop: 3 consecutive REFUSED (method); only the fix of P:605, ending in a passing instrument check, lifts it"
    return None


def cadence_problem(machine, now_epoch_ns):
    s = ledger_summary(machine)
    if s["started_today"] >= MAX_PER_DAY:
        return "already %d sessions started today (limit %d)" % (s["started_today"], MAX_PER_DAY)
    if s["last_end_epoch_ns"] is not None and now_epoch_ns - s["last_end_epoch_ns"] < MIN_GAP_NS:
        wait_min = (MIN_GAP_NS - (now_epoch_ns - s["last_end_epoch_ns"])) // (60 * SEC) + 1
        return "less than 60 minutes since the previous session ended (about %d more minutes)" % wait_min
    return None


def stage_dir_names():
    root = staging_root()
    if not os.path.isdir(root):
        return []
    return sorted(n for n in os.listdir(root) if os.path.isdir(os.path.join(root, n)) and folder_kind(n))


def copy_to_raw(staged, name):
    """Copy a packed folder into raw/<name>, never overwriting, and re-hash the copy. Returns (ok, message)."""
    dest = os.path.join(raw_dir(), name)
    if os.path.exists(dest):
        return False, "raw/%s already exists; refusing to overwrite" % name
    os.makedirs(raw_dir(), exist_ok=True)
    shutil.copytree(staged, dest)
    problems, _info = verify_folder(dest)
    if problems:
        return False, "copy to raw/%s failed verification: %s" % (name, "; ".join(problems))
    return True, dest


def printed_commit_lines(name):
    rel = "research_projects/%s/02_experiments/raw/%s" % (PROJECT, name)
    py = "python" if sys.platform == "win32" else "python3"
    return ["git add -f -- %s" % rel,
            'git commit -m "H02N1 raw: %s" -- %s' % (name, rel),
            "%s research_projects/%s/02_experiments/scripts/04_verify_raw.py --committed %s" % (py, PROJECT, rel),
            "git push origin main"]


def git_head_commit():
    rc, out, _ = run_cmd(["git", "-C", repo_root(), "rev-parse", "HEAD"], timeout=10)
    return out.decode("utf-8", "replace").strip() if rc == 0 else "NA"


def _stamp_epoch_ns(stamp):
    return calendar.timegm(time.strptime(stamp, "%Y%m%dT%H%M%SZ")) * SEC


def _read_json_quiet(path):
    try:
        with open(path, "rb") as f:
            return json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def _write_ledger_copy(stage_path, machine):
    with open(os.path.join(stage_path, "ledger.jsonl"), "wb") as f:
        for r in ledger_read(machine):
            f.write((jdumps(r) + "\n").encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())


def _count_cut_lines(stage_path):
    return sum(read_jsonl_ex(os.path.join(stage_path, n))[1] for n in ("triples.jsonl", "trials.jsonl", "diag.jsonl"))


def package_session(stage_path, status, reason, valid, aa_valid, ledger_machine, k, end_epoch_ns):
    """Finish a staged session folder: final status in session.json, ledger copy, hashes, verify, copy to raw, STATUS line.
    Used by 03_session.py at the end and by recover() for an interrupted session."""
    sj_path = os.path.join(stage_path, "session.json")
    with open(sj_path, "rb") as f:
        sj = json.loads(f.read().decode("utf-8"))
    sj["status"] = status
    sj["reason"] = reason
    sj["valid_triples"] = valid
    sj["valid_aa_triples"] = aa_valid
    sj["end_utc"] = utc_iso()
    sj["end_local"] = local_iso()
    sj["end_epoch_ns"] = end_epoch_ns
    sj["truncated_lines"] = _count_cut_lines(stage_path)
    sj["scripts_sha256_end"] = script_hashes()
    sj.setdefault("hostname_sha256", hostname_sha256())
    write_json(sj_path, sj)
    name = os.path.basename(stage_path.rstrip("/\\"))
    ledger_append(ledger_machine, "STATUS", k=k, dir=name, status=status, reason=reason, valid_triples=valid,
                  valid_aa_triples=aa_valid, end_epoch_ns=end_epoch_ns)
    _write_ledger_copy(stage_path, ledger_machine)
    pack_folder(stage_path)
    problems, _info = verify_folder(stage_path)
    if problems and status != "INTEGRITY-VOID":
        sj["status"] = "INTEGRITY-VOID"
        sj["reason"] = "verification of the packed folder failed: " + "; ".join(problems)[:300]
        sj["valid_triples"] = 0
        sj["valid_aa_triples"] = 0
        write_json(sj_path, sj)
        ledger_append(ledger_machine, "STATUS", k=k, dir=name, status="INTEGRITY-VOID", reason=sj["reason"],
                      valid_triples=0, valid_aa_triples=0, end_epoch_ns=end_epoch_ns)
        _write_ledger_copy(stage_path, ledger_machine)
        pack_folder(stage_path)
        status = "INTEGRITY-VOID"
    open(os.path.join(staging_root(), name + ".FINALIZED"), "wb").close()
    ok, msg = copy_to_raw(stage_path, name)
    return status, ok, msg, name


def rebuild_ledger_if_needed(machine, say=print):
    """P:578, P:720-721: the ledger is rebuilt from the folder names under raw/ and in the staging folder when it lacks a
    session or an instrument-check run that a folder shows; the rebuild is recorded as one REBUILT line followed by the
    lines it creates. Session numbers and the seeds derived from them are therefore never reused. Returns True if it wrote."""
    rows = ledger_read(machine)
    started_k = {r["k"] for r in rows if r["event"] == "STARTED"}
    status_k = {r["k"] for r in rows if r["event"] == "STATUS"}
    ic_started = {r.get("dir") for r in rows if r["event"] == "IC" and r.get("phase") == "START"}
    ic_result = {r.get("dir") for r in rows if r["event"] == "IC" and r.get("phase") == "RESULT"}
    sess, ics = {}, {}
    for base in (staging_root(), raw_dir()):                  # raw/ last: a packed copy wins over its staging twin
        if not os.path.isdir(base):
            continue
        packed_base = (base == raw_dir())
        for n in sorted(os.listdir(base)):
            path = os.path.join(base, n)
            if not os.path.isdir(path):
                continue
            m = re.fullmatch(r"sess_%s_(\d+)_(\d{8}T\d{6}Z)" % re.escape(machine), n)
            if m:
                sess[int(m.group(1))] = (n, path, packed_base or os.path.exists(os.path.join(staging_root(), n + ".FINALIZED")), m.group(2))
            if re.fullmatch(r"ic_%s_\d{8}T\d{6}Z" % re.escape(machine), n):
                ics[n] = (path, packed_base or os.path.exists(os.path.join(staging_root(), n + ".FINALIZED")))
    miss_s = sorted(k for k in sess if k not in started_k)
    miss_status = sorted(k for k in sess if k not in status_k and sess[k][2])
    miss_ic = sorted(n for n in ics if n not in ic_started)
    miss_ic_res = sorted(n for n in ics if n not in ic_result and ics[n][1])
    if not (miss_s or miss_status or miss_ic or miss_ic_res):
        return False
    ledger_append(machine, "REBUILT", sessions_without_started=miss_s, sessions_without_status=miss_status,
                  ic_without_start=miss_ic, ic_without_result=miss_ic_res,
                  note="ledger lacked these entries; rebuilt from folder names (P:720-721)")
    for k in sorted(set(miss_s) | set(miss_status)):
        n, path, packed, stamp = sess[k]
        sj = _read_json_quiet(os.path.join(path, "session.json")) or {}
        if k in miss_s:
            ledger_append(machine, "STARTED", k=k, dir=n, local_date=str(sj.get("start_local") or stamp)[:10] if sj.get("start_local") else
                          time.strftime("%Y-%m-%d", time.gmtime(_stamp_epoch_ns(stamp) // SEC)),
                          start_epoch_ns=sj.get("start_epoch_ns") or _stamp_epoch_ns(stamp), fingerprint=sj.get("fingerprint") or {},
                          seed=sj.get("seed") or session_seed(machine, k), rebuilt=True)
        if k in set(miss_status) and packed and sj.get("status") not in (None, "RUNNING"):
            ledger_append(machine, "STATUS", k=k, dir=n, status=sj.get("status"), reason=sj.get("reason", ""),
                          valid_triples=sj.get("valid_triples", 0), valid_aa_triples=sj.get("valid_aa_triples", 0),
                          end_epoch_ns=sj.get("end_epoch_ns"), rebuilt=True)
    for n in sorted(set(miss_ic) | set(miss_ic_res)):
        path, packed = ics[n]
        ir = _read_json_quiet(os.path.join(path, "ic_result.json")) or {}
        if n in miss_ic:
            ledger_append(machine, "IC", phase="START", counted=True, dir=n, scripts_combined=ir.get("scripts_combined"), rebuilt=True)
        if n in miss_ic_res and packed:
            ledger_append(machine, "IC", phase="RESULT", counted=True, dir=n, passed=bool(ir.get("pass")),
                          n_passed=ir.get("passed"), failed=ir.get("failed", ["INTERRUPTED"] if not ir.get("pass") else []),
                          scripts_combined=ir.get("scripts_combined"), rebuilt=True)
    say("ledger: rebuilt from folder names (sessions %s, instrument checks %s)" % (miss_s + miss_status, miss_ic + miss_ic_res))
    return True


def _rebuild_session_json(path, name, machine):
    """session.json of an interrupted session that is missing or cut: rebuild what the folder name and the ledger know."""
    m = re.fullmatch(r"sess_([a-z0-9]+)_(\d+)_(\d{8}T\d{6}Z)", name)
    mach, k, stamp = m.group(1), int(m.group(2)), m.group(3)
    row = None
    for r in ledger_read(mach):
        if r["event"] == "STARTED" and r.get("dir") == name:
            row = r
    sj = {"machine": mach, "k": k, "seed": (row or {}).get("seed") or session_seed(mach, k),
          "fingerprint": (row or {}).get("fingerprint") or {}, "state_changed": None, "scripts_sha256": None,
          "python_version": "NA", "git_commit": "NA", "start_utc": stamp, "start_local": "NA", "status": "RUNNING",
          "reason": "", "truncated_lines": 0, "started_by": "NA", "hostname_sha256": hostname_sha256(),
          "start_epoch_ns": (row or {}).get("start_epoch_ns") or _stamp_epoch_ns(stamp), "rebuilt_by_recover": True,
          "recover_note": "session.json was missing or cut; rebuilt from the folder name and the ledger"}
    write_json(os.path.join(path, "session.json"), sj)
    return sj


def recover(machine, say=print):
    """Package every interrupted staged session or IC folder (no FINALIZED marker, owner pid dead). Returns names.
    Survives a missing or cut session.json, a cut last line in any of the three .jsonl files, and stray temporary files."""
    ensure_staging()
    cur = lock_read()
    if cur and pid_alive(cur.get("pid")) and cur.get("pid") != os.getpid() and cur.get("pid") != os.getppid():
        say("recover: a live process holds the lock; nothing touched")
        return []
    rebuild_ledger_if_needed(machine, say)
    packaged = []
    for name in stage_dir_names():
        path = os.path.join(staging_root(), name)
        if os.path.exists(os.path.join(staging_root(), name + ".FINALIZED")):
            continue
        for n in os.listdir(path):
            if n.endswith(".tmp"):
                os.remove(os.path.join(path, n))
        kind = folder_kind(name)
        if kind == "sess":
            if not re.fullmatch(r"sess_([a-z0-9]+)_(\d+)_(\d{8}T\d{6}Z)", name):
                say("recover: skipped %s (name does not match sess_<machine>_<kk>_<UTC>)" % name)
                continue
            sj = _read_json_quiet(os.path.join(path, "session.json"))
            if not isinstance(sj, dict):
                sj = _rebuild_session_json(path, name, machine)
            for n in ("trials.jsonl", "triples.jsonl", "diag.jsonl"):
                if not os.path.exists(os.path.join(path, n)):
                    open(os.path.join(path, n), "wb").close()
            if not isinstance(_read_json_quiet(os.path.join(path, "schedule.json")), dict):
                write_json(os.path.join(path, "schedule.json"), make_schedule(sj.get("seed") or session_seed(sj["machine"], sj["k"]), sj["machine"]))
            rows, bad = read_jsonl(os.path.join(path, "triples.jsonl"))
            valid = sum(1 for t in rows if t.get("valid"))
            aa = sum(1 for t in rows if t.get("valid") and t.get("kind") == "aa")
            last = max([t.get("end_epoch_ns", 0) for t in rows] + [sj.get("start_epoch_ns", 0)])
            start_hashes = sj.get("scripts_sha256")
            if isinstance(start_hashes, dict) and script_hashes() != start_hashes:
                status, reason = "INTEGRITY-VOID", "scripts differ from the hashes recorded at the start of the interrupted session"
                valid, aa = 0, 0
            else:
                status, reason = "PARTIAL", "INTERRUPTED"
            st, ok, msg, nm = package_session(path, status, reason, valid, aa, sj["machine"], sj["k"], last)
            say("recover: packaged %s" % nm)
            say("  status %s; raw copy %s" % (st, "ok" if ok else "FAILED: " + msg))
            for ln in printed_commit_lines(nm):
                say("  " + ln)
            packaged.append(nm)
        elif kind == "ic":
            # an interrupted IC run was already counted by its START ledger line; keep its raw trials as evidence
            ir = _read_json_quiet(os.path.join(path, "ic_result.json"))
            if not isinstance(ir, dict):
                ir = {}
            start_row = None
            for r in ledger_read(machine):
                if r["event"] == "IC" and r.get("phase") == "START" and r.get("dir") == name:
                    start_row = r
            combined = (start_row or {}).get("scripts_combined") or combined_scripts_hash()
            ir.setdefault("machine", machine)
            ir.setdefault("items", {})
            ir["pass"] = False
            ir["passed"] = ir.get("passed", 0)
            ir["status"] = "INTERRUPTED"
            ir["data_counted"] = False
            ir["scripts_combined"] = combined
            ir.setdefault("hostname_sha256", hostname_sha256())
            cal_path = os.path.join(path, "calibration.json")
            if not isinstance(_read_json_quiet(cal_path), dict):
                write_json(cal_path, {"workloads": {}, "note": "interrupted before calibration finished"})
            if not os.path.exists(os.path.join(path, "trials.jsonl")):
                open(os.path.join(path, "trials.jsonl"), "wb").close()
            ir["calibration_sha256"] = sha256_file(cal_path)
            write_json(os.path.join(path, "ic_result.json"), ir)
            pack_folder(path)
            open(os.path.join(staging_root(), name + ".FINALIZED"), "wb").close()
            ok, msg = copy_to_raw(path, name)
            ledger_append(machine, "IC", phase="RESULT", counted=True, dir=name, passed=False, failed=["INTERRUPTED"],
                          scripts_combined=combined)
            say("recover: packaged %s (interrupted instrument check)" % name)
            for ln in printed_commit_lines(name):
                say("  " + ln)
            packaged.append(name)
    cur = lock_read()
    if cur and not pid_alive(cur.get("pid")):
        try:
            os.remove(lock_path())
        except OSError:
            pass
    if not packaged:
        say("recover: nothing pending")
    return packaged


# --- GO.json, instrument-check discovery, calibration --------------------------------------------------------------
def go_json_path():
    return os.path.join(exp_dir(), "GO.json")


def go_json_read():
    """Parse GO.json or return None. Entries are read as top-level keys: ic, sessions (each the code NO-QUESTIONS-1),
    ic_folder, ic_review, ic_review_sha256 (strings)."""
    try:
        with open(go_json_path(), "rb") as f:
            return json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError):
        return None


def ic_gate(machine):
    """P:453: any failed IC closes the machine until an IC passes. The NEWEST counted instrument check of the machine must be
    PASS 14/14 with intact files, run on the scripts that are on disk now. Returns (name, path, ic_result, problems); name is
    None when the gate is closed."""
    d = raw_dir()
    names = []
    if os.path.isdir(d):
        names = sorted(n for n in os.listdir(d) if n.startswith("ic_%s_" % machine) and os.path.isdir(os.path.join(d, n)))
    problems = []
    if not names:
        return None, None, None, ["no instrument check folder for %s" % machine]
    name = names[-1]
    path = os.path.join(d, name)
    ir = _read_json_quiet(os.path.join(path, "ic_result.json"))
    if not isinstance(ir, dict):
        return None, path, None, ["newest instrument check %s has no readable ic_result.json" % name]
    if not (ir.get("pass") is True and ir.get("passed") == 14):
        problems.append("the newest instrument check %s did not pass (%s/14)" % (name, ir.get("passed")))
    vp, _info = verify_folder(path)
    problems += ["%s: %s" % (name, x) for x in vp]
    if ir.get("scripts_combined") != combined_scripts_hash():
        problems.append("%s was run on different scripts than the ones on disk" % name)
    started = [r for r in ledger_read(machine) if r["event"] == "IC" and r.get("phase") == "START"]
    resulted = {r.get("dir") for r in ledger_read(machine) if r["event"] == "IC" and r.get("phase") == "RESULT"}
    for r in started:
        if r.get("dir") not in resulted and r.get("dir") != name:
            problems.append("counted instrument check %s has no result (interrupted; run --recover)" % r.get("dir"))
    return (None if problems else name), path, ir, problems


def latest_ic_pass(machine):
    """(name, path, ic_result) of the newest instrument check if the gate is open, else None."""
    name, path, ir, problems = ic_gate(machine)
    return (name, path, ir) if name else None


def load_calibration(machine):
    """Calibration of the newest passing instrument check. Returns (calibration, ic_folder_name, problems)."""
    name, path, ir, problems = ic_gate(machine)
    if name is None:
        return None, None, problems
    cal_path = os.path.join(path, "calibration.json")
    cal = _read_json_quiet(cal_path)
    if not isinstance(cal, dict):
        return None, name, ["calibration.json unreadable"]
    if sha256_file(cal_path) != ir.get("calibration_sha256"):
        problems.append("calibration.json hash differs from ic_result.json")
    return cal, name, problems


def agreed_code(records):
    """Work-check code shared by every record, or None if a record failed, has no code, or the codes differ. Used for the
    reference trials at 1.05 N_A and 1.5 N_A: a failed trial must give IC5 FAIL, never a crash of a counted run."""
    if not records or any(r.get("status") != "ok" or not r.get("code") for r in records):
        return None
    codes = {r["code"] for r in records}
    return records[0]["code"] if len(codes) == 1 else None


def reference_codes(cal):
    """{(workload, n): code} for every iteration count a session can use (N_A and 1.05 N_A of each workload)."""
    refs = {}
    for w, c in cal["workloads"].items():
        refs[(w, c["n_a"])] = c["code_n_a"]
        refs[(w, c["n_inj"])] = c["code_n_inj"]
    return refs


# ----------------------------------------------------------------------------------------------------------------
# 8. trial runner (parent side) and triple runner
# ----------------------------------------------------------------------------------------------------------------
class WatchdogExpired(Exception):
    pass


class TrialFailure(Exception):
    pass


class Child:
    """One child process of ours. Lines of its output arrive through a queue filled by a reader thread, so that the
    parent can wait with a deadline (never a busy loop, never an unbounded wait)."""

    def __init__(self, argv, env):
        self.argv = argv
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, encoding="utf-8", bufsize=1, env=env)
        self.q = queue.Queue()
        self.extra = []
        self.t_spawn = time.monotonic()
        self.go_deadline = None
        self.last_arrival = None
        self.thread = threading.Thread(target=self._pump, daemon=True)
        self.thread.start()

    def _pump(self):
        try:
            for line in self.proc.stdout:
                self.q.put((time.monotonic(), line.rstrip("\r\n")))      # arrival time travels with the line
        except (OSError, ValueError):
            pass
        finally:
            self.q.put(None)

    def send(self, text):
        try:
            self.proc.stdin.write(text)
            self.proc.stdin.flush()
        except (OSError, ValueError) as e:
            raise TrialFailure("cannot write to child: %s" % e)

    def kill(self):
        try:
            if self.proc.poll() is None:
                self.proc.kill()
        except OSError:
            pass

    def close(self):
        self.kill()
        for stream in (self.proc.stdin, self.proc.stdout):
            try:
                stream.close()
            except (OSError, ValueError):
                pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass


class Runner:
    """Parent-side machinery shared by 02_instrument_check.py and 03_session.py."""

    def __init__(self, machine, clock, watchdog_ns, t0_counting_ns=None, pin_cpus=None):
        self.machine = machine
        self.clock = clock                                    # 'perf_counter_ns' or 'time_ns'
        self.watchdog_ns = watchdog_ns
        self.t0 = t0_counting_ns if t0_counting_ns is not None else sleep_counting_ns()
        self.pin_cpus = pin_cpus                              # None on mac
        self.live = []
        self.seq = 0
        self.child_path = os.path.join(scripts_dir(), "h02n1_child.py")
        self.env = dict(os.environ)
        self.env["PYTHONHASHSEED"] = PYTHONHASHSEED_VALUE

    # -- time and watchdog
    def elapsed_ns(self):
        return sleep_counting_ns() - self.t0

    def check_watchdog(self):
        if gate_watchdog_expired(self.elapsed_ns(), self.watchdog_ns):
            self.kill_all()
            raise WatchdogExpired("session clock reached %s s" % ns_to_s(self.watchdog_ns))

    def kill_all(self):
        for ch in list(self.live):
            ch.kill()

    def read_clock(self):
        return time.perf_counter_ns() if self.clock == "perf_counter_ns" else time.time_ns()

    # -- child protocol
    def argv(self, workload, n, warmup, sub, cpu):
        a = [sys.executable, self.child_path, "--workload", workload, "--n", str(n), "--warmup", str(warmup),
             "--sub", str(sub)]
        if cpu is not None:
            a += ["--cpu", str(cpu)]
        return a

    def spawn(self, workload, n, warmup, sub, cpu):
        self.check_watchdog()
        ch = Child(self.argv(workload, n, warmup, sub, cpu), self.env)
        self.live.append(ch)
        return ch

    def get_line(self, ch, deadline=None):
        """Next output line of a child, or None at end of output. The line must have ARRIVED before the deadline (a
        time.monotonic() value); the default deadline is TRIAL_TIMEOUT_S from now. The wait wakes at most every WAIT_SLICE_S to
        read the session clock. A line that arrived in time but is read late is accepted; one that arrived late is not."""
        if deadline is None:
            deadline = time.monotonic() + TRIAL_TIMEOUT_S
        while True:
            self.check_watchdog()
            remaining = deadline - time.monotonic()
            try:
                item = ch.q.get(timeout=max(0.0, min(remaining, WAIT_SLICE_S)))
            except queue.Empty:
                if remaining <= 0:
                    raise TrialFailure("no line within %d s" % TRIAL_TIMEOUT_S)
                continue
            if item is None:
                return None
            arrival, line = item
            if arrival > deadline:
                raise TrialFailure("line arrived after the %d s limit" % TRIAL_TIMEOUT_S)
            ch.last_arrival = arrival
            return line

    def send_go(self, ch):
        """Send GO and start this child's own 20 s clock (P:444, P:744): the limit runs from the moment GO is sent,
        separately for each child, whatever the order in which the parent later reads their results."""
        ch.send("GO\n")
        ch.go_deadline = time.monotonic() + TRIAL_TIMEOUT_S

    def wait_ready(self, ch):
        deadline = ch.t_spawn + TRIAL_TIMEOUT_S
        while True:
            line = self.get_line(ch, deadline)
            if line is None:
                raise TrialFailure("child ended before READY (exit %s): %s" % (ch.proc.poll(), " | ".join(ch.extra)[:200]))
            if line == "READY":
                return
            ch.extra.append(line)

    def wait_result(self, ch):
        deadline = ch.go_deadline if ch.go_deadline is not None else time.monotonic() + TRIAL_TIMEOUT_S
        while True:
            line = self.get_line(ch, deadline)
            if line is None:
                raise TrialFailure("child ended without a result line (exit %s): %s" % (ch.proc.poll(), " | ".join(ch.extra)[:200]))
            if line.startswith("{"):
                try:
                    return json.loads(line)
                except ValueError:
                    raise TrialFailure("unparsable result line")
            ch.extra.append(line)

    def finish(self, ch):
        try:
            rc = ch.proc.wait(timeout=TRIAL_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise TrialFailure("child did not exit within %d s" % TRIAL_TIMEOUT_S)
        return rc

    def release(self, ch):
        ch.close()
        if ch in self.live:
            self.live.remove(ch)

    def base_record(self, workload, n, warmup, sub, cpu):
        self.seq += 1
        return {"seq": self.seq, "workload": workload, "n": n, "warmup": warmup, "sub": sub, "cpu_req": cpu,
                "parent_launch_ns": time.time_ns()}

    def merge_result(self, rec, res, rc):
        rec.update({"exit_code": rc, "wall_ns": res.get("wall_ns"), "cpu_ns": res.get("cpu_ns"),
                    "subblocks_ns": res.get("subblocks_ns"), "code": res.get("code"),
                    "peak_rss_bytes": res.get("peak_rss_bytes"), "start_perf_ns": res.get("start_perf_ns"),
                    "start_time_ns": res.get("start_time_ns"), "cpu_set_mask": res.get("cpu_set_mask"),
                    "cpu_read_mask": res.get("cpu_read_mask"), "child_pid": res.get("pid")})

    def run_single(self, workload, n, warmup, sub, cpu):
        """One trial in a fresh process. Returns a record; a failed trial has status 'fail' and a reason."""
        rec = self.base_record(workload, n, warmup, sub, cpu)
        ch = None
        try:
            ch = self.spawn(workload, n, warmup, sub, cpu)
            self.wait_ready(ch)
            rec["parent_ready_ns"] = time.time_ns()
            self.send_go(ch)
            rec["parent_go_ns"] = time.time_ns()
            res = self.wait_result(ch)
            rec["parent_done_ns"] = time.time_ns()
            rc = self.finish(ch)
            self.merge_result(rec, res, rc)
            rec["status"] = "ok" if rc == 0 else "fail"
            if rc != 0:
                rec["fail_reason"] = "exit code %s" % rc
        except TrialFailure as e:
            rec["status"] = "fail"
            rec["fail_reason"] = str(e)
            rec["exit_code"] = ch.proc.poll() if ch else None
        finally:
            if ch is not None:
                self.release(ch)
        return rec

    def run_pair(self, workload, n_a, n_b, warmup, sub, cpu_a, cpu_b, spawn_first, go_first, go_delay_s=0.0):
        """Two trials at the same time (DUET). Both children are launched, both must print READY, then both receive GO
        one right after the other (the second after go_delay_s when testing, IC14). Returns (rec_a, rec_b, skew_ns)."""
        recs = {"A": self.base_record(workload, n_a, warmup, sub, cpu_a),
                "B": self.base_record(workload, n_b, warmup, sub, cpu_b)}
        spec = {"A": (n_a, cpu_a), "B": (n_b, cpu_b)}
        kids = {}
        skew = None
        try:
            order = ("A", "B") if spawn_first == "A" else ("B", "A")
            for s in order:
                kids[s] = self.spawn(workload, spec[s][0], warmup, sub, spec[s][1])
            for s in order:
                self.wait_ready(kids[s])
                recs[s]["parent_ready_ns"] = time.time_ns()
            gorder = ("A", "B") if go_first == "A" else ("B", "A")
            self.send_go(kids[gorder[0]])
            recs[gorder[0]]["parent_go_ns"] = time.time_ns()
            if go_delay_s > 0:
                time.sleep(go_delay_s)
            self.send_go(kids[gorder[1]])
            recs[gorder[1]]["parent_go_ns"] = time.time_ns()
            for s in order:
                res = self.wait_result(kids[s])
                recs[s]["parent_done_ns"] = time.time_ns()
                rc = self.finish(kids[s])
                self.merge_result(recs[s], res, rc)
                recs[s]["status"] = "ok" if rc == 0 else "fail"
                if rc != 0:
                    recs[s]["fail_reason"] = "exit code %s" % rc
            key = "start_perf_ns" if self.clock == "perf_counter_ns" else "start_time_ns"
            if recs["A"].get(key) is not None and recs["B"].get(key) is not None:
                skew = abs(recs["B"][key] - recs["A"][key])
        except TrialFailure as e:
            for s in ("A", "B"):
                if recs[s].get("status") != "ok":
                    recs[s]["status"] = "fail"
                    recs[s]["fail_reason"] = str(e)
        finally:
            for ch in kids.values():
                self.release(ch)
        for s in ("A", "B"):
            if "status" not in recs[s]:
                recs[s]["status"] = "fail"
                recs[s]["fail_reason"] = "not completed"
        return recs["A"], recs["B"], skew


def n_for_side(n_a, kind):
    """Iterations of side B: same as A for A/A, 1.05 x for the injected pair, 1.5 x for the IC control."""
    if kind == "aa":
        return n_a
    if kind == "inj":
        return n_a // INJECT_DEN * INJECT_NUM
    if kind == "ctl":
        return n_a // CTL_DEN * CTL_NUM
    raise ValueError(kind)


def run_triple(rt, tindex, plan, kind, n_a, refs, diag_cb, record_cb, R=R_TRIALS, counted=True):
    """Run one triple: the three layouts back to back in the planned order, with the four readings of Appendix B,
    and the voiding rules V1, V2, V3, V4, V5, V7. Returns a dict with 'valid', 'reasons', the durations per layout
    (used by IC10 only) and bookkeeping. It does not compute or print any error, ratio or estimate.
    refs: {(workload, n): reference work-check code}; diag_cb(read_index) -> one diag row; record_cb(rec) stores a trial."""
    workload = plan["workload"]
    sub = n_a // SUBBLOCKS_A
    warm = n_a // WARMUP_DIV
    n_b = n_for_side(n_a, kind)
    pins = rt.pin_cpus
    reasons = []
    power_stop = False
    walls = {l: {"A": [], "B": []} for l in LAYOUTS}
    diag_rows = []
    attempts = skewed = good_pairs = 0
    t_start_epoch = time.time_ns()
    pair0 = clock_pair_ns()

    def check_trial(rec, layout, side, rep, n_expected):
        rec.update({"triple": tindex, "layout": layout, "side": side, "rep": rep, "counted": counted})
        if rec["status"] == "ok":
            ref = refs.get((workload, n_expected))
            if ref is None or rec.get("code") != ref:
                rec["status"] = "fail"
                rec["fail_reason"] = "work-check code differs from the reference"
            elif pins is not None and rec.get("cpu_set_mask") != rec.get("cpu_read_mask"):
                rec["status"] = "fail"
                rec["fail_reason"] = "V5: affinity mask read back differs from the mask set"
        return rec

    def cpu_for(bit):
        return None if pins is None else pins[bit]

    abort = [False]

    def add_reason(msg, hard=False):
        """Soft reasons (V3, V4) void the triple but let it run on, so that every layout is still recorded in full (S2 needs
        the first 10 DUET pairs whatever their skew). Hard reasons (V1, V2, V5) stop the triple at once."""
        if msg not in reasons:
            reasons.append(msg)
        if hard:
            abort[0] = True

    def do_single(layout, side, rep, bit):
        n_run = n_a if side == "A" else n_b
        rec = rt.run_single(workload, n_run, warm, sub, cpu_for(bit))
        rec = check_trial(rec, layout, side, rep, n_run)
        record_cb(rec)
        if rec["status"] == "ok":
            walls[layout][side].append(rec["wall_ns"])
        else:
            add_reason("V5" if str(rec.get("fail_reason", "")).startswith("V5") else "V2: " + str(rec.get("fail_reason")), hard=True)
        return rec["status"] == "ok"

    try:
        diag_rows.append(diag_cb(0))
        if diag_rows[-1]["power"] != "AC":
            add_reason("V1: power reading %s" % diag_rows[-1]["power"], hard=True)
            power_stop = True
        for li, layout in enumerate(plan["layout_order"]):
            if abort[0]:
                break
            if layout == "SEQ":
                first = plan["seq_first"]
                second = "B" if first == "A" else "A"
                bits = plan["seq_cpu_bits"]
                i = 0
                for side in (first, second):
                    for rep in range(R):
                        if not do_single("SEQ", side, rep, bits[i]):
                            break
                        i += 1
                    if abort[0]:
                        break
            elif layout == "RMIT":
                bits = plan["rmit_cpu_bits"]
                i = 0
                for blk in range(R):
                    first = plan["rmit_first"][blk]
                    second = "B" if first == "A" else "A"
                    for side in (first, second):
                        if not do_single("RMIT", side, blk, bits[i]):
                            break
                        i += 1
                    if abort[0]:
                        break
            else:
                for att in range(MAX_DUET_ATTEMPTS):
                    if good_pairs >= R:
                        break
                    if skewed > DUET_EXTRA_PAIRS and attempts >= R:
                        break                       # already void by V3; the first R pairs are on disk (S2), no more are needed
                    sp = plan["duet"][att]
                    cpus = (None, None)
                    if pins is not None:
                        a_bit = sp["cpu_a_bit"]
                        cpus = (pins[a_bit], pins[1 - a_bit])
                    ra, rb, skew = rt.run_pair(workload, n_a, n_b, warm, sub, cpus[0], cpus[1], sp["spawn_first"], sp["go_first"])
                    attempts += 1
                    ok_pair = True
                    for side, rec, n_exp in (("A", ra, n_a), ("B", rb, n_b)):
                        rec = check_trial(rec, "DUET", side, att, n_exp)
                        rec["pair_attempt"] = att
                        rec["skew_ns"] = skew
                        rec["skew_ok"] = (skew is not None and gate_skew_ok(skew))
                        record_cb(rec)
                        if rec["status"] != "ok":
                            ok_pair = False
                            add_reason("V5" if str(rec.get("fail_reason", "")).startswith("V5") else "V2: " + str(rec.get("fail_reason")), hard=True)
                    if not ok_pair:
                        break
                    if skew is not None and gate_skew_ok(skew):
                        good_pairs += 1
                        walls["DUET"]["A"].append(ra["wall_ns"])
                        walls["DUET"]["B"].append(rb["wall_ns"])
                    else:
                        skewed += 1
                if not abort[0]:
                    if skewed > DUET_EXTRA_PAIRS:
                        add_reason("V3: more than %d pairs started more than %d ms apart" % (DUET_EXTRA_PAIRS, SKEW_LIMIT_NS // 1_000_000))
                    elif good_pairs < R:
                        add_reason("V3: fewer than %d good pairs" % R)
            if abort[0]:
                break
            d = diag_cb(li + 1)
            diag_rows.append(d)
            if d["power"] != "AC":
                add_reason("V1: power reading %s" % d["power"], hard=True)
                power_stop = True
    except WatchdogExpired:
        add_reason("V7: session clock")
        rt.kill_all()
        pair1 = clock_pair_ns()
        return {"valid": False, "reasons": reasons, "walls": walls, "diag": diag_rows, "attempts": attempts,
                "skewed": skewed, "power_stop": False, "time_stop": True,
                "v4_diff_ns": v4_sleep_diff_ns(pair0, pair1), "start_epoch_ns": t_start_epoch, "end_epoch_ns": time.time_ns()}
    pair1 = clock_pair_ns()
    v4 = v4_sleep_diff_ns(pair0, pair1)
    if not gate_v4_ok(v4):
        add_reason("V4: machine slept (counter difference %d ns)" % v4)
    return {"valid": not reasons, "reasons": reasons, "walls": walls, "diag": diag_rows, "attempts": attempts,
            "skewed": skewed, "power_stop": power_stop, "time_stop": False, "v4_diff_ns": v4,
            "start_epoch_ns": t_start_epoch, "end_epoch_ns": time.time_ns()}
