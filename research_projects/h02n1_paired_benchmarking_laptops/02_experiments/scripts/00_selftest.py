"""00_selftest.py - self-test of the logic of the H02N1 measurement scripts. It measures nothing on this machine.

What it does: checks estimators on given numbers, t quantiles against the protocol's reference values, the schedule and
seeds, label and usage rules, every gate function on both sides of its threshold, unit conversion, file packaging and
verification on placeholder files in a temporary folder, the ledger rules on a synthetic ledger in a temporary folder, the
text of the git lines and of the --committed report, and that the seven scripts are LF text without the retired
method's folder name. It also builds each of the six workloads and runs one iteration of each, twice, to check that the work-check code is
reproducible; no clock is read around those iterations and no duration is kept.
The last line is SELFTEST OK or SELFTEST FAILED.
"""
import sys

sys.dont_write_bytecode = True

import hashlib
import importlib.util
import json
import math
import os
import statistics
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h02n1_lib as L  # noqa: E402

FAILS = []
COUNT = [0]


def check(name, cond, detail=""):
    COUNT[0] += 1
    if not cond:
        FAILS.append("%s %s" % (name, detail))
        print("FAIL  %s %s" % (name, detail))


def close(a, b, tol):
    return abs(a - b) <= tol


def load_script(fname):
    spec = importlib.util.spec_from_file_location("sc_" + fname.replace(".py", "").replace("-", "_"), os.path.join(L.scripts_dir(), fname))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_constants_and_units():
    check("T0", L.T0_S == 2.0)
    check("R", L.R_TRIALS == 10)
    check("sub-blocks", L.SUBBLOCKS_A == 20 and L.WARMUP_DIV == 4)
    check("inject 1.05", (L.INJECT_NUM, L.INJECT_DEN) == (21, 20) and L.n_for_side(2000, "inj") == 2100)
    check("control 1.5", (L.CTL_NUM, L.CTL_DEN) == (3, 2) and L.n_for_side(2000, "ctl") == 3000)
    check("aa n", L.n_for_side(2000, "aa") == 2000)
    check("skew 40 ms", L.SKEW_LIMIT_NS == 40_000_000)
    check("trial timeout is 20 s, in seconds", L.TRIAL_TIMEOUT_S == 20)
    check("session watchdog 68 min", L.SESSION_WATCHDOG_NS == 68 * 60 * 10**9)
    check("ic watchdog 19 min", L.IC_WATCHDOG_NS == 19 * 60 * 10**9)
    check("V4 limit 0.1 s", L.V4_LIMIT_NS == 100_000_000)
    check("triples per session", L.TRIPLES_PER_SESSION == 15)
    check("bootstrap constants", (L.BOOT_B, L.BOOT_SEED) == (10000, 20261224))
    check("quantile levels", (L.ADV_LO_P, L.ADV_HI_P, L.EQ_LO_P, L.EQ_HI_P) == (0.0125, 0.9875, 0.03, 0.97))
    check("caps", (L.MAX_SESSIONS, L.TARGET_COMPLETE, L.MAX_IC_COUNTED, L.MAX_DAYS, L.MAX_PER_DAY) == (8, 6, 3, 21, 2))
    check("hash seed value", L.PYTHONHASHSEED_VALUE == "0")
    check("ns_to_s", L.ns_to_s(1_000_000_000) == 1.0 and L.ns_to_s(1) == 1e-9 and L.ns_to_s(2_500_000_000) == 2.5)
    check("ns_to_s detects a 1000x slip", L.ns_to_s(1_000_000) == 0.001)
    check("hid idle unit", L.hid_idle_ns_to_s(119_999_999_999) < L.IDLE_PRESENT_S <= L.hid_idle_ns_to_s(120_000_000_000))
    check("parse hid", L.parse_hid_idle_ns(b'  | "HIDIdleTime" = 5000000000\n') == 5_000_000_000 and L.parse_hid_idle_ns(b"x") is None)
    ps = "  1  0.0\n  2 55.5\n  3  44.5\n  4 120.0\n bad line\n"
    check("parse ps", L.parse_ps_output(ps, {3}) == (175.5, 2))
    check("win pin cpus", L.win_pin_cpus(12) == [4, 8] and L.win_pin_cpus(8) == [2, 4])
    check("old-method name is built once", L.old_method_dirname().count("_") == 3 and L.old_method_dirname().startswith("h02_"))


