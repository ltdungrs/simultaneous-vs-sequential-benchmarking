"""runner_stub_test.py - development test of the parent side of the trial protocol, run against a STUB child.

Not one of the seven locked measurement files and not part of the protocol's data layout. The stub child never runs a
workload: it prints READY, waits for GO and sleeps 20 ms. So this test checks the parent's logic only (READY/GO, deadlines,
voiding rules V1-V4 and V7, recording order, packing, recovery) and measures nothing about the machine.
Run:  python3 runner_stub_test.py     (a few seconds; uses a temporary staging folder, writes nothing under raw/)
"""
import sys

sys.dont_write_bytecode = True

import json
import os
import tempfile
import textwrap
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import h02n1_lib as L  # noqa: E402

STUB = textwrap.dedent('''
    import sys, os, json, time
    a = sys.argv[1:]
    d = {a[i]: a[i + 1] for i in range(0, len(a), 2)}
    mode = os.environ.get("STUB_MODE", "normal")
    n = int(d["--n"])
    if mode == "noready":
        time.sleep(60)
    print("READY", flush=True)
    if sys.stdin.readline().strip() != "GO":
        sys.exit(3)
    t = time.time_ns()
    p = time.perf_counter_ns()
    time.sleep(json.loads(os.environ.get("STUB_DELAYS", "{}")).get(str(n), 0.02))
    wall = time.perf_counter_ns() - p
    code = "stub|%s|%d" % (d["--workload"], n) if mode != "badcode" else "wrong"
    print(json.dumps({"workload": d["--workload"], "n": n, "pid": os.getpid(), "start_perf_ns": p, "start_time_ns": t,
                      "wall_ns": wall, "cpu_ns": 1, "subblocks_ns": [wall // 20] * 20, "code": code, "peak_rss_bytes": 1000,
                      "cpu_set_mask": None, "cpu_read_mask": None}), flush=True)
    if mode == "exit1":
        sys.exit(1)
''')

FAILS = []
N = [0]


def check(name, cond, detail=""):
    N[0] += 1
    if not cond:
        FAILS.append(name)
        print("FAIL  %s %s" % (name, detail))


def refs_for(n_a):
    refs = {}
    for w in L.WORKLOADS:
        for n in (n_a, L.n_for_side(n_a, "inj")):
            refs[(w, n)] = "stub|%s|%d" % (w, n)
    return refs


def new_runner(stub, mode="normal", watchdog=L.SESSION_WATCHDOG_NS, delays=None):
    rt = L.Runner("mac", "perf_counter_ns", watchdog)
    rt.child_path = stub
    rt.env["STUB_MODE"] = mode
    rt.env["STUB_DELAYS"] = json.dumps(delays or {})
    return rt


def with_skews(rt, pattern):
    """Make pair attempt i start 'badly' (100 ms apart) when pattern[i] is False and well (1 us apart) when True."""
    orig = rt.run_pair
    counter = [0]

    def wrapped(workload, n_a, n_b, warmup, sub, cpu_a, cpu_b, spawn_first, go_first, go_delay_s=0.0):
        ra, rb, skew = orig(workload, n_a, n_b, warmup, sub, cpu_a, cpu_b, spawn_first, go_first, go_delay_s)
        good = pattern[counter[0]] if counter[0] < len(pattern) else True
        counter[0] += 1
        return ra, rb, (1000 if good else 100_000_000)
    rt.run_pair = wrapped
    return rt


def load_script(fname):
    import importlib.util
    spec = importlib.util.spec_from_file_location("sc_" + fname[:2], os.path.join(os.path.dirname(HERE), "scripts", fname))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def one_triple(rt, kind="aa", idx=0, power="AC", R=10, plan_i=0, diag=None, n_a=2000):
    plan = L.make_schedule(L.session_seed("mac", 1), "mac")["triples"][plan_i]
    recs = []
    d = diag or (lambda i: {"triple": idx, "read": i, "power": power})
    res = L.run_triple(rt, idx, plan, kind, n_a, refs_for(n_a), d, recs.append, R=R)
    return res, recs, plan


