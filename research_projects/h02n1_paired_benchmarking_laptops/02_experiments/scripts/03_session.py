"""03_session.py - one counted session: pre-flight, 15 triples, session clock, packing (protocol_lock.md P4-P6, Appendix A-C).

  03_session.py                       run one session (the only measuring command; one per machine at a time)
  03_session.py --smoke_test --n 1    one triple with R = 2 to exercise the machinery; not counted, not stored

The session writes into the staging folder (~/.h02n1_staging/), packs it with SHA-256 hashes, copies it to raw/ and
prints the git lines to copy. It prints no error, ratio, MAE, rho or kappa and stores none: those are computed only by
compute_metrics.py after the stop rule is met.
"""
import sys

sys.dont_write_bytecode = True

import json
import os
import platform
import shutil
import signal
import subprocess
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h02n1_lib as L  # noqa: E402

SCRIPT_DIR = L.scripts_dir()


class Refused(Exception):
    def __init__(self, kind, reason):
        Exception.__init__(self, reason)
        self.kind = kind                    # 'precondition' (not counted) or 'method' (counted)
        self.reason = reason


def rel(path):
    return L.rel_repo(path)


def run_in_root(argv, timeout=120):
    """Run a pre-flight command from the repository root. A command that runs out of time gives exit code 124 and the text
    'timeout', so that the pre-flight reports it as a failed row (a REFUSED line in the ledger), not as a crash."""
    try:
        p = subprocess.run(argv, cwd=L.repo_root(), capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "", "timeout after %s s" % timeout
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def sub04(flag):
    """Run `04_verify_raw.py <flag>` as the table of P5 prints it; return (rc, last output line)."""
    rc, out, err = run_in_root([sys.executable, os.path.join(SCRIPT_DIR, "04_verify_raw.py"), flag])
    lines = [x for x in (out + err).split("\n") if x.strip()]
    return rc, (lines[-1] if lines else "")


class Preflight:
    def __init__(self, machine):
        self.machine = machine
        self.lines = []

    def ok(self, name, detail):
        line = "preflight %-28s OK  %s" % (name, detail)
        self.lines.append(line)
        print(line)

    def fail(self, name, kind, reason):
        line = "preflight %-28s FAIL %s" % (name, reason)
        self.lines.append(line)
        print(line)
        raise Refused(kind, "%s: %s" % (name, reason))


def preflight(machine, pf, summary_holder):
    topic_rel = "research_projects/%s" % L.PROJECT
    scripts_rel = rel(SCRIPT_DIR)
    derived_rel = topic_rel + "/03_derived"
    raw_x = topic_rel + "/02_experiments/raw/x"

    # row: git tree clean in the script part
    rc, out, err = run_in_root(["git", "status", "--short", "--", scripts_rel, derived_rel])
    if rc != 0 or out.strip():
        pf.fail("git-clean", "method", "git status gave exit %s and %d line(s): %s" % (rc, len(out.splitlines()), out.strip()[:120]))
    pf.ok("git-clean", "no change in scripts/ or 03_derived/")

    # row: scripts are the locked version
    rc, last = sub04("--scripts")
    if rc != 0 or not last.startswith("SCRIPTS OK 7/7"):
        pf.fail("scripts-locked", "method", "04_verify_raw.py --scripts: %s" % last)
    pf.ok("scripts-locked", last)

    # row: no trace of the retired method (exit code 1 = no match is the good result)
    paths = [scripts_rel] + ([derived_rel] if os.path.isdir(os.path.join(L.repo_root(), derived_rel)) else [])
    needle = L.old_method_dirname()
    if shutil.which("grep"):
        rc, out, err = run_in_root(["grep", "-rn", needle] + paths)
        good = (rc == 1 and not out.strip())
        how = "grep exit %s" % rc
    else:
        hits = []
        for pth in paths:
            for dp, _dn, fn in os.walk(os.path.join(L.repo_root(), pth)):
                for f in fn:
                    with open(os.path.join(dp, f), "rb") as fh:
                        if needle.encode() in fh.read():
                            hits.append(f)
        good, how = (not hits), "python scan (no grep on this machine)"
    if not good:
        pf.fail("no-old-method", "method", "the old method's folder name was found (%s)" % how)
    pf.ok("no-old-method", "no line found (%s)" % how)

    # row: line-ending attribute and ignore rule
    rc, out, err = run_in_root(["git", "check-attr", "text", "--", raw_x])
    if rc != 0 or not out.strip().endswith("text: unset"):
        pf.fail("raw-attributes", "method", "git check-attr: %r" % out.strip()[:120])
    pf.ok("raw-attributes", out.strip().split(": ", 1)[-1] if ": " in out else out.strip())
    rc, out, err = run_in_root(["git", "check-ignore", raw_x + "/trials.jsonl"])
    if rc != 1 or out.strip():
        pf.fail("raw-not-ignored", "method", "git check-ignore exit %s output %r" % (rc, out.strip()[:120]))
    pf.ok("raw-not-ignored", "git check-ignore: no line, exit 1")

    # row: permission to run here
    rc, last = sub04("--go")
    if rc != 0 or not last.startswith("GO OK"):
        pf.fail("go", "precondition", last or "04_verify_raw.py --go failed")
    pf.ok("go", last)
    rc, last = sub04("--ic")
    if rc != 0 or not last.startswith("IC PASS 14/14"):
        pf.fail("instrument-check", "precondition", last or "04_verify_raw.py --ic failed")
    pf.ok("instrument-check", last)

    # row: machine state is readable (the STATE CHECK line is printed and kept)
    try:
        st = L.read_machine_state(machine)
    except Exception as e:                                   # a failure of the state check is a method problem
        pf.fail("state-check", "method", "01_state_check logic raised %s: %s" % (type(e).__name__, e))
    line = "STATE CHECK %s: class=%s" % (machine, st["class"])
    print(line)
    pf.ok("state-check", line)
    summary_holder["state"] = st

    # row: mains power
    p = L.read_power_retry()
    if p != "AC":
        pf.fail("power", "precondition", "power: %s (a counted session needs AC)" % p)
    pf.ok("power", "power: AC")
    try:
        nice = os.nice(0)
    except (AttributeError, OSError):
        nice = "n/a"
    pf.ok("priority", "process niceness %s (the default is 0; the session must not be started with a trailing &)" % nice)

    # row: free disk (python -c "import shutil;print(shutil.disk_usage('.').free//2**30)" from the repo root)
    free = shutil.disk_usage(L.repo_root()).free
    if not L.gate_disk_ok(free):
        pf.fail("disk", "precondition", "free %d GiB, need at least %d" % (free // 2**30, L.DISK_MIN_GIB))
    pf.ok("disk", "%d GiB free" % (free // 2**30))

    # row: python / OS version and calibration
    cal, ic_name, problems = L.load_calibration(machine)
    if cal is None or problems:
        pf.fail("calibration", "method", "; ".join(problems) or "calibration missing")
    if cal.get("python_version") != platform.python_version() or cal.get("os_version") != L.os_version() or cal.get("machine") != machine:
        pf.fail("calibration", "method", "python/os version differs from calibration.json (%s %s vs %s %s)" % (
            platform.python_version(), L.os_version(), cal.get("python_version"), cal.get("os_version")))
    drift = L.calibration_drift(machine, cal, st["fingerprint"])
    if drift:
        pf.fail("calibration", "method", "state differs from the instrument check that made calibration.json (%s); run the instrument check again on this state (P:105-107)" % ", ".join(drift))
    pf.ok("calibration", "CALIBRATION OK")
    pf.ok("calibration-source", "%s, python %s, os %s" % (ic_name, platform.python_version(), L.os_version()))
    summary_holder["cal"] = cal
    summary_holder["ic_name"] = ic_name

    # row: reference fingerprint and changes of method-relevant state
    s = L.ledger_summary(machine)
    ref_fp = s["started"][0].get("fingerprint") if s["started"] else None
    changed = L.fingerprint_changes(ref_fp, st["fingerprint"]) if ref_fp else []
    summary_holder["changed"] = changed
    summary_holder["ref_fp"] = ref_fp
    # P:105-107: a changed OS or Python version (or, on the Y545, the CPU boost index) is allowed once the instrument check has
    # been run again on that state (the calibration row above enforces it); the session then carries state_changed = 1.
    pf.ok("state-fingerprint", "changed fields since the first session: %s" % (", ".join(changed) if changed else "none"))

    # row: ledger rules: stop rule, ceilings, 2 sessions a day, 60 minutes
    now_ns = time.time_ns()
    sr = L.stop_reason(machine, now_ns)
    if sr:
        pf.fail("ledger-stop", "precondition", sr)
    cp = L.cadence_problem(machine, now_ns)
    if cp:
        pf.fail("ledger-cadence", "precondition", cp)
    pf.ok("ledger", "ledger: session %d of at most %d (target %d COMPLETE)" % (s["next_k"], L.MAX_SESSIONS, L.TARGET_COMPLETE))
    summary_holder["summary"] = s

    # row: smoke test (does not rerun this table; not counted; sees the lock held by this process)
    rc, out, err = run_in_root([sys.executable, os.path.join(SCRIPT_DIR, "03_session.py"), "--smoke_test", "--n", "1"], timeout=900)
    lines = [x for x in out.split("\n") if x.strip()]
    if rc != 0 or not lines or lines[-1] != "SMOKE OK":
        pf.fail("smoke-test", "method", "exit %s, last line %r %s" % (rc, lines[-1] if lines else "", err.strip()[-120:]))
    pf.ok("smoke-test", "SMOKE OK")

    # row: sleep clocks readable
    try:
        a = L.clock_pair_ns()
        b = L.clock_pair_ns()
        L.v4_sleep_diff_ns(a, b)
    except Exception as e:
        pf.fail("sleep-clocks", "method", "%s: %s" % (type(e).__name__, e))
    pf.ok("sleep-clocks", "sleep clocks: ok")


def smoke(n):
    machine = L.machine_id()
    cur = L.lock_read()
    if cur and L.pid_alive(cur.get("pid")) and cur.get("pid") != os.getppid():
        print("SMOKE FAIL: another measurement holds the lock (pid %s)" % cur.get("pid"))
        return 3
    cal, ic_name, problems = L.load_calibration(machine)
    if cal is None or problems:
        print("SMOKE FAIL: " + "; ".join(problems))
        return 1
    refs = L.reference_codes(cal)
    rt = L.Runner(machine, cal["shared_clock"], L.SESSION_WATCHDOG_NS, pin_cpus=cal.get("pin_cpus") if machine == "y545" else None)
    sched = L.make_schedule(L.DATA_SEED, machine)
    own = [os.getpid()]
    for i in range(n):
        plan = sched["triples"][i % len(sched["triples"])]
        res = L.run_triple(rt, i, plan, plan["kind"], cal["workloads"][plan["workload"]]["n_a"], refs,
                           lambda idx, _i=i: L.read_diag(_i, idx, own), lambda rec: None, R=2, counted=False)
        if not res["valid"]:
            print("SMOKE FAIL: triple %d: %s" % (i, "; ".join(res["reasons"])))
            return 1
    print("SMOKE OK")
    return 0


def session():
    sys.stdout.reconfigure(line_buffering=True)
    t_script_start = L.sleep_counting_ns()
    machine = L.machine_id()
    holder = {}
    awake = None
    locked = False
    stage = None
    try:
        try:
            L.ensure_staging()
        except OSError as e:
            print("REFUSED (method): staging folder not writable: %s" % e)
            return 3
        recover_lines = []
        L.recover(machine, say=lambda t: (print(t), recover_lines.append(t)))
        ok, msg = L.lock_acquire(machine, "session")
        if not ok:
            L.ledger_append(machine, "REFUSED", type="precondition", counted=False, reason=msg)
            print("REFUSED (precondition): %s" % msg)
            return 3
        locked = True
        print("lock: free")
        pf = Preflight(machine)
        pf.lines.append("lock: free")
        pf.lines.extend(recover_lines)
        try:
            awake = L.keep_awake_start()
            if awake is None:
                pf.fail("awake", "method", "could not hold the machine awake")
            pf.ok("awake", "awake: held")
            preflight(machine, pf, holder)
        except Refused as r:
            L.ledger_append(machine, "REFUSED", type=r.kind, counted=(r.kind == "method"), reason=r.reason)
            print("REFUSED (%s): %s" % (r.kind, r.reason))
            return 3
        cal, st, summary = holder["cal"], holder["state"], holder["summary"]
        k = summary["next_k"]
        seed = L.session_seed(machine, k)
        name = "sess_%s_%02d_%s" % (machine, k, L.utc_now_str())
        stage = os.path.join(L.staging_root(), name)
        os.makedirs(stage)
        now_ns = time.time_ns()
        fp = st["fingerprint"]
        changed = holder["changed"]
        L.ledger_append(machine, "STARTED", k=k, dir=name, local_date=L.local_date_str(), start_epoch_ns=now_ns,
                        fingerprint=fp, seed=seed)
        print("Session %d of at most %d on %s (COMPLETE so far: %d of %d)" % (k, L.MAX_SESSIONS, machine, summary["n_complete"], L.TARGET_COMPLETE))
        hashes = L.script_hashes()
        try:
            nice = os.nice(0)
        except (AttributeError, OSError):
            nice = None
        sj = {"machine": machine, "k": k, "seed": seed, "fingerprint": fp, "state_class": st["class"],
              "state_changed": 1 if changed else 0, "changed_fields": changed, "scripts_sha256": hashes,
              "python_version": platform.python_version(), "os_version": L.os_version(), "git_commit": L.git_head_commit(),
              "start_utc": L.utc_iso(), "start_local": L.local_iso(), "start_epoch_ns": now_ns, "status": "RUNNING",
              "reason": "", "truncated_lines": 0,
              "started_by": os.environ.get("H02N1_STARTED_BY") or ("research-worker agent (background command)" if machine == "mac" else "a person at the machine"),
              "hostname_sha256": L.hostname_sha256(),
              "nice": nice, "calibration_folder": holder["ic_name"], "shared_clock": cal["shared_clock"],
              "preflight_lines": pf.lines, "watchdog_started_before_preflight": True}
        if machine == "mac":
            rc, out, _e = L.run_cmd(["pmset", "-g", "therm"], timeout=10)
            sj["therm_start"] = L.crlf_to_lf(out.decode("utf-8", "replace"))
        L.write_json(os.path.join(stage, "session.json"), sj)
        sched = L.make_schedule(seed, machine)
        L.write_json(os.path.join(stage, "schedule.json"), sched)
        trials_p = os.path.join(stage, "trials.jsonl")
        triples_p = os.path.join(stage, "triples.jsonl")
        diag_p = os.path.join(stage, "diag.jsonl")
        for pth in (trials_p, triples_p, diag_p):
            open(pth, "wb").close()
        refs = L.reference_codes(cal)
        rt = L.Runner(machine, cal["shared_clock"], L.SESSION_WATCHDOG_NS, t0_counting_ns=t_script_start,
                      pin_cpus=cal.get("pin_cpus") if machine == "y545" else None)
        own = [os.getpid()] + ([awake.pid] if hasattr(awake, "pid") else [])
        status, reason = "COMPLETE", ""
        valid = aa_valid = ran = 0
        for plan in sched["triples"]:
            idx = plan["index"]
            try:
                rt.check_watchdog()
                res = L.run_triple(rt, idx, plan, plan["kind"], cal["workloads"][plan["workload"]]["n_a"], refs,
                                   lambda ri, _i=idx: _diag(diag_p, _i, ri, own),
                                   lambda rec: L.append_jsonl(trials_p, rec, sync=False))
            except L.WatchdogExpired:
                res = {"valid": False, "reasons": ["V7: session clock"], "diag": [], "attempts": 0, "skewed": 0,
                       "v4_diff_ns": None, "power_stop": False, "time_stop": True, "start_epoch_ns": time.time_ns(),
                       "end_epoch_ns": time.time_ns()}
            L.fsync_path(trials_p)
            L.fsync_path(diag_p)
            ran += 1
            line = {"triple": idx, "workload": plan["workload"], "kind": plan["kind"], "layout_order": plan["layout_order"],
                    "valid": bool(res["valid"]), "reasons": res["reasons"], "v4_diff_ns": res["v4_diff_ns"],
                    "power_reads": [d["power"] for d in res["diag"]], "duet_attempts": res["attempts"],
                    "duet_skewed_pairs": res["skewed"], "start_epoch_ns": res["start_epoch_ns"],
                    "end_epoch_ns": res["end_epoch_ns"], "end_utc": L.utc_iso()}
            L.append_jsonl(triples_p, line)                           # last write of the triple, then fsync
            if res["valid"]:
                valid += 1
                if plan["kind"] == "aa":
                    aa_valid += 1
                print("triple %02d/%d valid" % (ran, L.TRIPLES_PER_SESSION))
            else:
                print("triple %02d/%d invalid (%s)" % (ran, L.TRIPLES_PER_SESSION, "; ".join(res["reasons"])[:100]))
            if res["power_stop"]:
                status, reason = "PARTIAL", "POWER"
                break
            if res["time_stop"]:
                status, reason = "PARTIAL", "TIME"
                break
        if status == "COMPLETE" and not L.gate_session_complete(valid, aa_valid, ran == L.TRIPLES_PER_SESSION):
            status, reason = "PARTIAL", "YIELD"
        if L.script_hashes() != hashes or L.script_hashes() != _lock_hashes():
            status, reason = "INTEGRITY-VOID", "V6: the seven measurement files changed during the session"
            valid = aa_valid = 0
        if machine == "mac":
            rc, out, _e = L.run_cmd(["pmset", "-g", "therm"], timeout=10)
            with open(os.path.join(stage, "session.json"), "rb") as f:
                cur = json.loads(f.read().decode("utf-8"))
            cur["therm_end"] = L.crlf_to_lf(out.decode("utf-8", "replace"))
            L.write_json(os.path.join(stage, "session.json"), cur)
        end_ns = time.time_ns()
        status, ok_copy, msg, nm = L.package_session(stage, status, reason, valid, aa_valid, machine, k, end_ns)
        if not ok_copy:
            print("PACKING ERROR: " + msg)
            return 1
        print("Written: raw/%s" % nm)
        print("Lines to copy:")
        for ln in L.printed_commit_lines(nm):
            print("  " + ln)
        if status == "COMPLETE":
            print("SESSION %s: COMPLETE, valid triples %d/%d (A/A %d/10)" % (nm, valid, L.TRIPLES_PER_SESSION, aa_valid))
        elif status == "PARTIAL":
            print("SESSION %s: PARTIAL (%s), valid triples %d/%d (A/A %d/10)" % (nm, reason, valid, L.TRIPLES_PER_SESSION, aa_valid))
        else:
            print("SESSION %s: INTEGRITY-VOID (%s)" % (nm, reason))
        return 0
    except KeyboardInterrupt:
        print("interrupted: the staged session stays in ~/.h02n1_staging and is packaged as INTERRUPTED by --recover")
        return 130
    except Exception:
        traceback.print_exc()
        print("ERROR: the staged session (if any) stays in ~/.h02n1_staging and is packaged as INTERRUPTED by --recover")
        return 1
    finally:
        if locked:
            L.lock_release()
        L.keep_awake_stop(awake)


def _diag(path, tindex, read_index, own_pids):
    row = L.read_diag(tindex, read_index, own_pids)
    L.append_jsonl(path, row, sync=False)
    return row


def _lock_hashes():
    try:
        return L.read_scripts_lock()
    except (OSError, ValueError):
        return None


def _on_term(signum, frame):
    raise KeyboardInterrupt()


def main(argv):
    try:
        signal.signal(signal.SIGTERM, _on_term)
    except (ValueError, AttributeError):
        pass
    if "--smoke_test" in argv:
        n = 1
        if "--n" in argv:
            n = int(argv[argv.index("--n") + 1])
        return smoke(n)
    if argv:
        print("usage: 03_session.py   (no arguments)   or   03_session.py --smoke_test --n 1")
        return 2
    return session()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