def test_gates():
    n = 1
    check("V4 99999999 ok", L.gate_v4_ok(99_999_999))
    check("V4 100000000 ok (not exceeded)", L.gate_v4_ok(100_000_000))
    check("V4 100000001 void", not L.gate_v4_ok(100_000_001))
    check("V4 negative", L.gate_v4_ok(-99_999_999) and not L.gate_v4_ok(-100_000_001))
    check("skew 40 ms ok", L.gate_skew_ok(40_000_000) and not L.gate_skew_ok(40_000_001))
    w = L.SESSION_WATCHDOG_NS
    check("watchdog below", not L.gate_watchdog_expired(w - 1, w))
    check("watchdog at", L.gate_watchdog_expired(w, w))
    check("watchdog 1000x small clock", not L.gate_watchdog_expired(w // 1000, w))
    check("disk 1 GiB", L.gate_disk_ok(2**30) and not L.gate_disk_ok(2**30 - 1))
    check("IC2", L.gate_ic2(1e-6, True) and not L.gate_ic2(1.1e-6, True) and not L.gate_ic2(1e-9, False))
    check("IC3", L.gate_ic3(20) and not L.gate_ic3(19))
    check("IC4 n", L.gate_ic4_n(100) and not L.gate_ic4_n(80) and not L.gate_ic4_n(110) and L.gate_ic4_n(120))
    check("IC4 time", L.gate_ic4_time(1_600_000_000) and not L.gate_ic4_time(1_599_999_999)
          and L.gate_ic4_time(2_500_000_000) and not L.gate_ic4_time(2_500_000_001))
    check("IC6", L.gate_ic6(0.80) and not L.gate_ic6(0.7999) and L.gate_ic6(1.20) and not L.gate_ic6(1.2001))
    check("IC7", L.gate_ic7(256 * 2**20) and not L.gate_ic7(256 * 2**20 + 1) and not L.gate_ic7(256 * 1024 * 1024 * 1024))
    check("IC8", L.gate_ic8(19) and not L.gate_ic8(18))
    check("IC10 aa", L.gate_ic10_aa(0.80) and not L.gate_ic10_aa(0.799) and L.gate_ic10_aa(1.25) and not L.gate_ic10_aa(1.251))
    check("IC10 inj", L.gate_ic10_inj(1.25) and not L.gate_ic10_inj(1.249) and L.gate_ic10_inj(1.80) and not L.gate_ic10_inj(1.801))
    check("IC11", L.gate_ic11(30 * 10**9) and not L.gate_ic11(30 * 10**9 - 1) and L.gate_ic11(240 * 10**9) and not L.gate_ic11(240 * 10**9 + 1))
    check("IC11 catches a clock 1000x too small", not L.gate_ic11(148_500_000))
    check("IC13", L.gate_ic13(990_000_000) and not L.gate_ic13(989_999_999) and L.gate_ic13(1_250_000_000) and not L.gate_ic13(1_250_000_001))
    check("IC13 catches 1000x slips", not L.gate_ic13(1_000_000) and not L.gate_ic13(1_000_000_000_000))
    check("IC14", L.gate_ic14(180_000_000) and not L.gate_ic14(179_999_999) and L.gate_ic14(400_000_000) and not L.gate_ic14(400_000_001))
    check("IC14 catches a 1000x small reading", not L.gate_ic14(200_000))
    check("COMPLETE rule", L.gate_session_complete(12, 8, True) and not L.gate_session_complete(11, 8, True)
          and not L.gate_session_complete(12, 7, True) and not L.gate_session_complete(15, 10, False))
    del n


def test_t_and_estimators():
    for p, df, ref in ((0.975, 18, 2.1009), (0.80, 18, 0.8620), (0.975, 9, 2.2622), (0.80, 9, 0.8834)):
        q = L.t_quantile(p, df)
        check("t quantile %s df %s" % (p, df), round(q, 4) == ref, "got %.5f want %.4f" % (q, ref))
    check("t cdf symmetry", close(L.t_cdf(-1.3, 7) + L.t_cdf(1.3, 7), 1.0, 1e-12))
    check("t cdf at quantile", close(L.t_cdf(2.2622, 9), 0.975, 2e-5))
    # independent estimator on given numbers
    x = [float(i) for i in range(1, 11)]
    y = [v + 1.0 for v in x]
    e = L.est_independent(x, y)
    se = math.sqrt(statistics.variance(x) / 10 + statistics.variance(y) / 10)
    check("indep theta", close(e["theta"], 1.0, 1e-12))
    check("indep se ddof=1", close(e["se"], se, 1e-12))
    check("indep welch df equal variances", close(e["df"], 18.0, 1e-9))
    check("indep interval", close(e["lo"], 1.0 - 2.1009 * se, 5e-4) and close(e["hi"], 1.0 + 2.1009 * se, 5e-4))
    x2 = [1.0, 2.0, 4.0, 8.0, 9.0, 3.0, 5.0, 7.0, 2.5, 6.0]
    y2 = [3.0, 3.5, 3.1, 2.9, 3.3, 3.0, 3.2, 3.4, 2.8, 3.6]
    e2 = L.est_independent(x2, y2)
    a, b = statistics.variance(x2) / 10, statistics.variance(y2) / 10
    check("welch df unequal variances", close(e2["df"], (a + b) ** 2 / (a * a / 9 + b * b / 9), 1e-9))
    check("indep ddof=0 would differ", abs(e2["se"] - math.sqrt(statistics.pvariance(x2) / 10 + statistics.pvariance(y2) / 10)) > 1e-3)
    d = [1.0, 2.0] * 5
    ep = L.est_paired([0.0] * 10, d)
    sd = statistics.stdev(d)
    check("paired theta", close(ep["theta"], 1.5, 1e-12))
    check("paired se = s_d/sqrt(R), ddof=1", close(ep["se"], sd / math.sqrt(10), 1e-12))
    check("paired df 9", ep["df"] == 9.0)
    check("paired interval", close(ep["hi"] - ep["theta"], 2.2622 * sd / math.sqrt(10), 5e-4))
    xs = [1.0, 2.0] * 5
    ys = [v + 1.5 for v in xs]
    check("paired cancels a shared pattern, independent does not", L.est_paired(xs, ys)["se"] == 0.0 and L.est_independent(xs, ys)["se"] > 0.2)
    wa = [1000.0 * (1.0 + 0.001 * i) for i in range(10)]
    wb = [v * 1.05 for v in wa]
    check("estimate_layout recovers ln 1.05 (SEQ)", close(L.estimate_layout("SEQ", wa, wb)["theta"], math.log(1.05), 1e-12))
    check("estimate_layout recovers ln 1.05 (DUET)", close(L.estimate_layout("DUET", wa, wb)["theta"], math.log(1.05), 1e-12))
    # error measures
    errs = [-0.1, 0.2, -0.3]
    check("MAE divides by n", close(L.mae(errs), 0.2, 1e-12))
    check("RMSE divides by n", close(L.rmse(errs), math.sqrt(0.14 / 3), 1e-12))
    check("rho", close(L.rho_of([1.0, 2.0, 3.0], [1.0, 1.0, 1.0]), 2.0, 1e-12))
    check("kappa", close(L.kappa_of([(1.0, 2.0, 2.0), (3.0, 4.0, 4.0)]), 4.0 / 12.0, 1e-12))
    for (k, n, lo, hi) in ((3, 60, 0.017, 0.137), (15, 30, 0.332, 0.668), (27, 30, 0.744, 0.965), (86, 90, 0.891, 0.983)):
        w = L.wilson(k, n)
        check("wilson %d/%d" % (k, n), round(w[0], 3) == lo and round(w[1], 3) == hi, "got %.4f %.4f" % w)


def test_bootstrap_and_labels():
    groups = [[(1.0, 1.0)] * 5, [(2.0, 1.0)] * 3, [(1.0, 2.0)]]
    rng = L.SplitMix64(L.BOOT_SEED)
    a, b, drawn = L.boot_replicate(groups, rng)
    check("bootstrap draws n_h - 1 per session (5,3 -> 4,2) and keeps n_h < 2", drawn == 4 + 2 + 1, "drawn %d" % drawn)
    check("bootstrap sums", close(a, 4 * 1.0 + 2 * 2.0 + 1.0, 1e-12) and close(b, 4 * 1.0 + 2 * 1.0 + 2.0, 1e-12))
    g2 = [[(float(i + 1), 1.0 + 0.1 * i) for i in range(6)] for _ in range(6)]
    v1 = L.bootstrap_ln_rho(g2, B=200)
    v2 = L.bootstrap_ln_rho(g2, B=200)
    check("bootstrap deterministic and sorted", v1 == v2 and v1 == sorted(v1) and len(v1) == 200)
    check("percentile rule", close(L.pct([0.0, 1.0, 2.0, 3.0, 4.0], 0.5), 2.0, 1e-12) and close(L.pct([0.0, 10.0], 0.0125), 0.125, 1e-12))
    ri = L.rho_intervals(v1)
    check("rho intervals ordered", ri["adv"][0] <= ri["d95"][0] <= ri["d95"][1] <= ri["adv"][1] and ri["eq"][0] >= ri["adv"][0] - 1e-12)
    check("label too few triples", L.label_machine(47, (1.1, 2.0), (1.1, 1.3)) == "KHÔNG ĐỦ DỮ LIỆU")
    check("label EQ first even if ADV interval is above 1", L.label_machine(60, (1.1, 1.2), (0.7, 1.4)) == "EQ")
    check("label EQ bounds are strict (lower)", L.label_machine(60, (0.9, 1.2), (1.0 / 1.5, 1.4)) == "INC")
    check("label EQ bounds are strict (upper)", L.label_machine(60, (0.9, 1.2), (0.7, 1.5)) == "INC")
    check("label ADV", L.label_machine(60, (1.01, 2.5), (0.9, 1.6)) == "ADV")
    check("label ADV needs lower end above 1", L.label_machine(60, (1.0, 2.5), (0.9, 1.6)) == "INC")
    check("label REV", L.label_machine(60, (0.3, 0.99), (0.2, 1.0)) == "REV")
    check("label INC", L.label_machine(48, (0.9, 1.8), (0.8, 1.7)) == "INC")
    check("outcome map", [L.outcome_of_label(x) for x in ("ADV", "REV", "EQ", "INC", "KHÔNG ĐỦ DỮ LIỆU")] == ["R-A", "R-B", "R-C", "R-D", "R-D"])
    check("usage CO NGUOI at 119.999", L.label_usage([119.999, 500, 500, 500], [0, 0, 0, 0]) == "CÓ NGƯỜI")
    check("usage not CO NGUOI at 120", L.label_usage([120, 500, 500, 500], [0, 0, 0, 0]) == "YÊN")
    check("usage NEN BAN median 100", L.label_usage([500] * 4, [100.0, 100.0, 100.0, 0]) == "NỀN BẬN")
    check("usage median below 100", L.label_usage([500] * 4, [99.9, 99.9, 99.9, 0]) == "YÊN")
    check("usage human first", L.label_usage([10, 500, 500, 500], [900] * 4) == "CÓ NGƯỜI")
    check("usage missing", L.label_usage([None] * 4, [0] * 4) == "KHÔNG RÕ" and L.label_usage([500] * 4, [None] * 4) == "KHÔNG RÕ")


def test_rng_seeds_schedule():
    r = L.SplitMix64(0)
    check("splitmix64 known answers (seed 0)", [r.next_u64() for _ in range(3)] == [0xE220A8397B1DCDAF, 0x6E789E6AA1B965F4, 0x06C45D188009454F])
    r = L.SplitMix64(7)
    vals = [r.randbelow(6) for _ in range(600)]
    check("randbelow range and coverage", min(vals) == 0 and max(vals) == 5)
    seeds = {L.session_seed(m, k) for m in ("mac", "y545") for k in range(1, 9)}
    check("16 different session seeds", len(seeds) == 16)
    want = int.from_bytes(hashlib.sha256(b"h02n1|mac|3").digest()[:8], "big")
    check("seed = first 8 bytes of SHA-256 of h02n1|mac|3", L.session_seed("mac", 3) == want)
    s1 = L.make_schedule(L.session_seed("mac", 1), "mac")
    s1b = L.make_schedule(L.session_seed("mac", 1), "mac")
    s2 = L.make_schedule(L.session_seed("mac", 2), "mac")
    check("schedule reproducible from the seed", json.dumps(s1) == json.dumps(s1b))
    check("different seeds give different schedules", json.dumps(s1) != json.dumps(s2))
    ts = s1["triples"]
    check("15 triples", len(ts) == 15 and [t["index"] for t in ts] == list(range(15)))
    for w in L.WORKLOADS:
        mine = [t["kind"] for t in ts if t["workload"] == w]
        check("workload %s has 2 A/A and 1 injected" % w, sorted(mine) == ["aa", "aa", "inj"])
    check("every triple has the three layouts once", all(sorted(t["layout_order"]) == sorted(L.LAYOUTS) for t in ts))
    check("random places present", all(len(t["rmit_first"]) == 10 and len(t["duet"]) == 13 and len(t["seq_cpu_bits"]) == 20 for t in ts))
    check("order of triples is not the construction order", [t["workload"] for t in ts] != [w for w in L.WORKLOADS for _ in range(3)])
    perms = {tuple(t["layout_order"]) for sc in (L.make_schedule(L.session_seed("mac", k), "mac") for k in range(1, 9)) for t in sc["triples"]}
    check("all six layout orders occur over 8 sessions", len(perms) == 6)


def test_command_lines_and_text():
    rt = L.Runner("mac", "perf_counter_ns", L.SESSION_WATCHDOG_NS)
    a = rt.argv("sqlite_agg", 2000, 500, 100, None)
    b = rt.argv("sqlite_agg", 2000, 500, 100, None)
    check("A/A command lines are identical and carry no side label", a == b and not any(x in ("A", "B") for x in a))
    check("child environment sets the hash seed", rt.env.get("PYTHONHASHSEED") == "0")
    lines = L.printed_commit_lines("sess_mac_01_20270101T000000Z")
    base = "research_projects/h02n1_paired_benchmarking_laptops/02_experiments/raw/sess_mac_01_20270101T000000Z"
    check("git line 1", lines[0] == "git add -f -- " + base)
    check("git line 2", lines[1] == 'git commit -m "H02N1 raw: sess_mac_01_20270101T000000Z" -- ' + base)
    check("git line 3", lines[2].endswith("04_verify_raw.py --committed " + base) and lines[2].startswith("python"))
    check("git line 4", lines[3] == "git push origin main")
    names = sorted(["session.json", "schedule.json", "trials.jsonl", "triples.jsonl", "diag.jsonl", "ledger.jsonl", "README.txt"])
    ok, text = L.committed_report("sess_mac_01_20270101T000000Z", names, set(names), set(names), True)
    check("committed report, complete", ok and text == "COMMITTED sess_mac_01_20270101T000000Z: 7/7 manifest files in HEAD, 7/7 blob hashes match, SHA256SUMS.txt in HEAD: yes")
    part = {"session.json", "schedule.json", "README.txt"}
    ok, text = L.committed_report("sess_mac_03_20270103T000000Z", names, part, part, True)
    check("committed report, incomplete", (not ok) and text == "COMMIT INCOMPLETE sess_mac_03_20270103T000000Z: 3/7 manifest files in HEAD, 3/7 blob hashes match, SHA256SUMS.txt in HEAD: yes; missing: diag.jsonl, ledger.jsonl, trials.jsonl, triples.jsonl")
    ok, text = L.committed_report("x", names, set(names), set(names) - {"README.txt"}, True)
    check("committed report, a blob hash differs", not ok)
    ok, text = L.committed_report("x", names, set(names), set(names), False)
    check("committed report, no manifest in HEAD", not ok)


def test_state_parsers():
    # sample strings are written from general knowledge of the commands, NOT captured from the Y545 (UNVERIFIED)
    check("pmset -g parse", L.parse_mac_pmset_g(" sleep                0 (sleep prevented by powerd, caffeinate)\n lowpowermode         0\n") == ("0", "ABSENT"))
    check("pmset -g parse with powermode", L.parse_mac_pmset_g(" lowpowermode 1\n powermode 2\n") == ("1", "2"))
    check("sc START_TYPE", L.parse_sc_value("        START_TYPE         : 2   AUTO_START\n", "START_TYPE") == 2)
    check("sc STATE", L.parse_sc_value("        STATE              : 4  RUNNING\n", "STATE") == 4)
    check("boost index", L.parse_boost("    Current AC Power Setting Index: 0x00000000\n") == "0x00000000")
    check("crlf to lf", L.crlf_to_lf("a\r\nb\rc\n") == "a\nb\nc\n")
    fp1 = {"lowpowermode": "0", "os_version": "15.7.7"}
    fp2 = {"lowpowermode": "1", "os_version": "15.7.7"}
    check("fingerprint changes", L.fingerprint_changes(fp1, fp2) == ["lowpowermode"] and L.fingerprint_changes(fp1, fp1) == [])
    check("method fields", "os_version" in L.METHOD_FIELDS["mac"] and "lowpowermode" not in L.METHOD_FIELDS["mac"]
          and "cpu_boost_ac_index" in L.METHOD_FIELDS["y545"])


MAC_CANNED = {
    "sw_vers": "ProductName:\t\tmacOS\nProductVersion:\t\t15.7.7\nBuildVersion:\t\t24G720\n",
    "sysctl -n machdep.cpu.brand_string": "Apple M3 Pro\n", "sysctl -n hw.ncpu": "11\n",
    "sysctl -n hw.perflevel0.physicalcpu": "5\n", "sysctl -n hw.perflevel1.physicalcpu": "6\n",
    "sysctl -n hw.memsize": "19327352832\n",
    "pmset -g batt": "Now drawing from 'AC Power'\n -InternalBattery-0 (id=1234567)\t100%; charged; 0:00 remaining present: true\n",
    "pmset -g therm": "Note: No thermal warning level has been recorded\n",
    "pmset -g": " sleep                0 (sleep prevented by powerd, caffeinate)\n lowpowermode         0\n",
}
WIN_CANNED = {
    "sc.exe qc DPS": "[SC] QueryServiceConfig SUCCESS\r\n\r\nSERVICE_NAME: DPS\r\n        TYPE               : 20  WIN32_SHARE_PROCESS\r\n        START_TYPE         : 2   AUTO_START\r\n",
    "sc.exe query DPS": "SERVICE_NAME: DPS\r\n        TYPE               : 20  WIN32_SHARE_PROCESS\r\n        STATE              : 4  RUNNING\r\n",
    "sc.exe qc wuauserv": "SERVICE_NAME: wuauserv\r\n        START_TYPE         : 3   DEMAND_START\r\n",
    "sc.exe query wuauserv": "SERVICE_NAME: wuauserv\r\n        STATE              : 1  STOPPED\r\n",
    "powercfg /getactivescheme": "Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced)\r\n",
    "powercfg /qh SCHEME_CURRENT SUB_PROCESSOR PERFBOOSTMODE": "    Current AC Power Setting Index: 0x00000002\r\n",
    "scan": "ScanScheduleDay\r\n---------------\r\n              0\r\n",
    "tasks": "TaskName                                 State\r\n--------                                 -----\r\nWindows Defender Cache Maintenance       Ready\r\nWindows Defender Scheduled Scan          Ready\r\n",
    "reg": "ERROR: The system was unable to find the specified registry key or value.\r\n",
}


def canned_runner(machine, over=None):
    over = over or {}

    def run(argv, timeout=20, env_extra=None):
        key = " ".join(argv)
        if machine == "mac":
            tab = dict(MAC_CANNED, **over)
            if key in tab:
                return 0, tab[key].encode(), None
            return 0, b"", None
        tab = dict(WIN_CANNED, **over)
        if key in tab:
            return 0, tab[key].encode(), None
        if argv[0] == "powershell":
            k = "scan" if "Get-MpPreference" in argv[-1] else "tasks"
            return 0, tab[k].encode(), None
        if argv[0] == "reg":
            code = 0 if "reg" in over else 1
            return code, tab["reg"].encode(), None
        return 0, b"3.11.4 64\r\n", None
    return run


def test_state_read_with_canned_outputs():
    # no command is run: L.run_cmd is replaced by canned text (mac texts follow protocol_evidence/mac_readonly_commands_stdout.txt;
    # the Windows texts are written from general knowledge of the tools and are UNVERIFIED on the Y545)
    real = L.run_cmd
    try:
        L.run_cmd = canned_runner("mac")
        st = L.read_machine_state("mac")
        check("mac state: DEFAULT", st["class"] == "DEFAULT", st["class"])
        check("mac state: powermode ABSENT, lowpowermode 0", st["fields"]["powermode"] == "ABSENT" and st["fields"]["lowpowermode"] == "0")
        check("mac state: every command output keeps its byte hash", all(len(c["sha256_of_exact_bytes"]) == 64 for c in st["commands"]))
        check("mac state: pmset batt text is stored as read (id= line included)", "InternalBattery-0 (id=1234567)" in "".join(c["text"] for c in st["commands"]))
        L.run_cmd = canned_runner("mac", {"pmset -g": " lowpowermode 1\n"})
        st = L.read_machine_state("mac")
        check("mac state: MODIFIED when lowpowermode is 1", st["class"].startswith("MODIFIED") and "lowpowermode=1" in st["class"], st["class"])
        L.run_cmd = canned_runner("mac", {"pmset -g": " sleep 0\n"})
        st = L.read_machine_state("mac")
        check("mac state: UNREADABLE-FIELDS when lowpowermode is missing", st["class"].startswith("UNREADABLE-FIELDS"), st["class"])
        L.run_cmd = canned_runner("y545", {"sc.exe query wuauserv": "STATE : 4  RUNNING\r\n"})
        st = L.read_machine_state("y545")
        f = st["fields"]
        check("y545 state: fields parsed", (f["dps_start_type"], f["dps_state"], f["wuauserv_start_type"], f["cpu_boost_ac_index"], f["scan_schedule_day"]) == (2, 4, 3, "0x00000002", 0), str(f))
        check("y545 state: defender tasks and update pause", f["defender_task_states"] == ["Ready"] and f["update_pause_expiry"] == "ABSENT", str(f))
        check("y545 state: DEFAULT", st["class"] == "DEFAULT", st["class"])
        check("y545 state: CRLF turned into LF in the stored text, hash of the exact bytes kept",
              all("\r" not in c["text"] for c in st["commands"]) and st["commands"][0]["bytes"] > len(st["commands"][0]["text"]))
        L.run_cmd = canned_runner("y545", {"powercfg /qh SCHEME_CURRENT SUB_PROCESSOR PERFBOOSTMODE": "    Current AC Power Setting Index: 0x00000000\r\n",
                                           "sc.exe qc DPS": "START_TYPE : 4 DISABLED\r\n", "reg": "PauseUpdatesExpiryTime    REG_SZ    2027-01-01T00:00:00Z\r\n"})
        st = L.read_machine_state("y545")
        check("y545 state: MODIFIED (boost off, DPS disabled, updates paused)", st["class"].startswith("MODIFIED") and "cpu boost" in st["class"] and "DPS" in st["class"] and "paused" in st["class"], st["class"])
    finally:
        L.run_cmd = real
    check("pmset batt parse", L.parse_pmset_batt("Now drawing from 'AC Power'\n x") == "AC" and L.parse_pmset_batt("Now drawing from 'Battery Power'\n") == "BATT"
          and L.parse_pmset_batt("") == "NA" and L.parse_pmset_batt("Now drawing from 'UPS Power'") == "UPS")


def _folder_without_key(td, name, jfile, key, body, kind):
    d = os.path.join(td, name)
    os.makedirs(d)
    L.write_json(os.path.join(d, jfile), body)
    L.write_text_lf(os.path.join(d, "cmd_outputs.txt"), "$ x\n")
    L.pack_folder(d)
    return d


def _session_folder(td, name, sj, k, status, valid, with_status, ledger_status=None, ledger_valid=None, cut=None):
    d = os.path.join(td, name)
    os.makedirs(d)
    sj = dict(sj, k=k, status=status, valid_triples=valid)
    L.write_json(os.path.join(d, "session.json"), sj)
    L.write_json(os.path.join(d, "schedule.json"), {})
    for n in ("trials.jsonl", "diag.jsonl"):
        L.write_text_lf(os.path.join(d, n), "")
    L.write_text_lf(os.path.join(d, "triples.jsonl"), "")
    for i in range(valid):
        L.append_jsonl(os.path.join(d, "triples.jsonl"), {"triple": i, "valid": True, "kind": "aa"})
    L.write_text_lf(os.path.join(d, "ledger.jsonl"), "")
    if with_status:
        L.append_jsonl(os.path.join(d, "ledger.jsonl"), {"event": "STATUS", "k": k, "status": ledger_status or status,
                                                          "valid_triples": valid if ledger_valid is None else ledger_valid})
    if cut:
        with open(os.path.join(d, cut), "ab") as f:
            f.write(b'{"cut')
    L.pack_folder(d)
    return d


def test_files():
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "a.txt")
        try:
            L.write_text_lf(p, "line\r\n")
            check("write_text_lf refuses CR", False)
        except ValueError:
            check("write_text_lf refuses CR", True)
        L.write_text_lf(p, "line\n")
        check("written bytes are LF", open(p, "rb").read() == b"line\n")
        j = os.path.join(td, "t.jsonl")
        L.append_jsonl(j, {"a": 1})
        L.append_jsonl(j, {"b": "x\r"})
        with open(j, "ab") as f:
            f.write(b'{"c": 1')
        rows, bad = L.read_jsonl(j)
        check("jsonl: CR inside a value is escaped; a cut last line is dropped and counted", len(rows) == 2 and bad == 1 and b"\r" not in open(j, "rb").read())
        # state folder
        d = os.path.join(td, "state_mac_20270101T000000Z")
        os.makedirs(d)
        L.write_json(os.path.join(d, "state.json"), {"machine": "mac", "class": "DEFAULT", "fingerprint": {}, "commands": [],
                                                       "hostname_sha256": L.hostname_sha256()})
        L.write_text_lf(os.path.join(d, "cmd_outputs.txt"), "$ x\n")
        h = L.pack_folder(d)
        check("pack: manifest covers README.txt and the files", sorted(h) == ["README.txt", "cmd_outputs.txt", "state.json"])
        pr, info = L.verify_folder(d)
        check("verify placeholder state folder", pr == [], str(pr))
        sums = open(os.path.join(d, "SHA256SUMS.txt")).read()
        check("manifest lines are '<64 hex>  <name>'", all(len(x.split("  ")[0]) == 64 for x in sums.strip().split("\n")))
        with open(os.path.join(d, "cmd_outputs.txt"), "ab") as f:
            f.write(b"x")
        pr, _ = L.verify_folder(d)
        check("verify detects a changed byte", any("hash mismatch" in x for x in pr))
        L.pack_folder(d)
        with open(os.path.join(d, "cmd_outputs.txt"), "ab") as f:
            f.write(b"\r\n")
        L.pack_folder(d)
        pr, _ = L.verify_folder(d)
        check("verify detects a CR byte even when the hash matches", any("carriage return" in x for x in pr))
        os.remove(os.path.join(d, "cmd_outputs.txt"))
        pr, _ = L.verify_folder(d)
        check("verify detects a missing file", any("missing" in x for x in pr))
        # session folder with placeholder content
        s = os.path.join(td, "sess_mac_01_20270101T000000Z")
        os.makedirs(s)
        sj = {k: "x" for k in L.SESSION_JSON_KEYS}
        sj.update({"machine": "mac", "k": 1, "truncated_lines": 0, "status": "COMPLETE", "valid_triples": 2,
                   "hostname_sha256": L.hostname_sha256()})
        L.write_json(os.path.join(s, "session.json"), sj)
        L.write_json(os.path.join(s, "schedule.json"), {"triples": []})
        L.write_text_lf(os.path.join(s, "trials.jsonl"), "")
        L.append_jsonl(os.path.join(s, "triples.jsonl"), {"triple": 0, "valid": True, "kind": "aa"})
        L.append_jsonl(os.path.join(s, "triples.jsonl"), {"triple": 1, "valid": True, "kind": "inj"})
        L.append_jsonl(os.path.join(s, "triples.jsonl"), {"triple": 2, "valid": False, "kind": "aa"})
        L.write_text_lf(os.path.join(s, "diag.jsonl"), "")
        L.write_text_lf(os.path.join(s, "ledger.jsonl"), "")
        L.append_jsonl(os.path.join(s, "ledger.jsonl"), {"event": "STATUS", "k": 1, "status": "COMPLETE", "valid_triples": 2})
        L.pack_folder(s)
        pr, info = L.verify_folder(s)
        check("verify placeholder session folder counts valid triples", pr == [] and info["valid_triples"] == 2 and info["aa_valid"] == 1, str(pr))
        # C8: the SHA-256 of the host name is in every kind of folder and the host name itself is not
        check("C8 hostname_sha256 is 64 hex and is not the host name", len(L.hostname_sha256()) == 64 and L.hostname_sha256() != L.platform.node())
        check("C8 state folder without hostname_sha256 is refused", any("hostname_sha256" in x for x in L.verify_folder(
            _folder_without_key(td, "state_mac_20270105T000000Z", "state.json", "hostname_sha256", {"machine": "mac", "class": "x", "fingerprint": {}, "commands": []}, "state"))[0]))
        sj2 = dict(sj)
        del sj2["hostname_sha256"]
        check("C8 session folder without hostname_sha256 is refused", any("hostname_sha256" in x for x in L.verify_folder(
            _session_folder(td, "sess_mac_02_20270105T000000Z", sj2, 2, "COMPLETE", 2, with_status=True))[0]))
        # C4/C5c: the ledger copy must agree with session.json; a cut last line is allowed only as the counted cut
        check("C4 ledger copy that contradicts session.json is refused", any("ledger copy says" in x for x in L.verify_folder(
            _session_folder(td, "sess_mac_03_20270105T000000Z", dict(sj, k=3), 3, "COMPLETE", 2, with_status=True, ledger_status="PARTIAL", ledger_valid=1))[0]))
        check("C4 ledger copy without a STATUS line is refused", any("no STATUS line" in x for x in L.verify_folder(
            _session_folder(td, "sess_mac_04_20270105T000000Z", dict(sj, k=4), 4, "COMPLETE", 2, with_status=False))[0]))
        pr, _ = L.verify_folder(_session_folder(td, "sess_mac_05_20270105T000000Z", dict(sj, k=5, truncated_lines=1), 5, "PARTIAL", 2, with_status=True, cut="diag.jsonl"))
        check("C5c a cut last line of diag.jsonl is counted in truncated_lines and does not void the folder", pr == [], str(pr))
        pr, _ = L.verify_folder(_session_folder(td, "sess_mac_06_20270105T000000Z", dict(sj, k=6, truncated_lines=0), 6, "PARTIAL", 2, with_status=True, cut="diag.jsonl"))
        check("C5c a cut line that session.json does not count is refused", any("truncated_lines" in x for x in pr), str(pr))
        check("ledger copy of an unpacked folder: seven files + README + SHA", len(os.listdir(s)) == 8)
        # the seven scripts: LF, no old-method name
    for n in L.SEVEN_SCRIPTS:
        data = open(os.path.join(L.scripts_dir(), n), "rb").read()
        check("%s has no CR byte" % n, b"\r" not in data)
        check("%s does not contain the retired method's folder name" % n, L.old_method_dirname().encode("ascii") not in data)
        check("%s has no BOM" % n, not data.startswith(b"\xef\xbb\xbf"))


def test_ledger_rules():
    real_root = L.staging_root
    with tempfile.TemporaryDirectory() as td:
        L.staging_root = lambda: td
        try:
            now = 1_800_000_000 * 10**9
            check("empty ledger: no stop, no cadence problem", L.stop_reason("mac", now) is None and L.cadence_problem("mac", now) is None)
            check("empty ledger: next session is 1", L.ledger_summary("mac")["next_k"] == 1)
            today = L.local_date_str()
            L.ledger_append("mac", "STARTED", k=1, dir="d1", local_date=today, start_epoch_ns=now - 5 * 3600 * 10**9, fingerprint={}, seed=1)
            L.ledger_append("mac", "STATUS", k=1, dir="d1", status="COMPLETE", reason="", valid_triples=15, valid_aa_triples=10,
                            end_epoch_ns=now - 30 * 60 * 10**9)
            check("60 minute gap enforced", "60 minutes" in (L.cadence_problem("mac", now) or ""))
            check("60 minute gap passed", L.cadence_problem("mac", now + 31 * 60 * 10**9) is None)
            L.ledger_append("mac", "STARTED", k=2, dir="d2", local_date=today, start_epoch_ns=now, fingerprint={}, seed=2)
            L.ledger_append("mac", "STATUS", k=2, dir="d2", status="PARTIAL", reason="POWER", valid_triples=3, valid_aa_triples=2,
                            end_epoch_ns=now + 100)
            check("two sessions a day", "today" in (L.cadence_problem("mac", now + 7200 * 10**9) or ""))
            check("seed numbering never reuses k", L.ledger_summary("mac")["next_k"] == 3)
            L.ledger_append("mac", "STARTED", k=3, dir="d3", local_date="2000-01-01", start_epoch_ns=now, fingerprint={}, seed=3)
            L.ledger_append("mac", "STATUS", k=3, dir="d3", status="PARTIAL", reason="YIELD", valid_triples=5, valid_aa_triples=3, end_epoch_ns=now + 200)
            check("technical stop: two consecutive sessions under 8 valid triples", "technical stop" in (L.stop_reason("mac", now + 10**12) or ""))
            check("other machine's ledger is separate", L.stop_reason("y545", now) is None)
            for i in range(4, 9):
                L.ledger_append("y545", "STARTED", k=i - 3, dir="x", local_date="2000-01-01", start_epoch_ns=now, fingerprint={}, seed=i)
                L.ledger_append("y545", "STATUS", k=i - 3, dir="x", status="COMPLETE", reason="", valid_triples=15, valid_aa_triples=10, end_epoch_ns=now)
            check("stop after 5 COMPLETE is not yet the stop", L.stop_reason("y545", now) is None)
            L.ledger_append("y545", "STARTED", k=6, dir="x", local_date="2000-01-01", start_epoch_ns=now, fingerprint={}, seed=9)
            L.ledger_append("y545", "STATUS", k=6, dir="x", status="COMPLETE", reason="", valid_triples=15, valid_aa_triples=10, end_epoch_ns=now)
            check("stop at 6 COMPLETE", "6 COMPLETE" in (L.stop_reason("y545", now) or ""))
            for r in range(3):
                L.ledger_append("zzz", "REFUSED", type="method", counted=True, reason="x")
            check("technical stop: 3 consecutive REFUSED (method)", "REFUSED" in (L.stop_reason("zzz", now) or ""))
            L.ledger_append("qqq", "STARTED", k=1, dir="x", local_date="2000-01-01", start_epoch_ns=now - 22 * 86400 * 10**9, fingerprint={}, seed=1)
            check("21 day calendar cap", "days" in (L.stop_reason("qqq", now) or ""))
            ok, _m = L.lock_acquire("mac", "t")
            check("lock acquired", ok and L.lock_read()["pid"] == os.getpid())
            ok2, m2 = L.lock_acquire("mac", "t")
            check("lock is re-entrant only for the same pid (second take by the owner succeeds)", ok2)
            L.lock_release()
            check("lock released", L.lock_read() is None)
            with open(os.path.join(td, "lock"), "wb") as f:
                f.write(json.dumps({"pid": 99999999, "kind": "dead"}).encode())
            ok3, _m = L.lock_acquire("mac", "t")
            check("a lock of a dead pid is stale and replaced", ok3)
            L.lock_release()
            # rerun rule of the instrument check
            ic = load_script("02_instrument_check.py")
            ic_td = os.path.join(td, "ic")
            L.staging_root = lambda: ic_td
            os.makedirs(ic_td)
            check("no previous IC: rerun allowed", ic.rerun_problem("mac", "h1") is None)
            L.ledger_append("mac", "IC", phase="START", counted=True, dir="a", scripts_combined="h1")
            L.ledger_append("mac", "IC", phase="RESULT", counted=True, dir="a", passed=False, n_passed=12, failed=["IC8", "IC10"], scripts_combined="h1")
            check("load-sensitive failure may be rerun once with unchanged code", ic.rerun_problem("mac", "h1") is None)
            L.ledger_append("mac", "IC", phase="START", counted=True, dir="b", scripts_combined="h1")
            L.ledger_append("mac", "IC", phase="RESULT", counted=True, dir="b", passed=False, n_passed=13, failed=["IC10"], scripts_combined="h1")
            check("a second failure with unchanged code needs an addendum", ic.rerun_problem("mac", "h1") is not None)
            check("changed scripts allow a rerun", ic.rerun_problem("mac", "h2") is None)
            L.ledger_append("mac", "IC", phase="START", counted=True, dir="c", scripts_combined="h2")
            L.ledger_append("mac", "IC", phase="RESULT", counted=True, dir="c", passed=False, n_passed=13, failed=["IC4"], scripts_combined="h2")
            check("three counted runs: machine excluded", "excluded" in (ic.rerun_problem("mac", "h3") or ""))
            L.ledger_append("y545", "IC", phase="START", counted=True, dir="a", scripts_combined="h1")
            L.ledger_append("y545", "IC", phase="RESULT", counted=True, dir="a", passed=False, n_passed=13, failed=["IC4"], scripts_combined="h1")
            check("non-sensitive failure with unchanged code needs an addendum", ic.rerun_problem("y545", "h1") is not None)
        finally:
            L.staging_root = real_root


def make_ic_folder(raw, name, passed, combined):
    d = os.path.join(raw, name)
    os.makedirs(d)
    L.write_json(os.path.join(d, "calibration.json"), {"workloads": {}})
    L.write_json(os.path.join(d, "ic_result.json"), {"machine": "mac", "items": {}, "passed": 14 if passed else 13, "pass": passed,
                                                       "data_counted": False, "scripts_combined": combined, "hostname_sha256": L.hostname_sha256(),
                                                       "calibration_sha256": L.sha256_file(os.path.join(d, "calibration.json"))})
    L.write_text_lf(os.path.join(d, "trials.jsonl"), "")
    L.pack_folder(d)
    return d


def test_c2_c3_c4_c9():
    # C9: a missing reading that could still change the label gives KHÔNG RÕ
    check("C9 missing idle reading, the others 500 s: KHÔNG RÕ (old code: YÊN)", L.label_usage([None, 500, 500, 500], [0, 0, 0, 0]) == "KHÔNG RÕ")
    check("C9 a known idle reading below 120 s decides CÓ NGƯỜI whatever is missing", L.label_usage([None, 10, 500, 500], [None] * 4) == "CÓ NGƯỜI")
    check("C9 missing CPU readings that cannot change YÊN stay YÊN", L.label_usage([500] * 4, [0, 0, 0, None]) == "YÊN")
    check("C9 missing CPU readings that could flip the label: KHÔNG RÕ", L.label_usage([500] * 4, [150, 150, None, None]) == "KHÔNG RÕ")
    check("C9 missing CPU reading that cannot change NỀN BẬN stays NỀN BẬN", L.label_usage([500] * 4, [200, 200, 200, None]) == "NỀN BẬN")
    check("C9 all four readings missing: KHÔNG RÕ", L.label_usage([None] * 4, [None] * 4) == "KHÔNG RÕ")
    check("C9 full readings unchanged", L.label_usage([500] * 4, [100, 100, 100, 0]) == "NỀN BẬN" and L.label_usage([500] * 4, [99, 99, 99, 0]) == "YÊN")
    # C6a: reference trials
    ok = {"status": "ok", "code": "x"}
    check("C6a agreed_code: two good equal trials", L.agreed_code([ok, dict(ok)]) == "x")
    check("C6a agreed_code: a failed trial (no 'code' key) gives None, no crash", L.agreed_code([ok, {"status": "fail"}]) is None)
    check("C6a agreed_code: codes differ", L.agreed_code([ok, {"status": "ok", "code": "y"}]) is None and L.agreed_code([]) is None)
    # C2: drift is judged against the instrument check that made the calibration
    cal_old = {"fingerprint": {"os_version": "15.7.7", "python_version": "3.15.3"}}
    now = {"os_version": "15.7.8", "python_version": "3.15.3", "lowpowermode": "0"}
    check("C2 OS version changed since the instrument check: drift named (the session is refused until IC is rerun)", L.calibration_drift("mac", cal_old, now) == ["os_version"])
    cal_new = {"fingerprint": dict(now)}
    check("C2 instrument check repeated on the new state: no drift, the session may run", L.calibration_drift("mac", cal_new, now) == [])
    ref_fp = {"os_version": "15.7.7", "python_version": "3.15.3", "lowpowermode": "0"}
    check("C2 the session then carries state_changed = 1 (fingerprint differs from the first session)", L.fingerprint_changes(ref_fp, now) == ["os_version"])
    check("C2 Y545: a changed boost index is method-relevant", L.calibration_drift("y545", {"fingerprint": {"cpu_boost_ac_index": "0x2", "os_version": "a", "python_version": "b"}},
                                                                                       {"cpu_boost_ac_index": "0x0", "os_version": "a", "python_version": "b"}) == ["cpu_boost_ac_index"])
    real_staging, real_raw = L.staging_root, L.raw_dir
    with tempfile.TemporaryDirectory() as td:
        L.staging_root = lambda: os.path.join(td, "staging")
        L.raw_dir = lambda: os.path.join(td, "raw")
        os.makedirs(L.staging_root())
        os.makedirs(L.raw_dir())
        try:
            here = L.combined_scripts_hash()
            check("C3 no instrument check folder: gate closed", L.ic_gate("mac")[0] is None)
            make_ic_folder(L.raw_dir(), "ic_mac_20990101T000000Z", True, here)
            check("C3 a passing instrument check on the current scripts opens the gate", L.ic_gate("mac")[0] == "ic_mac_20990101T000000Z", str(L.ic_gate("mac")[3]))
            check("C3 latest_ic_pass agrees", L.latest_ic_pass("mac") is not None)
            make_ic_folder(L.raw_dir(), "ic_mac_20990102T000000Z", False, here)
            name, _p, _i, prob = L.ic_gate("mac")
            check("C3 a NEWER failed instrument check closes the gate (old code: still open)", name is None and any("did not pass" in x for x in prob), str(prob))
            check("C3 latest_ic_pass is None too", L.latest_ic_pass("mac") is None)
            make_ic_folder(L.raw_dir(), "ic_mac_20990103T000000Z", True, here)
            check("C3 a still newer pass reopens it", L.ic_gate("mac")[0] == "ic_mac_20990103T000000Z")
            make_ic_folder(L.raw_dir(), "ic_mac_20990104T000000Z", True, "0" * 64)
            check("C3 an instrument check run on other scripts closes the gate", L.ic_gate("mac")[0] is None and any("different scripts" in x for x in L.ic_gate("mac")[3]))
            check("C3 other machine's folders are not mixed in", L.ic_gate("y545")[0] is None)
            # an interrupted counted run (START without RESULT) closes the gate too
            shutil_rm = __import__("shutil").rmtree
            shutil_rm(os.path.join(L.raw_dir(), "ic_mac_20990104T000000Z"))
            L.ledger_append("mac", "IC", phase="START", counted=True, dir="ic_mac_20990105T000000Z", scripts_combined=here)
            check("C3 a counted run without result closes the gate", L.ic_gate("mac")[0] is None and any("no result" in x for x in L.ic_gate("mac")[3]))
        finally:
            L.staging_root, L.raw_dir = real_staging, real_raw
    # C4: a lost ledger is rebuilt, numbers are not reused
    with tempfile.TemporaryDirectory() as td:
        L.staging_root = lambda: os.path.join(td, "staging")
        L.raw_dir = lambda: os.path.join(td, "raw")
        os.makedirs(L.staging_root())
        os.makedirs(L.raw_dir())
        try:
            base = {k: "x" for k in L.SESSION_JSON_KEYS}
            for k, status, valid in ((1, "COMPLETE", 15), (4, "PARTIAL", 5), (5, "COMPLETE", 14), (6, "PARTIAL", 2)):
                _session_folder(L.raw_dir(), "sess_mac_%02d_2099010%dT000000Z" % (k, k), dict(base, machine="mac", truncated_lines=0, hostname_sha256=L.hostname_sha256(),
                                                                                                  start_epoch_ns=k * 10**18, seed=k, fingerprint={}, start_local="2099-01-0%dT00:00:00+0000" % k),
                                k, status, valid, with_status=True)
            make_ic_folder(L.raw_dir(), "ic_mac_20990101T000000Z", False, "h")
            check("C4 an empty ledger would number the next session 1 (the old behaviour)", L.ledger_summary("mac")["next_k"] == 1)
            lines = []
            check("C4 rebuild writes lines", L.rebuild_ledger_if_needed("mac", say=lines.append) is True)
            sm = L.ledger_summary("mac")
            check("C4 after the rebuild the next session is 7, never 1", sm["next_k"] == 7, str(sm["next_k"]))
            check("C4 COMPLETE sessions and counted IC runs are counted again", sm["n_complete"] == 2 and sm["n_ic_counted"] == 1 and sm["n_started"] == 4)
            check("C4 the rebuild is recorded in one REBUILT line", sum(1 for r in L.ledger_read("mac") if r["event"] == "REBUILT") == 1)
            check("C4 a second call has nothing to do", L.rebuild_ledger_if_needed("mac", say=lines.append) is False)
            v4 = load_script("04_verify_raw.py")
            fol = os.path.join(L.raw_dir(), "sess_mac_05_20990105T000000Z")
            check("C4 04 finds the ledger consistent with the folder", v4.ledger_problems("sess_mac_05_20990105T000000Z", fol, {}) == [])
            L.ledger_append("mac", "STATUS", k=5, dir="x", status="PARTIAL", reason="x", valid_triples=3, valid_aa_triples=1, end_epoch_ns=1)
            check("C4 04 reports a ledger that contradicts the folder (old 04 printed RAW OK)", any("the ledger says PARTIAL" in x for x in v4.ledger_problems("sess_mac_05_20990105T000000Z", fol, {})))
            check("C4 04 reports a session the ledger does not know", any("no STARTED" in x for x in v4.ledger_problems("sess_mac_09_20990109T000000Z", fol, {})))
            check("C4 04 says nothing when this machine has no ledger for that machine id", v4.ledger_problems("sess_y545_01_20990109T000000Z", fol, {}) == [])
        finally:
            L.staging_root, L.raw_dir = real_staging, real_raw


def test_c10_refusal_chain():
    """P:604-605: three REFUSED (method) in a row stop the machine until the fix, whose last step is a passing instrument check."""
    real_root = L.staging_root
    with tempfile.TemporaryDirectory() as td:
        L.staging_root = lambda: td
        try:
            now = 1_800_000_000 * 10**9

            def hist(machine, seq):
                """seq: m = REFUSED method, p = REFUSED precondition, S = a session that ran, P = instrument check passed, F = instrument check failed"""
                k = 0
                for ch in seq:
                    if ch in "mp":
                        L.ledger_append(machine, "REFUSED", type="method" if ch == "m" else "precondition", counted=(ch == "m"), reason="x")
                    elif ch == "S":
                        k += 1
                        L.ledger_append(machine, "STARTED", k=k, dir="d", local_date="2000-01-01", start_epoch_ns=now - 99 * 86400 * 10**9 + k, fingerprint={}, seed=k)
                        L.ledger_append(machine, "STATUS", k=k, dir="d", status="COMPLETE", reason="", valid_triples=15, valid_aa_triples=10, end_epoch_ns=now - 99 * 86400 * 10**9 + k)
                    else:
                        L.ledger_append(machine, "IC", phase="RESULT", counted=True, dir="x", passed=(ch == "P"), n_passed=14 if ch == "P" else 13, failed=[], scripts_combined="h")
                r = L.stop_reason(machine, now - 99 * 86400 * 10**9 + 10)
                return r is not None and "REFUSED (method)" in r

            check("C10 m m m: stopped", hist("c10a", "mmm"))
            check("C10 m m m p (the refusal the stop itself causes is of the other kind): STILL stopped (old code: free again)", hist("c10b", "mmmp"))
            check("C10 m m m p p p: still stopped (old code: free again)", hist("c10c", "mmmppp"))
            check("C10 m m m then a FAILED instrument check: still stopped", hist("c10d", "mmmF"))
            check("C10 m m m then a PASSING instrument check (the fix): free", not hist("c10e", "mmmP"))
            check("C10 after the fix the row starts again: P m m is free, P m m m stops", (not hist("c10f", "mmmPmm")) and hist("c10g", "mmmPmmm"))
            check("C10 m m m p P m: the refusal after the fix is the first of a new row", not hist("c10h", "mmmpPm"))
            check("C10 m m p m (a refusal of the other kind BEFORE the third ends the row; both readings are accepted): free", not hist("c10i", "mmpm"))
            check("C10 m m S m: a session ends the row", not hist("c10j", "mmSm"))
            check("C10 m m: not yet", not hist("c10k", "mm"))
            check("C10 a passing instrument check BEFORE the three refusals does not lift the stop", hist("c10l", "Pmmm"))
            sm = L.ledger_summary("c10b")
            check("C10 the other readers of the same state are unchanged: 3 refusals counted, no session started", sm["consecutive_method_refusals"] == 3 and sm["n_started"] == 0 and sm["next_k"] == 1 and sm["method_stop"] is True)
            check("C10 stopped machine: the cadence rule reads other state and is unchanged", L.cadence_problem("c10b", now) is None)
        finally:
            L.staging_root = real_root


def test_workloads():
    ch = load_script("h02n1_child.py")
    codes = {}
    for name in L.WORKLOADS:
        a = ch.WORKLOAD_CLASSES[name]()
        b = ch.WORKLOAD_CLASSES[name]()
        for _ in range(2):
            a.step()
            b.step()
        ca = ch.code_of(name, 2, 2, a.payload())
        cb = ch.code_of(name, 2, 2, b.payload())
        check("workload %s: same code from two fresh instances" % name, ca == cb and len(ca) == 64)
        check("workload %s: code depends on n" % name, ca != ch.code_of(name, 2, 3, a.payload()))
        codes[name] = ca
    check("workloads give different codes", len(set(codes.values())) == len(L.WORKLOADS))
    a = ch.PyNBody()
    for _ in range(3):
        a.step()
    b = ch.PyNBody()
    for _ in range(2):
        b.step()
    check("nbody and sha chain state advance with the iteration count", a.payload() != b.payload())
    s = ch.Sha256Chain()
    s.step()
    t = ch.Sha256Chain()
    t.step()
    t.step()
    check("sha chain payload depends on the count", s.payload() != t.payload())
    check("sleep_ctl code is fixed", ch.code_of("sleep_ctl", 0, 1, ch.SleepCtl().payload()) == ch.code_of("sleep_ctl", 0, 1, b"sleep_ctl|1"))
    sq = ch.SqliteAgg()
    sq.step()
    check("sqlite table has 20000 rows and the query returns 100 groups", sq.conn.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 20000 and len(sq.rows) == 100)
    check("sqlite row rule val = id*7919 % 1000", sq.conn.execute("SELECT val FROM t WHERE id = 3").fetchone()[0] == (3 * 7919) % 1000)
    js = ch.JsonRoundtrip()
    check("json structure has about 2000 leaves", sum(len(r) for g in js.obj.values() for r in g) * 1 == 20 * 20 * 5)
    zl = ch.ZlibRoundtrip()
    check("zlib buffer is 256 KiB over 64 symbols", len(zl.buf) == 256 * 1024 and len(set(zl.buf)) == 64)
    check("sha buffer is 1 MiB", len(ch.Sha256Chain().buf) == 1024 * 1024)
    check("peak memory function returns bytes", (ch.peak_rss_bytes() or 0) > 1_000_000)


def main():
    for fn in (test_constants_and_units, test_gates, test_t_and_estimators, test_bootstrap_and_labels, test_rng_seeds_schedule,
               test_command_lines_and_text, test_state_parsers, test_state_read_with_canned_outputs, test_files, test_c2_c3_c4_c9, test_c10_refusal_chain, test_ledger_rules, test_workloads):
        fn()
    if FAILS:
        print("SELFTEST FAILED (%d of %d checks)" % (len(FAILS), COUNT[0]))
        return 1
    print("checks run: %d" % COUNT[0])
    print("SELFTEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