def main():
    with tempfile.TemporaryDirectory() as td:
        stub = os.path.join(td, "stub_child.py")
        with open(stub, "w") as f:
            f.write(STUB)
        # 1. a normal A/A triple
        rt = new_runner(stub)
        t0 = time.time()
        res, recs, plan = one_triple(rt)
        check("A/A triple valid", res["valid"], str(res["reasons"]))
        check("60 trials recorded (SEQ 20, RMIT 20, DUET 10 pairs)", len(recs) == 60, str(len(recs)))
        check("diag read 4 times", len(res["diag"]) == 4)
        check("walls: 10 per side per layout", all(len(res["walls"][l][s]) == 10 for l in L.LAYOUTS for s in "AB"))
        check("recorded in run order", [r["seq"] for r in recs] == sorted(r["seq"] for r in recs))
        check("layout order follows the plan", [r["layout"] for r in recs][0] == plan["layout_order"][0])
        check("A/A: both sides run the same n", {r["n"] for r in recs} == {2000})
        check("no child left alive", rt.live == [])
        check("DUET records carry the skew and the verdict", all("skew_ns" in r and "skew_ok" in r for r in recs if r["layout"] == "DUET"))
        check("v4 diff small", L.gate_v4_ok(res["v4_diff_ns"]))
        # 2. injected triple: B side runs 1.05 N_A
        rt = new_runner(stub)
        res, recs, plan = one_triple(rt, kind="inj")
        check("injected triple valid", res["valid"], str(res["reasons"]))
        check("injected: B runs 2100, A runs 2000", {r["n"] for r in recs if r["side"] == "B"} == {2100} and {r["n"] for r in recs if r["side"] == "A"} == {2000})
        # 3. failures
        rt = new_runner(stub, "exit1")
        res, recs, _ = one_triple(rt)
        check("exit code 1 voids the triple and stops it early", (not res["valid"]) and len(recs) < 60 and any("V2" in r for r in res["reasons"]), str(res["reasons"]))
        rt = new_runner(stub, "badcode")
        res, recs, _ = one_triple(rt)
        check("wrong work-check code voids the triple", (not res["valid"]) and any("code" in r for r in res["reasons"]), str(res["reasons"]))
        old = L.TRIAL_TIMEOUT_S
        L.TRIAL_TIMEOUT_S = 1
        try:
            rt = new_runner(stub, "noready")
            t1 = time.time()
            res, recs, _ = one_triple(rt)
            check("a child that never prints READY ends in a timeout, not a hang", (not res["valid"]) and time.time() - t1 < 15, str(res["reasons"]))
            check("timed-out child is killed", rt.live == [])
        finally:
            L.TRIAL_TIMEOUT_S = old
        # 4. V7 watchdog
        rt = new_runner(stub, watchdog=1)
        res, recs, _ = one_triple(rt)
        check("watchdog: invalid, TIME stop, no trial started", (not res["valid"]) and res["time_stop"] and len(recs) == 0)
        # 5. V1 power
        rt = new_runner(stub)
        res, recs, _ = one_triple(rt, power="BATT")
        check("power not AC at the first reading: POWER stop before any trial", (not res["valid"]) and res["power_stop"] and len(recs) == 0)
        n_reads = [0]

        def unplug_later(i):
            n_reads[0] += 1
            return {"triple": 0, "read": i, "power": "AC" if i < 2 else "BATT"}
        rt = new_runner(stub)
        res, recs, plan = one_triple(rt, diag=unplug_later)
        check("power lost after two layouts: POWER stop, third layout not run",
              res["power_stop"] and not res["valid"] and {r["layout"] for r in recs} == set(plan["layout_order"][:2]), str({r["layout"] for r in recs}))
        # 6. V3 start skew (C1): the triple is voided but every layout and the first 10 DUET pairs stay on disk (S2)
        old = L.SKEW_LIMIT_NS
        L.SKEW_LIMIT_NS = 1
        try:
            rt = new_runner(stub)
            res, recs, plan = one_triple(rt, plan_i=1)
            by = {l: [r for r in recs if r["layout"] == l] for l in L.LAYOUTS}
            check("C1 every pair skewed: triple void by V3", (not res["valid"]) and any("V3" in r for r in res["reasons"]), str(res["reasons"]))
            check("C1 the first 10 DUET pairs are on disk (20 trials), not 4 pairs", len(by["DUET"]) == 20 and res["attempts"] == 10, str(len(by["DUET"])))
            check("C1 SEQ and RMIT are complete (20 + 20 trials) and all four readings were taken", len(by["SEQ"]) == 20 and len(by["RMIT"]) == 20 and len(res["diag"]) == 4)
            check("C1 pair attempts 0..9 are numbered and carry skew_ok = False",
                  sorted({r["pair_attempt"] for r in by["DUET"]}) == list(range(10)) and not any(r["skew_ok"] for r in by["DUET"]))
        finally:
            L.SKEW_LIMIT_NS = old
        rt = with_skews(new_runner(stub), [False, False, False])
        res, recs, plan = one_triple(rt, plan_i=2)
        check("C1 boundary: exactly 3 skewed pairs are replaced and the triple stays valid (13 attempts)", res["valid"] and res["skewed"] == 3 and res["attempts"] == 13, str((res["valid"], res["skewed"], res["attempts"], res["reasons"])))
        rt = with_skews(new_runner(stub), [False, False, False, False])
        res, recs, plan = one_triple(rt, plan_i=2)
        by = {l: [r for r in recs if r["layout"] == l] for l in L.LAYOUTS}
        check("C1 boundary: a 4th skewed pair voids the triple (V3) ...", (not res["valid"]) and any("V3" in r for r in res["reasons"]) and res["skewed"] == 4, str(res["reasons"]))
        check("C1 ... and still the first 10 pairs, SEQ, RMIT and four readings are on disk (old code stopped after 4 pairs)",
              len(by["DUET"]) == 20 and len(by["SEQ"]) == 20 and len(by["RMIT"]) == 20 and len(res["diag"]) == 4, str((len(by["DUET"]), len(by["SEQ"]), len(by["RMIT"]))))
        rt = new_runner(stub, "exit1")
        res, recs, _ = one_triple(rt, plan_i=2)
        check("V2 still stops the triple at once (hard reason)", (not res["valid"]) and len(recs) < 60)
        # 7. IC14-like pair: second GO delayed by 0.2 s
        rt = new_runner(stub)
        ra, rb, skew = rt.run_pair("sha256_chain", 2000, 2000, 500, 100, None, None, "A", "A", go_delay_s=L.IC_SKEWCTL_DELAY_S)
        check("delayed second GO gives a skew in 0.18-0.40 s and is rejected by the 40 ms rule",
              skew is not None and L.gate_ic14(skew) and not L.gate_skew_ok(skew), str(skew))
        ra, rb, skew = rt.run_pair("sha256_chain", 2000, 2000, 500, 100, None, None, "B", "A")
        check("normal pair starts within 40 ms (stub, idle machine)", skew is not None and L.gate_skew_ok(skew), str(skew))
        # 7b. C7: the 20 s limit runs from each child's own GO, whichever result the parent reads first
        L.TRIAL_TIMEOUT_S = 1
        try:
            rt = new_runner(stub, delays={"2000": 0.7, "2100": 1.5})
            r1 = rt.run_single("sha256_chain", 2100, 500, 100, None)
            ra, rb, _s = rt.run_pair("sha256_chain", 2000, 2100, 500, 100, None, None, "A", "A")
            ra2, rb2, _s2 = rt.run_pair("sha256_chain", 2000, 2100, 500, 100, None, None, "B", "A")
            check("C7 a trial of 1.5 s with a 1 s limit fails alone, as side B waited for last, and as side B waited for first",
                  r1["status"] == rb["status"] == rb2["status"] == "fail", str((r1["status"], rb["status"], rb2["status"])))
            check("C7 the 0.7 s side is accepted when it is waited for first", ra["status"] == "ok")
            rt = new_runner(stub, delays={"2000": 1.5, "2100": 0.7})
            ra, rb, _s = rt.run_pair("sha256_chain", 2000, 2100, 500, 100, None, None, "B", "A")
            check("C7 the late one is side A this time: A fails, B ok", ra["status"] == "fail" and rb["status"] == "ok", str((ra["status"], rb["status"])))
        finally:
            L.TRIAL_TIMEOUT_S = 20
        # 7c. 04_verify_raw.py does not run while another process holds the lock (reviewer note, P:155)
        import subprocess
        home = os.path.join(td, "home")
        os.makedirs(os.path.join(home, ".h02n1_staging"))
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            with open(os.path.join(home, ".h02n1_staging", "lock"), "w") as f:
                json.dump({"pid": sleeper.pid, "kind": "session"}, f)
            p04 = os.path.join(os.path.dirname(HERE), "scripts", "04_verify_raw.py")
            r = subprocess.run([sys.executable, p04, "--scripts"], capture_output=True, text=True, env=dict(os.environ, HOME=home))
            check("04 refuses while another process holds the lock", r.returncode == 3 and "REFUSED" in r.stdout, r.stdout)
            sleeper.kill()
            sleeper.wait()
            r = subprocess.run([sys.executable, p04, "--scripts"], capture_output=True, text=True, env=dict(os.environ, HOME=home))
            check("04 runs again once the lock holder is gone (stale lock)", r.returncode in (0, 1) and "REFUSED" not in r.stdout, r.stdout)
        finally:
            sleeper.kill()
        # 8. IC3-like clock probe through the real child's probe mode is not run here (it needs the real child)
        # 9. packaging and recovery in a temporary staging folder
        real_staging, real_raw = L.staging_root, L.raw_dir
        L.staging_root = lambda: os.path.join(td, "staging")
        L.raw_dir = lambda: os.path.join(td, "raw")
        try:
            os.makedirs(L.staging_root())
            name = "sess_mac_01_20270101T000000Z"
            stage = os.path.join(L.staging_root(), name)
            os.makedirs(stage)
            hashes = L.script_hashes()
            sj = {"machine": "mac", "k": 1, "seed": 1, "fingerprint": {}, "state_changed": 0, "scripts_sha256": hashes,
                  "python_version": "x", "git_commit": "x", "start_utc": "x", "start_local": "x", "status": "RUNNING",
                  "reason": "", "truncated_lines": 0, "started_by": "test", "start_epoch_ns": 1}
            L.write_json(os.path.join(stage, "session.json"), sj)
            L.write_json(os.path.join(stage, "schedule.json"), {})
            for n in ("trials.jsonl", "diag.jsonl"):
                open(os.path.join(stage, n), "wb").close()
            L.append_jsonl(os.path.join(stage, "triples.jsonl"), {"triple": 0, "valid": True, "kind": "aa", "end_epoch_ns": 5})
            with open(os.path.join(stage, "triples.jsonl"), "ab") as f:
                f.write(b'{"triple": 1, "val')                                  # a line cut by an interruption
            L.ledger_append("mac", "STARTED", k=1, dir=name, local_date="2027-01-01", start_epoch_ns=1, fingerprint={}, seed=1)
            with open(os.path.join(L.staging_root(), "lock"), "wb") as f:
                f.write(json.dumps({"pid": 99999999, "kind": "session"}).encode())
            lines = []
            got = L.recover("mac", say=lines.append)
            check("recover packages the interrupted session", got == [name], str(lines))
            check("raw copy exists and verifies", os.path.isdir(os.path.join(td, "raw", name)) and L.verify_folder(os.path.join(td, "raw", name))[0] == [])
            with open(os.path.join(td, "raw", name, "session.json")) as f:
                out = json.load(f)
            check("status PARTIAL, reason INTERRUPTED, one valid triple, one cut line counted",
                  out["status"] == "PARTIAL" and out["reason"] == "INTERRUPTED" and out["valid_triples"] == 1 and out["truncated_lines"] == 1, str(out))
            check("stale lock removed", L.lock_read() is None)
            check("ledger has the STATUS line", any(r["event"] == "STATUS" and r["reason"] == "INTERRUPTED" for r in L.ledger_read("mac")))
            lines = []
            check("second recover: nothing pending", L.recover("mac", say=lines.append) == [] and "nothing pending" in lines[-1])
            # a session whose scripts changed is INTEGRITY-VOID
            name2 = "sess_mac_02_20270102T000000Z"
            stage2 = os.path.join(L.staging_root(), name2)
            os.makedirs(stage2)
            sj["k"] = 2
            sj["scripts_sha256"] = dict(hashes, **{"h02n1_lib.py": "0" * 64})
            L.write_json(os.path.join(stage2, "session.json"), sj)
            L.write_json(os.path.join(stage2, "schedule.json"), {})
            for n in ("trials.jsonl", "diag.jsonl", "triples.jsonl"):
                open(os.path.join(stage2, n), "wb").close()
            L.ledger_append("mac", "STARTED", k=2, dir=name2, local_date="2027-01-02", start_epoch_ns=2, fingerprint={}, seed=2)
            got = L.recover("mac", say=lambda s: None)
            with open(os.path.join(td, "raw", name2, "session.json")) as f:
                out2 = json.load(f)
            check("changed scripts: INTEGRITY-VOID (V6)", out2["status"] == "INTEGRITY-VOID" and out2["valid_triples"] == 0)
            # C5 a: died after the folder was created, before session.json existed (no STARTED line either)
            nm_a = "sess_mac_03_20270103T000000Z"
            os.makedirs(os.path.join(L.staging_root(), nm_a))
            # C5 b: session.json cut while it was being rewritten, one complete triple on disk
            nm_b = "sess_mac_04_20270104T000000Z"
            sb = os.path.join(L.staging_root(), nm_b)
            os.makedirs(sb)
            with open(os.path.join(sb, "session.json"), "w") as f:
                f.write('{"machine": "mac", "k": 4, "se')
            L.append_jsonl(os.path.join(sb, "triples.jsonl"), {"triple": 0, "valid": True, "kind": "aa", "end_epoch_ns": 9})
            L.ledger_append("mac", "STARTED", k=4, dir=nm_b, local_date="2027-01-04", start_epoch_ns=4, fingerprint={}, seed=4)
            # C5 c: diag.jsonl cut at the last line, everything else intact
            nm_c = "sess_mac_05_20270105T000000Z"
            sc = os.path.join(L.staging_root(), nm_c)
            os.makedirs(sc)
            sjc = dict(sj, k=5, scripts_sha256=hashes)
            L.write_json(os.path.join(sc, "session.json"), sjc)
            L.write_json(os.path.join(sc, "schedule.json"), {})
            open(os.path.join(sc, "trials.jsonl"), "wb").close()
            L.append_jsonl(os.path.join(sc, "triples.jsonl"), {"triple": 0, "valid": True, "kind": "aa", "end_epoch_ns": 11})
            L.append_jsonl(os.path.join(sc, "triples.jsonl"), {"triple": 1, "valid": True, "kind": "inj", "end_epoch_ns": 12})
            L.append_jsonl(os.path.join(sc, "diag.jsonl"), {"triple": 1, "read": 0})
            with open(os.path.join(sc, "diag.jsonl"), "ab") as f:
                f.write(b'{"triple": 1, "re')
            L.ledger_append("mac", "STARTED", k=5, dir=nm_c, local_date="2027-01-05", start_epoch_ns=5, fingerprint={}, seed=5)
            lines = []
            got = L.recover("mac", say=lines.append)
            check("C5 recover packages all three bad states without a crash (old code: crash on a and b, VOID on c)", sorted(got) == sorted([nm_a, nm_b, nm_c]), str(lines))
            for nm, want_valid in ((nm_a, 0), (nm_b, 1), (nm_c, 2)):
                folder = os.path.join(td, "raw", nm)
                problems, _ = L.verify_folder(folder)
                with open(os.path.join(folder, "session.json")) as f:
                    o = json.load(f)
                check("C5 %s: verifies, PARTIAL INTERRUPTED, %d valid triple(s) kept" % (nm[:11], want_valid),
                      problems == [] and o["status"] == "PARTIAL" and o["reason"] == "INTERRUPTED" and o["valid_triples"] == want_valid, str((problems, o.get("status"), o.get("valid_triples"))))
            with open(os.path.join(td, "raw", nm_c, "session.json")) as f:
                check("C5c the cut diag line is counted, the two triples are kept", json.load(f)["truncated_lines"] == 1)
            check("C5a/b rebuilt session.json says so and has the hostname hash", json.load(open(os.path.join(td, "raw", nm_a, "session.json"))).get("rebuilt_by_recover") is True
                  and len(json.load(open(os.path.join(td, "raw", nm_b, "session.json")))["hostname_sha256"]) == 64)
            check("C5 the ledger knows sessions 3, 4, 5 afterwards (numbers are not reused)", L.ledger_summary("mac")["next_k"] == 6)
            check("C5 no temporary file left in a packed folder", not [n for n in os.listdir(os.path.join(td, "raw", nm_b)) if n.endswith(".tmp")])
            # C6 b: an interrupted instrument-check run keeps the scripts hash of its START line, so the one free rerun is used up
            ic = load_script("02_instrument_check.py")
            nm_ic = "ic_mac_20270106T000000Z"
            icd = os.path.join(L.staging_root(), nm_ic)
            os.makedirs(icd)
            open(os.path.join(icd, "trials.jsonl"), "wb").close()
            L.ledger_append("mac", "IC", phase="START", counted=True, dir=nm_ic, scripts_combined="h1")
            check("C6b before the recovery the interrupted run has no result line", ic.rerun_problem("mac", "h1") is None)
            L.recover("mac", say=lambda t: None)
            res_rows = [r for r in L.ledger_read("mac") if r["event"] == "IC" and r.get("phase") == "RESULT" and r.get("dir") == nm_ic]
            check("C6b the RESULT line written by recover has scripts_combined from the START line", len(res_rows) == 1 and res_rows[0].get("scripts_combined") == "h1")
            check("C6b one rerun without changed code is still allowed after one interrupted run", ic.rerun_problem("mac", "h1") is None)
            nm_ic2 = "ic_mac_20270107T000000Z"
            os.makedirs(os.path.join(L.staging_root(), nm_ic2))
            open(os.path.join(L.staging_root(), nm_ic2, "trials.jsonl"), "wb").close()
            L.ledger_append("mac", "IC", phase="START", counted=True, dir=nm_ic2, scripts_combined="h1")
            L.recover("mac", say=lambda t: None)
            check("C6b a second interrupted run with unchanged scripts uses the rerun up (old code: still allowed)", ic.rerun_problem("mac", "h1") is not None)
        finally:
            L.staging_root, L.raw_dir = real_staging, real_raw
    if FAILS:
        print("RUNNER TEST FAILED (%d of %d checks): %s" % (len(FAILS), N[0], ", ".join(FAILS)))
        return 1
    print("checks run: %d" % N[0])
    print("RUNNER TEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
