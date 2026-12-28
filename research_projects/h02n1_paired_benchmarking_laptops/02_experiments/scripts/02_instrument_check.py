"""02_instrument_check.py - the instrument check IC1-IC14 and the calibration of N_A (protocol_lock.md P4, P6, Appendix A-C).

Runs on one machine at a time (lock file), takes about 8 to 10 minutes, session clock 19 minutes. Writes
raw/ic_<machine>_<UTC>/ with ic_result.json, calibration.json, trials.jsonl, README.txt, SHA256SUMS.txt. Nothing from this run enters
the analysis (every trial line carries counted = false). It computes, and prints, only the ratio estimates of IC10, which the
protocol allows; it computes no MAE, rho or kappa.
"""
import sys

sys.dont_write_bytecode = True

import json
import math
import os
import platform
import shutil
import signal
import subprocess
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h02n1_lib as L  # noqa: E402

SENSITIVE = {"IC8", "IC10", "IC11", "IC13", "IC14"}        # items that depend on the machine's load (P6 "Đếm lượt IC")
ALL_ITEMS = ["IC%d" % i for i in range(1, 15)]


def median(v):
    s = sorted(v)
    m = len(s)
    return s[m // 2] if m % 2 else (s[m // 2 - 1] + s[m // 2]) / 2.0


def rerun_problem(machine, hashes_combined):
    """Rules of 'Đếm lượt IC': three counted runs at most; after a failed run only a load-sensitive failure may be rerun once
    without changed code; any other failure needs changed scripts (an approved addendum changes the hashes)."""
    s = L.ledger_summary(machine)
    if s["n_ic_counted"] >= L.MAX_IC_COUNTED:
        return "%d counted instrument checks already used on this machine: machine excluded (NO-GO)" % s["n_ic_counted"]
    res = s["ic_results"]
    if not res:
        return None
    last = res[-1]
    if last.get("passed") is True or last.get("n_passed") == 14:
        return None
    if last.get("scripts_combined") != hashes_combined:
        return None                                              # the scripts changed since the failed run
    failed = set(last.get("failed", []))
    sensitive_only = bool(failed) and all(f in SENSITIVE or f == "INTERRUPTED" for f in failed)
    same = 0
    for r in reversed(res):
        if r.get("passed") is True or r.get("scripts_combined") != hashes_combined:
            break
        same += 1
    if sensitive_only and same <= 1:
        return None
    return "the last counted run failed %s with unchanged scripts; this needs an approved addendum (changed scripts) before a rerun" % ", ".join(sorted(failed))


def main():
    sys.stdout.reconfigure(line_buffering=True)
    t0 = L.sleep_counting_ns()
    machine = L.machine_id()
    awake = None
    locked = False
    stage = None
    items = {}
    notes = {}
    pf_lines = []
    counted_started = False
    try:
        try:
            L.ensure_staging()
        except OSError as e:
            return not_started(machine, "staging folder not writable: %s" % e, False)
        L.recover(machine)
        ok, msg = L.lock_acquire(machine, "instrument-check")
        if not ok:
            return not_started(machine, msg, True)
        locked = True
        hashes = L.script_hashes()
        combined = L.combined_scripts_hash(hashes)
        # ---------------- IC1: environment (a failure here is IC NOT STARTED, not counted)
        problems = []
        if not L.py_ok():
            problems.append("Python must be 3.10 or newer and 64-bit (found %s)" % platform.python_version())
        ok_n, total, sp = L.scripts_lock_report()
        if ok_n != total or sp:
            problems.append("scripts: %d/%d match SCRIPTS_SHA256.txt %s" % (ok_n, total, "; ".join(sp)))
        if machine == "mac":
            go = L.go_json_read()
            if not go or go.get("ic") != L.CODE_NAME:
                problems.append("GO.json has no entry ic = %s" % L.CODE_NAME)
        rp = rerun_problem(machine, combined)
        if rp:
            problems.append(rp)
        power = L.read_power_retry()
        if power != "AC":
            problems.append("power: %s (needs AC)" % power)
        awake = L.keep_awake_start()
        if awake is None:
            problems.append("cannot hold the machine awake")
        try:
            L.ensure_staging()
        except OSError as e:
            problems.append("staging folder not writable: %s" % e)
        try:
            p1 = L.clock_pair_ns()
            time.sleep(1.0)
            p2 = L.clock_pair_ns()
            d = L.v4_sleep_diff_ns(p1, p2)
            if not L.gate_v4_ok(d):
                problems.append("sleep clocks differ by %d ns after a 1 s wait (limit %d)" % (d, L.V4_LIMIT_NS))
            v4_detail = "counter difference after 1 s: %d ns" % d
        except Exception as e:
            problems.append("sleep clocks unreadable: %s" % e)
            v4_detail = "unreadable"
        if problems:
            return not_started(machine, "; ".join(problems), False)
        name = "ic_%s_%s" % (machine, L.utc_now_str())
        stage = os.path.join(L.staging_root(), name)
        os.makedirs(stage)
        trials_p = os.path.join(stage, "trials.jsonl")
        open(trials_p, "wb").close()
        items["IC1"] = {"pass": True, "detail": "python %s 64-bit; scripts 7/7; power AC; awake held; staging writable; %s" % (
            platform.python_version(), v4_detail)}
        say_item("IC1", items["IC1"])
        pf_lines.append("IC1 " + items["IC1"]["detail"])
        # ---------------- from here the run is counted (reached IC2)
        L.ledger_append(machine, "IC", phase="START", counted=True, dir=name, scripts_combined=combined)
        counted_started = True
        write_partial(stage, machine, items, pf_lines, name, combined)
        try:
            fingerprint = L.read_machine_state(machine)["fingerprint"]
        except Exception as e:                                     # read-only commands; a failure is recorded, not hidden
            fingerprint = {"unreadable": "%s: %s" % (type(e).__name__, e)}
        pins = L.win_pin_cpus(os.cpu_count() or L.WIN_DEFAULT_LOGICAL) if machine == "y545" else None
        rt = L.Runner(machine, "perf_counter_ns", L.IC_WATCHDOG_NS, t0_counting_ns=t0, pin_cpus=pins)
        cal = {"machine": machine, "python_version": platform.python_version(), "os_version": L.os_version(),
               "platform": platform.platform(), "logical_cpus": os.cpu_count(), "pin_cpus": pins,
               "created_utc": L.utc_iso(), "t0_s": L.T0_S, "scripts_sha256": hashes, "fingerprint": fingerprint, "shared_clock": None, "workloads": {},
               "ic10": {}}
        try:
            run_items(rt, machine, items, notes, cal, stage, trials_p, name, combined, pf_lines)
        except L.WatchdogExpired:
            rt.kill_all()
            for ic in ALL_ITEMS:
                if ic not in items and ic != "IC12":
                    items[ic] = {"pass": False, "detail": "SKIPPED: session clock reached 19 minutes"}
                    say_item(ic, items[ic])
            items["IC11"] = {"pass": False, "detail": "the run touched the 19 minute session clock"}
            say_item("IC11", items["IC11"])
        for ic in ALL_ITEMS:
            if ic not in items and ic != "IC12":
                items[ic] = {"pass": False, "detail": "SKIPPED: not reached"}
                say_item(ic, items[ic])
        passed = finish(machine, rt, items, notes, cal, stage, name, combined, pf_lines)
        return 0 if passed else 1
    except KeyboardInterrupt:
        print("interrupted: this run was counted; --recover packages the staged folder")
        return 130
    except Exception:
        traceback.print_exc()
        print("ERROR: this run %s" % ("was counted; --recover packages the staged folder" if counted_started else "was not counted"))
        return 1
    finally:
        if locked:
            L.lock_release()
        L.keep_awake_stop(awake)


def not_started(machine, reason, external):
    try:
        L.ledger_append(machine, "IC", phase="NOT_STARTED", counted=False, reason=reason)
    except OSError:
        pass
    print("IC NOT STARTED: %s" % reason)
    return 3


def say_item(ic, item):
    print("%-5s %s  %s" % (ic, "PASS" if item["pass"] else "FAIL", item["detail"]))


def nice_value():
    try:
        return os.nice(0)
    except (AttributeError, OSError):
        return None


def write_partial(stage, machine, items, pf_lines, name, combined):
    ir = {"machine": machine, "dir": name, "status": "RUNNING", "counted": True, "data_counted": False, "items": items,
          "passed": sum(1 for v in items.values() if v["pass"]), "pass": False, "preflight_lines": pf_lines,
          "scripts_combined": combined, "calibration_sha256": "", "hostname_sha256": L.hostname_sha256(), "nice": nice_value()}
    L.write_json(os.path.join(stage, "ic_result.json"), ir)


def record(trials_p, rec, phase, **extra):
    rec["phase"] = phase
    rec["counted"] = False
    rec.update(extra)
    L.append_jsonl(trials_p, rec, sync=False)
    return rec


def run_items(rt, machine, items, notes, cal, stage, trials_p, name, combined, pf_lines):
    def put(ic, ok, detail):
        items[ic] = {"pass": bool(ok), "detail": detail}
        say_item(ic, items[ic])
        write_partial(stage, machine, items, pf_lines, name, combined)

    # ---------------- IC2: clock
    info = time.get_clock_info("perf_counter")
    reads = [time.perf_counter_ns() for _ in range(1000)]
    mono = all(b >= a for a, b in zip(reads, reads[1:]))
    put("IC2", L.gate_ic2(info.resolution, info.monotonic and mono),
        "perf_counter monotonic=%s resolution=%.3g s (%s)" % (info.monotonic and mono, info.resolution, info.implementation))
    # ---------------- IC3: clock shared between processes
    clock_used, ic3_detail = None, ""
    for clk in ("perf_counter_ns", "time_ns"):
        if clk == "time_ns" and time.get_clock_info("time").resolution > 0.001:
            ic3_detail += "; time_ns resolution too coarse"
            continue
        okc = probe_clock(rt, clk)
        ic3_detail += "; %s: %d/%d" % (clk, okc, L.IC3_ROUNDS)
        if L.gate_ic3(okc):
            clock_used = clk
            break
    cal["shared_clock"] = clock_used
    if clock_used:
        rt.clock = clock_used
    put("IC3", clock_used is not None, "shared clock %s%s" % (clock_used, ic3_detail))
    if not items["IC2"]["pass"] or not clock_used:
        for ic in ("IC4", "IC5", "IC6", "IC7", "IC8", "IC9", "IC10", "IC11", "IC14"):
            put(ic, False, "SKIPPED: IC2 or IC3 failed")
        ic13(rt, trials_p, put)
        return
    cpu0 = rt.pin_cpus[0] if rt.pin_cpus else None
    # ---------------- IC4-IC7: calibration
    ic4, ic5, ic6, ic7 = [], [], [], []
    peak_all = []
    for w in L.WORKLOADS:
        c = {"n_a": None, "sub": None, "warmup": None, "n_inj": None, "code_n_a": None, "code_n_inj": None, "cal_wall_ns": []}
        cal["workloads"][w] = c
        try:
            probe = rt.run_single(w, 40, 40, 1, cpu0)
            record(trials_p, probe, "calibration-probe")
            if probe["status"] != "ok" or not probe["wall_ns"]:
                ic4.append("%s: probe failed (%s)" % (w, probe.get("fail_reason")))
                continue
            tau = probe["wall_ns"] / 40.0
            n1 = L.SUBBLOCKS_A * int(round(L.T0_S * L.SEC / tau / L.SUBBLOCKS_A))
            if n1 < L.SUBBLOCKS_A:
                ic4.append("%s: first estimate N=%d is below 20 (one iteration takes %.3g s)" % (w, n1, tau / L.SEC))
                continue
            refine = rt.run_single(w, n1, n1 // L.WARMUP_DIV, n1 // L.SUBBLOCKS_A, cpu0)
            record(trials_p, refine, "calibration-refine")
            if refine["status"] != "ok" or not refine["wall_ns"]:
                ic4.append("%s: refine trial failed (%s)" % (w, refine.get("fail_reason")))
                continue
            tau2 = refine["wall_ns"] / float(n1)
            n_a = L.SUBBLOCKS_A * int(round(L.T0_S * L.SEC / tau2 / L.SUBBLOCKS_A))
            c["n_a"] = n_a
            if not L.gate_ic4_n(n_a):
                ic4.append("%s: N_A=%d (must be a multiple of 20 and at least 100; no clamping, see protocol)" % (w, n_a))
                continue
            sub, warm = n_a // L.SUBBLOCKS_A, n_a // L.WARMUP_DIV
            c["sub"], c["warmup"], c["n_inj"] = sub, warm, L.n_for_side(n_a, "inj")
            trials = []
            for _ in range(L.IC_CAL_TRIALS):
                r = rt.run_single(w, n_a, warm, sub, cpu0)
                record(trials_p, r, "calibration")
                trials.append(r)
            if any(r["status"] != "ok" for r in trials):
                ic4.append("%s: a calibration trial failed" % w)
                continue
            walls = [r["wall_ns"] for r in trials]
            c["cal_wall_ns"] = walls
            med = median(walls)
            ok4 = L.gate_ic4_time(med)
            ic4.append("%s: N_A=%d median %.3f s %s" % (w, n_a, L.ns_to_s(med), "ok" if ok4 else "OUT OF [1.60, 2.50]"))
            if not ok4:
                c["ic4_fail"] = True
            codes = [r["code"] for r in trials]
            same = len(set(codes)) == 1
            ic5.append("%s: %d/%d codes equal" % (w, codes.count(codes[0]), len(codes)))
            if same:
                c["code_n_a"] = codes[0]
            ratios = []
            for r in trials:
                blocks = r["subblocks_ns"]
                ratios.append(blocks[0] / median(blocks[1:]))
            rr = median(ratios)
            ic6.append("%s: first-block ratio %.3f %s" % (w, rr, "ok" if L.gate_ic6(rr) else "OUT OF [0.80, 1.20]"))
            if not L.gate_ic6(rr):
                c["ic6_fail"] = True
            peaks = [r.get("peak_rss_bytes") for r in trials]
            peak_all.extend(peaks)
            ic7.append("%s: peak %s MiB" % (w, "NA" if None in peaks else "%.1f" % (max(peaks) / 2**20)))
            # reference codes of 1.05 N_A (and 1.5 N_A for the IC10 workload)
            extra = [rt.run_single(w, c["n_inj"], warm, sub, cpu0) for _ in range(L.IC_CODE_TRIALS)]
            for r in extra:
                record(trials_p, r, "reference-code-inject")
            c["code_n_inj"] = L.agreed_code(extra)
            if c["code_n_inj"] is None:
                ic5.append("%s: reference trials at 1.05 N_A disagree or failed" % w)
                c["code_fail"] = True
            if w == L.IC10_WORKLOAD:
                n_ctl = L.n_for_side(n_a, "ctl")
                extra = [rt.run_single(w, n_ctl, warm, sub, cpu0) for _ in range(L.IC_CODE_TRIALS)]
                for r in extra:
                    record(trials_p, r, "reference-code-control")
                cal["ic10"] = {"workload": w, "n_ctl": n_ctl, "code_n_ctl": L.agreed_code(extra)}
                if cal["ic10"]["code_n_ctl"] is None:
                    ic5.append("%s: reference trials at 1.5 N_A disagree or failed" % w)
        except L.WatchdogExpired:
            raise
    ok4 = len(ic4) == len(L.WORKLOADS) and all(cal["workloads"][w]["n_a"] and L.gate_ic4_n(cal["workloads"][w]["n_a"]) and
                                               cal["workloads"][w]["cal_wall_ns"] and not cal["workloads"][w].get("ic4_fail") for w in L.WORKLOADS)
    put("IC4", ok4, "; ".join(ic4))
    ok5 = all(cal["workloads"][w]["code_n_a"] and cal["workloads"][w]["code_n_inj"] and not cal["workloads"][w].get("code_fail")
              for w in L.WORKLOADS) and bool(cal["ic10"].get("code_n_ctl"))
    put("IC5", ok5, "; ".join(ic5) if ic5 else "no trial finished")
    ok6 = len(ic6) == len(L.WORKLOADS) and not any(cal["workloads"][w].get("ic6_fail") for w in L.WORKLOADS)
    put("IC6", ok6, "; ".join(ic6) if ic6 else "no trial finished")
    ok7 = len(peak_all) == 15 and None not in peak_all and all(L.gate_ic7(p) for p in peak_all)
    put("IC7", ok7, "%d of 15 trials measured; limit %d MiB; %s" % (len(peak_all), L.IC_MEM_LIMIT_BYTES // 2**20, "; ".join(ic7)))
    ic13(rt, trials_p, put)
    if not (ok4 and ok5):
        for ic in ("IC8", "IC9", "IC10", "IC11", "IC14"):
            put(ic, False, "SKIPPED: IC4 or IC5 failed")
        return
    w = L.IC10_WORKLOAD
    c = cal["workloads"][w]
    n_a, sub, warm = c["n_a"], c["sub"], c["warmup"]
    # ---------------- IC8, IC9: 20 pairs started together
    rng = L.SplitMix64(L.DATA_SEED + 8)
    ok_pairs, masks_ok, total_children = 0, 0, 0
    skews = []
    for i in range(L.IC_SYNC_PAIRS):
        bit = rng.randbelow(2)
        cpus = (rt.pin_cpus[bit], rt.pin_cpus[1 - bit]) if rt.pin_cpus else (None, None)
        ra, rb, skew = rt.run_pair(w, n_a, n_a, warm, sub, cpus[0], cpus[1], "A" if rng.randbelow(2) == 0 else "B",
                                   "A" if rng.randbelow(2) == 0 else "B")
        for side, r in (("A", ra), ("B", rb)):
            record(trials_p, r, "ic8-pair", pair=i, side=side, skew_ns=skew)
            total_children += 1
            if r.get("cpu_set_mask") is not None and r.get("cpu_set_mask") == r.get("cpu_read_mask"):
                masks_ok += 1
        if ra["status"] == "ok" and rb["status"] == "ok" and skew is not None and L.gate_skew_ok(skew):
            ok_pairs += 1
        skews.append(skew)
    put("IC8", L.gate_ic8(ok_pairs), "%d of %d pairs started within %d ms (need %d)" % (
        ok_pairs, L.IC_SYNC_PAIRS, L.SKEW_LIMIT_NS // 1_000_000, L.IC_SYNC_MIN_OK))
    if rt.pin_cpus:
        put("IC9", masks_ok == total_children == 2 * L.IC_SYNC_PAIRS, "affinity mask read back correctly for %d of %d children" % (masks_ok, total_children))
    else:
        put("IC9", True, "N/A (no pinning on this OS)")
    # ---------------- IC10, IC11: controls with a known answer
    refs = {(w, n_a): c["code_n_a"], (w, L.n_for_side(n_a, "aa")): c["code_n_a"], (w, c["n_inj"]): c["code_n_inj"],
            (w, cal["ic10"]["n_ctl"]): cal["ic10"]["code_n_ctl"]}
    sched = L.make_schedule(L.DATA_SEED, machine)
    own = [os.getpid()]
    outcomes = {}
    t_aa = 0
    for label, kind, tpl in (("aa", "aa", sched["triples"][0]), ("ctl", "ctl", sched["triples"][1])):
        plan = dict(tpl)
        plan["workload"] = w
        res = L.run_triple(rt, 100 + len(outcomes), plan, kind, n_a, refs, lambda ri, _l=label: L.read_diag(_l, ri, own),
                           lambda rec, _l=label: record(trials_p, rec, "ic10-" + _l), counted=False)
        outcomes[label] = res
        if label == "aa":
            t_aa = res["end_epoch_ns"] - res["start_epoch_ns"]
    texts, ok10 = [], True
    for label, lo_gate in (("aa", L.gate_ic10_aa), ("ctl", L.gate_ic10_inj)):
        res = outcomes[label]
        if not res["valid"]:
            ok10 = False
            texts.append("%s triple invalid: %s" % (label, "; ".join(res["reasons"])))
            continue
        parts = []
        for lay in L.LAYOUTS:
            est = L.estimate_layout(lay, res["walls"][lay]["A"], res["walls"][lay]["B"])
            ratio = math.exp(est["theta"])
            good = lo_gate(ratio)
            ok10 = ok10 and good
            parts.append("%s %.3f%s" % (lay, ratio, "" if good else " OUT"))
            notes.setdefault("ic10_ratios", {}).setdefault(label, {})[lay] = ratio
        texts.append("%s ratios %s" % ("A/A (window 0.80-1.25)" if label == "aa" else "+50% (window 1.25-1.80)", ", ".join(parts)))
    put("IC10", ok10, "; ".join(texts))
    items_ic11_ok = L.gate_ic11(t_aa) and outcomes["aa"]["valid"]
    notes["ic11_aa_triple_s"] = L.ns_to_s(t_aa)
    # ---------------- IC14: known skew
    ok14, skew_txt = True, []
    for i in range(L.IC_SKEWCTL_PAIRS):
        bit = rng.randbelow(2)
        cpus = (rt.pin_cpus[bit], rt.pin_cpus[1 - bit]) if rt.pin_cpus else (None, None)
        ra, rb, skew = rt.run_pair(w, n_a, n_a, warm, sub, cpus[0], cpus[1], "A", "A", go_delay_s=L.IC_SKEWCTL_DELAY_S)
        for side, r in (("A", ra), ("B", rb)):
            record(trials_p, r, "ic14-pair", pair=i, side=side, skew_ns=skew)
        good = ra["status"] == "ok" and rb["status"] == "ok" and skew is not None and L.gate_ic14(skew) and not L.gate_skew_ok(skew)
        ok14 = ok14 and good
        skew_txt.append("%s s" % ("NA" if skew is None else "%.3f" % L.ns_to_s(skew)))
    put("IC14", ok14, "skews with a 0.200 s delayed second GO: %s (window 0.18-0.40 s, all rejected by the 40 ms rule)" % ", ".join(skew_txt))
    elapsed = rt.elapsed_ns()
    put("IC11", items_ic11_ok and elapsed < L.IC_WATCHDOG_NS,
        "A/A triple took %.1f s (window 30-240 s); whole run %.1f s (session clock %d min)" % (
            L.ns_to_s(t_aa), L.ns_to_s(elapsed), L.IC_WATCHDOG_NS // (60 * L.SEC)))


def probe_clock(rt, clk):
    """IC3: 20 ping-pong rounds with a child; the child's reading must lie between two readings of ours."""
    ok = 0
    ch = L.Child([sys.executable, rt.child_path, "--mode", "probe"], rt.env)
    rt.live.append(ch)
    try:
        for _ in range(L.IC3_ROUNDS):
            t1 = time.perf_counter_ns() if clk == "perf_counter_ns" else time.time_ns()
            ch.send("PING\n")
            line = rt.get_line(ch)
            t2 = time.perf_counter_ns() if clk == "perf_counter_ns" else time.time_ns()
            if line is None:
                break
            try:
                v = json.loads(line)["perf_ns" if clk == "perf_counter_ns" else "time_ns"]
            except (ValueError, KeyError):
                continue
            if t1 <= v <= t2:
                ok += 1
        ch.send("QUIT\n")
    except L.TrialFailure:
        pass
    finally:
        rt.release(ch)
    return ok


def ic13(rt, trials_p, put):
    """IC13: the control workload sleeps exactly 1.000 s in the timed region; the reported duration must be 0.99-1.25 s."""
    cpu0 = rt.pin_cpus[0] if rt.pin_cpus else None
    walls, ok = [], True
    for _ in range(L.IC_DUR_N):
        r = rt.run_single(L.CONTROL_WORKLOAD, 1, 0, 1, cpu0)
        record(trials_p, r, "ic13")
        if r["status"] != "ok" or not L.gate_ic13(r["wall_ns"]):
            ok = False
        walls.append(r.get("wall_ns"))
    put("IC13", ok, "reported durations: %s s (window 0.99-1.25 s)" % ", ".join("NA" if v is None else "%.3f" % L.ns_to_s(v) for v in walls))


def finish(machine, rt, items, notes, cal, stage, name, combined, pf_lines):
    rt.kill_all()
    cal_path = os.path.join(stage, "calibration.json")
    L.write_json(cal_path, cal)
    cal_hash = L.sha256_file(cal_path)
    ic_path = os.path.join(stage, "ic_result.json")

    def build(ic12_ok, ic12_detail):
        it = dict(items)
        it["IC12"] = {"pass": ic12_ok, "detail": ic12_detail}
        passed = sum(1 for v in it.values() if v["pass"])
        return {"machine": machine, "dir": name, "status": "DONE", "counted": True, "data_counted": False, "items": it,
                "passed": passed, "pass": passed == 14, "failed": sorted(k for k, v in it.items() if not v["pass"]),
                "calibration_sha256": cal_hash, "scripts_combined": combined, "preflight_lines": pf_lines,
                "hostname_sha256": L.hostname_sha256(), "nice": nice_value(),
                "ic10_ratios": notes.get("ic10_ratios"), "ic11_aa_triple_s": notes.get("ic11_aa_triple_s"),
                "elapsed_s": L.ns_to_s(rt.elapsed_ns()), "end_utc": L.utc_iso()}

    # IC12: pack a trial copy, check it with the library and with 04_verify_raw.py, then pack and copy the real folder
    tmp_parent = os.path.join(L.staging_root(), ".ic12_tmp")
    shutil.rmtree(tmp_parent, ignore_errors=True)
    os.makedirs(tmp_parent)
    tmp = os.path.join(tmp_parent, name)
    shutil.copytree(stage, tmp)
    L.write_json(os.path.join(tmp, "ic_result.json"), build(True, "provisional"))
    L.pack_folder(tmp)
    problems, _info = L.verify_folder(tmp)
    rc = subprocess.run([sys.executable, os.path.join(L.scripts_dir(), "04_verify_raw.py"), tmp], capture_output=True)
    ic12_ok = not problems and rc.returncode == 0
    detail = ("packed folder: hashes match for every file, 0 CR bytes, 04_verify_raw.py PASS" if ic12_ok
              else "FAILED: %s; 04_verify_raw.py exit %s" % ("; ".join(problems)[:200], rc.returncode))
    shutil.rmtree(tmp_parent, ignore_errors=True)
    items["IC12"] = {"pass": ic12_ok, "detail": detail}
    say_item("IC12", items["IC12"])
    result = build(ic12_ok, detail)
    L.write_json(ic_path, result)
    L.pack_folder(stage)
    open(os.path.join(L.staging_root(), name + ".FINALIZED"), "wb").close()
    ok, msg = L.copy_to_raw(stage, name)
    L.ledger_append(machine, "IC", phase="RESULT", counted=True, dir=name, passed=result["pass"], n_passed=result["passed"],
                    failed=result["failed"], scripts_combined=combined, end_epoch_ns=time.time_ns())
    if not ok:
        print("COPY ERROR: " + msg)
    print("Written: raw/%s" % name)
    print("Instrument check table, IC1 to IC14:")
    for k in ALL_ITEMS:
        say_item(k, result["items"][k])
    print("Lines to copy:")
    for ln in L.printed_commit_lines(name):
        print("  " + ln)
    if result["pass"] and ok:
        print("INSTRUMENT CHECK %s: PASS (14/14)" % machine)
    else:
        bad = [k for k in ALL_ITEMS if not result["items"][k]["pass"]]
        print("INSTRUMENT CHECK %s: FAIL (%d/14): %s" % (machine, result["passed"], ", ".join(
            "%s %s" % (k, result["items"][k]["detail"][:80]) for k in bad)))
    return bool(result["pass"] and ok)


def _on_term(signum, frame):
    raise KeyboardInterrupt()


if __name__ == "__main__":
    try:
        signal.signal(signal.SIGTERM, _on_term)
    except (ValueError, AttributeError):
        pass
    sys.exit(main())
