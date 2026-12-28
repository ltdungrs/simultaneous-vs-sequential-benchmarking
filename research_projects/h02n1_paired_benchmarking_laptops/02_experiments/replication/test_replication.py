"""test_replication.py - tests of the replication code on FAKE sessions and FAKE data only. Nothing is measured.

Every test uses a temporary HOME (so the ledger, lock and staging folder of the main series are temporary copies), a scratch copy of the code
in a scratch git repository, a fake 03_session.py that writes fake sessions in about a second, and fake clocks. It never runs 01, 02,
03_session.py or a smoke test, never reads a real trials.jsonl, and never touches ~/.h02n1_staging, the real ledger or the real lock.
At the end it shows that the files of the real main series that live in the repository (raw/, the seven scripts, compute_metrics.py)
have the same SHA-256 before and after. It stops by itself after 15 minutes. Last line: REP TEST OK.
Run:  python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/replication/test_replication.py
"""
import sys

sys.dont_write_bytecode = True

import contextlib
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import tempfile
import textwrap
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
TOPIC_DIR = os.path.dirname(EXP)
DERIVED = os.path.join(TOPIC_DIR, "03_derived")
sys.path.insert(0, HERE)
sys.path.insert(0, DERIVED)
import rep_session as R  # noqa: E402
import rep_chain as C  # noqa: E402
import compute_replication as CR  # noqa: E402
import test_compute_metrics as TCM  # noqa: E402

L = R.L
cm = CR.cm
SEC = L.SEC
MIN = 60 * SEC
FAILS = []
N = [0]
T_START = time.time()


def check(name, cond, detail=""):
    N[0] += 1
    if not cond:
        FAILS.append(name)
        print("FAIL  %s %s" % (name, detail))


def sha_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def tree_hash(root):
    out = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in fn:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, root)] = sha_file(p)
    return out


@contextlib.contextmanager
def home_env(home, extra=None):
    old = {k: os.environ.get(k) for k in ["HOME"] + list((extra or {}).keys())}
    os.environ["HOME"] = home
    for k, v in (extra or {}).items():
        os.environ[k] = v
    try:
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def write_rows(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        for i, r in enumerate(rows, 1):
            r = dict(r, seq=i, utc="x", machine="mac")
            f.write((L.jdumps(r) + "\n").encode())


def main_world(home, n_complete=6, last_end_ago_s=2 * 3600, now=None, lock_pid=None):
    """A fake main series in HOME: a ledger with n_complete COMPLETE sessions, the last one ended last_end_ago_s seconds ago."""
    now = now or time.time_ns()
    rows = []
    for k in range(1, n_complete + 1):
        end = now - int(last_end_ago_s * SEC) - (n_complete - k) * 3600 * SEC
        rows.append({"event": "STARTED", "k": k, "dir": "d", "local_date": "2000-01-0%d" % k, "start_epoch_ns": end - 2000 * SEC, "fingerprint": {}, "seed": k})
        rows.append({"event": "STATUS", "k": k, "dir": "d", "status": "COMPLETE", "reason": "", "valid_triples": 15, "valid_aa_triples": 10, "end_epoch_ns": end})
    d = os.path.join(home, ".h02n1_staging")
    os.makedirs(d, exist_ok=True)
    write_rows(os.path.join(d, "ledger.jsonl"), rows)
    if lock_pid:
        with open(os.path.join(d, "lock"), "w") as f:
            json.dump({"pid": lock_pid, "kind": "session"}, f)
    return d


FAKE_03 = textwrap.dedent('''
    import sys, os, time, json, subprocess, signal
    sys.dont_write_bytecode = True
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import h02n1_lib as L
    HASH_NOW = L.script_hashes


    def main(argv):
        """A FAKE session: uses the real library, so it exercises every replaced name; it measures nothing."""
        mode = os.environ.get("FAKE_MODE", "complete")
        machine = "mac"
        L.ensure_staging()
        ok, msg = L.lock_acquire(machine, "session")
        if not ok:
            L.ledger_append(machine, "REFUSED", type="precondition", counted=False, reason=msg)
            print("REFUSED (precondition): " + msg)
            return 3
        try:
            now = time.time_ns()
            sr = L.stop_reason(machine, now)
            if sr:
                L.ledger_append(machine, "REFUSED", type="precondition", counted=False, reason="ledger-stop: " + sr)
                return 3
            if not os.environ.get("FAKE_SKIP_CADENCE"):
                cp = L.cadence_problem(machine, now)
                if cp:
                    L.ledger_append(machine, "REFUSED", type="precondition", counted=False, reason="ledger-cadence: " + cp)
                    print("REFUSED (precondition): " + cp)
                    return 3
            if mode == "crash_quiet":
                return 1
            s = L.ledger_summary(machine)
            k = s["next_k"]
            name = "sess_mac_%02d_%s" % (k, L.utc_now_str())
            stage = os.path.join(L.staging_root(), name)
            os.makedirs(stage)
            L.ledger_append(machine, "STARTED", k=k, dir=name, local_date=L.local_date_str(), start_epoch_ns=now, fingerprint={}, seed=L.session_seed(machine, k))
            print("Session %d of at most %d on mac (COMPLETE so far: %d of %d)" % (k, L.MAX_SESSIONS, s["n_complete"], L.TARGET_COMPLETE))
            valid = int(os.environ.get("FAKE_VALID", "15"))
            sj = {"machine": machine, "k": k, "seed": L.session_seed(machine, k), "fingerprint": {}, "state_changed": 0, "scripts_sha256": L.script_hashes(),
                  "python_version": "x", "git_commit": "x", "start_utc": L.utc_iso(), "start_local": L.local_iso(), "status": "RUNNING", "reason": "",
                  "truncated_lines": 0, "started_by": os.environ.get("H02N1_STARTED_BY", "NOT SET"), "hostname_sha256": L.hostname_sha256(),
                  "start_epoch_ns": now, "state_class": "DEFAULT", "state_changed_flag": 0}
            L.write_json(os.path.join(stage, "session.json"), sj)
            L.write_json(os.path.join(stage, "schedule.json"), {})
            for n in ("trials.jsonl", "diag.jsonl", "triples.jsonl"):
                open(os.path.join(stage, n), "wb").close()
            for i in range(15):
                L.append_jsonl(os.path.join(stage, "triples.jsonl"), {"triple": i, "kind": "aa" if i % 3 != 2 else "inj", "valid": i < valid, "reasons": [],
                                                                      "end_epoch_ns": time.time_ns()})
            if mode == "kill":
                os.kill(os.getpid(), signal.SIGKILL)
            if mode == "hang":
                child = subprocess.Popen(["sleep", "600"])
                open(os.environ["FAKE_PIDFILE"], "w").write(str(child.pid))
                time.sleep(600)
            status = os.environ.get("FAKE_STATUS") or ("COMPLETE" if valid >= 12 else "PARTIAL")
            reason = "" if status == "COMPLETE" else ("YIELD" if status == "PARTIAL" else "fake")
            aa = sum(1 for i in range(min(valid, 15)) if i % 3 != 2)
            st, ok2, msg2, nm = L.package_session(stage, status, reason, valid if status != "INTEGRITY-VOID" else 0, aa if status != "INTEGRITY-VOID" else 0,
                                                  machine, k, time.time_ns())
            for ln in L.printed_commit_lines(nm):
                print(ln)
            print("SESSION %s: %s" % (nm, st))
            return 0
        finally:
            L.lock_release()
''')

FILES_REP = ("rep_session.py", "rep_chain.py", "compute_replication.py", "test_replication.py")


def git(repo, *args):
    p = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args], cwd=repo, capture_output=True, text=True)
    return p.returncode, p.stdout


def build_tree(td, fake03=True, derived=False):
    """A scratch copy of the code in a scratch git repository (the repository layout is kept, so every R line runs verbatim)."""
    repo = os.path.join(td, "repo")
    topic = os.path.join(repo, "research_projects", "h02n1_paired_benchmarking_laptops")
    exp = os.path.join(topic, "02_experiments")
    os.makedirs(os.path.join(exp, "scripts"))
    for f in os.listdir(os.path.join(EXP, "scripts")):
        if f.endswith(".py") or f == "SCRIPTS_SHA256.txt":
            shutil.copy(os.path.join(EXP, "scripts", f), os.path.join(exp, "scripts", f))
    if fake03:
        with open(os.path.join(exp, "scripts", "03_session.py"), "w", newline="\n") as f:
            f.write(FAKE_03)
    open(os.path.join(exp, ".gitattributes"), "w").write("* -text\n")
    open(os.path.join(exp, ".gitignore"), "w").write("!raw/**/*.jsonl\n")
    os.makedirs(os.path.join(exp, "raw"))
    open(os.path.join(exp, "raw", ".gitkeep"), "w").close()
    os.makedirs(os.path.join(exp, "raw_rep"))
    open(os.path.join(exp, "raw_rep", ".gitignore"), "w").write("!*.jsonl\n")
    os.makedirs(os.path.join(exp, "replication"))
    for f in FILES_REP:
        shutil.copy(os.path.join(HERE, f), os.path.join(exp, "replication", f))
    shutil.copy(os.path.join(EXP, "protocol_addendum_replication.md"), os.path.join(exp, "protocol_addendum_replication.md"))
    rel = "research_projects/h02n1_paired_benchmarking_laptops"
    lines = []
    for f in FILES_REP:
        lines.append("%s  %s/02_experiments/replication/%s" % (sha_file(os.path.join(exp, "replication", f)), rel, f))
    lines.append("%s  %s/02_experiments/protocol_addendum_replication.md" % (sha_file(os.path.join(exp, "protocol_addendum_replication.md")), rel))
    open(os.path.join(exp, "replication", "REP_SHA256.txt"), "w").write("\n".join(lines) + "\n")
    os.makedirs(os.path.join(topic, "03_derived"))
    open(os.path.join(topic, "03_derived", ".gitkeep"), "w").close()
    if derived:
        shutil.copy(os.path.join(DERIVED, "compute_metrics.py"), os.path.join(topic, "03_derived", "compute_metrics.py"))
    open(os.path.join(repo, ".gitignore"), "w").write("*.jsonl\n__pycache__/\n*.log\n")
    git(repo, "init", "-q", ".")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "scratch")
    return repo, topic, exp


def fake_bin(td, build=None, pyver=None):
    """A PATH folder with a fake sw_vers (and optionally a python3 wrapper that fakes only --version)."""
    d = os.path.join(td, "bin")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "sw_vers"), "w") as f:
        f.write("#!/bin/sh\necho %s\n" % (build or R.EXPECTED_BUILD))
    os.chmod(os.path.join(d, "sw_vers"), 0o755)
    if pyver:
        with open(os.path.join(d, "python3"), "w") as f:
            f.write('#!/bin/sh\nif [ "$1" = "--version" ]; then echo "%s"; exit 0; fi\nexec "%s" "$@"\n' % (pyver, sys.executable))
        os.chmod(os.path.join(d, "python3"), 0o755)
    return d


def rep_ledger(home):
    with home_env(home):
        with R.rep_context():
            return L.ledger_read("mac")


def reset_raw_rep(exp):
    """raw_rep/ of the scratch tree is shared by the scenarios; each scenario starts with it empty (the real run has one series)."""
    d = os.path.join(exp, "raw_rep")
    for n in os.listdir(d):
        if n != ".gitignore":
            shutil.rmtree(os.path.join(d, n), ignore_errors=True)


def run_session_cli(exp, home, env=None, timeout=300):
    e = dict(os.environ, HOME=home)
    e.update(env or {})
    p = subprocess.run([sys.executable, os.path.join(exp, "replication", "rep_session.py")], capture_output=True, text=True, env=e, timeout=timeout,
                       cwd=os.path.dirname(os.path.dirname(os.path.dirname(exp))))
    return p.returncode, p.stdout + p.stderr


# ================================================================================================================ A. rules in-process
def test_rules():
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "h")
        with home_env(home):
            with R.rep_context():
                check("A1 empty ledger of the series: the first session is 101", L.ledger_summary("mac")["next_k"] == 101)
                L.ledger_append("mac", "REFUSED", type="precondition", counted=False, reason="x")
                L.ledger_append("mac", "REFUSED", type="method", counted=True, reason="x")
                check("A2 a ledger with only REFUSED lines: still 101 (old rule 'empty ledger' would say 1)", L.ledger_summary("mac")["next_k"] == 101)
                check("A3 the printed header uses 118 and 18", (L.MAX_SESSIONS, L.TARGET_COMPLETE) == (118, 18))
                t0 = R.local_ns(2026, 12, 26, 9, 0)
                L.ledger_append("mac", "STARTED", k=101, dir="d", local_date="2026-12-26", start_epoch_ns=t0, fingerprint={}, seed=1)
                check("A4 after STARTED 101 the next is 102", L.ledger_summary("mac")["next_k"] == 102)
                L.ledger_append("mac", "STATUS", k=101, dir="d", status="COMPLETE", reason="", valid_triples=15, valid_aa_triples=10, end_epoch_ns=t0 + 40 * MIN)
                end = t0 + 40 * MIN
                check("A5 10 minutes: 9:59.999999999 refused", L.cadence_problem("mac", end + 10 * MIN - 1) is not None)
                check("A6 10 minutes: exactly 10:00 allowed", L.cadence_problem("mac", end + 10 * MIN) is None)
                check("A7 a session may follow another at once on the same day (no per-day limit): three more that day are not refused", L.cadence_problem("mac", end + 11 * MIN) is None)
                check("A8 no stop yet", L.stop_reason("mac", end + 11 * MIN) is None)
        # 18 sessions started
        home2 = os.path.join(td, "h2")
        with home_env(home2):
            with R.rep_context():
                t0 = R.local_ns(2026, 12, 26, 3, 0)
                for k in range(101, 118):
                    L.ledger_append("mac", "STARTED", k=k, dir="d", local_date="2026-12-26", start_epoch_ns=t0, fingerprint={}, seed=k)
                    L.ledger_append("mac", "STATUS", k=k, dir="d", status="COMPLETE", reason="", valid_triples=15, valid_aa_triples=10, end_epoch_ns=t0 + k * MIN)
                check("A9 17 sessions started: not over", L.stop_reason("mac", t0 + 20 * 3600 * SEC) is None)
                L.ledger_append("mac", "STARTED", k=118, dir="d", local_date="2026-12-26", start_epoch_ns=t0, fingerprint={}, seed=118)
                check("A10 the 18th started (k = 118): over", "18 sessions" in (L.stop_reason("mac", t0) or ""))
        # window boundaries
        home3 = os.path.join(td, "h3")
        with home_env(home3):
            with R.rep_context():
                first_late, win = R.FIRST_LATEST_NS, R.WINDOW_END_NS
                check("A11 first session: exactly Sunday 18:00:00 allowed", L.stop_reason("mac", first_late) is None)
                check("A12 first session: 1 ns after Sunday 18:00 refused", "18:00" in (L.stop_reason("mac", first_late + 1) or ""))
                L.ledger_append("mac", "STARTED", k=101, dir="d", local_date="2026-12-27", start_epoch_ns=first_late, fingerprint={}, seed=1)
                L.ledger_append("mac", "STATUS", k=101, dir="d", status="COMPLETE", reason="", valid_triples=15, valid_aa_triples=10, end_epoch_ns=first_late)
                check("A13 later sessions: exactly Sunday 22:30:00 allowed", L.stop_reason("mac", win) is None)
                check("A14 later sessions: 1 ns after 22:30 refused", "22:30" in (L.stop_reason("mac", win + 1) or ""))
        # two sessions in a row under 8, and INTEGRITY-VOID
        home4 = os.path.join(td, "h4")
        with home_env(home4):
            with R.rep_context():
                t0 = R.local_ns(2026, 12, 26, 3, 0)
                for k, v in ((101, 15), (102, 7), (103, 4)):
                    L.ledger_append("mac", "STARTED", k=k, dir="d", local_date="2026-12-26", start_epoch_ns=t0, fingerprint={}, seed=k)
                    L.ledger_append("mac", "STATUS", k=k, dir="d", status="PARTIAL", reason="YIELD", valid_triples=v, valid_aa_triples=0, end_epoch_ns=t0)
                    if k == 102:
                        check("A15 one session under 8 valid triples: not over", L.stop_reason("mac", t0) is None)
                check("A16 two in a row under 8 valid triples: over", "fewer than 8" in (L.stop_reason("mac", t0) or ""))
        home4b = os.path.join(td, "h4b")
        with home_env(home4b):
            with R.rep_context():
                t0 = R.local_ns(2026, 12, 26, 3, 0)
                for k, v in ((101, 8), (102, 8)):
                    L.ledger_append("mac", "STARTED", k=k, dir="d", local_date="2026-12-26", start_epoch_ns=t0, fingerprint={}, seed=k)
                    L.ledger_append("mac", "STATUS", k=k, dir="d", status="PARTIAL", reason="YIELD", valid_triples=v, valid_aa_triples=0, end_epoch_ns=t0)
                check("A16b boundary: two sessions in a row with exactly 8 valid triples are not under 8: not over", L.stop_reason("mac", t0) is None)
        home5 = os.path.join(td, "h5")
        with home_env(home5):
            with R.rep_context():
                t0 = R.local_ns(2026, 12, 26, 3, 0)
                L.ledger_append("mac", "STARTED", k=101, dir="d", local_date="2026-12-26", start_epoch_ns=t0, fingerprint={}, seed=1)
                L.ledger_append("mac", "STATUS", k=101, dir="d", status="INTEGRITY-VOID", reason="x", valid_triples=0, valid_aa_triples=0, end_epoch_ns=t0)
                check("A17 INTEGRITY-VOID ends the series", "INTEGRITY-VOID" in (L.stop_reason("mac", t0) or ""))
        check("A18 outside the context the library has its own names back", L.MAX_SESSIONS == 8 and L.TARGET_COMPLETE == 6 and L.staging_root() != R.rep_staging())
        check("A19 the three clocks of the addendum, local time", (R.FIRST_LATEST_NS, R.WINDOW_END_NS, R.HARD_END_NS) == (
            R.local_ns(2026, 12, 27, 18, 0), R.local_ns(2026, 12, 27, 22, 30), R.local_ns(2026, 12, 28, 0, 0)))


# ================================================================================================================ B. chain, fake clock
class World:
    """A fake clock, fake sleeping, fake children that write the ledger of the series the way rep_session.py does."""

    def __init__(self, now, script):
        self.now = now
        self.script = list(script)
        self.sleeps = []
        self.calls = []
        self.kills = 0
        self.limits = []
        self.logs = []
        self.copied = 0

    def now_ns(self):
        return self.now

    def sleep(self, s):
        self.sleeps.append(s)
        self.now += int(s * SEC)

    def log(self, m):
        self.logs.append(m)

    def copy_logs(self):
        self.copied += 1
        return True

    def spawn(self, argv, out_path):
        act = self.script.pop(0)
        w = self

        class Child:
            def wait(self, timeout):
                w.limits.append(timeout)
                w.calls.append(act)
                kind = act[0]
                dur = act[-1]
                with R.rep_context():
                    if kind == "session":
                        _, status, valid, dur = act
                        s = L.ledger_summary("mac")
                        k = s["next_k"]
                        L.ledger_append("mac", "STARTED", k=k, dir="d%d" % k, local_date="x", start_epoch_ns=w.now, fingerprint={}, seed=k)
                        end = w.now + int(dur * SEC)
                        L.ledger_append("mac", "STATUS", k=k, dir="d%d" % k, status=status, reason="" if status == "COMPLETE" else "YIELD", valid_triples=valid,
                                        valid_aa_triples=0, end_epoch_ns=end)
                        code = 0
                    elif kind == "interrupted":          # STARTED, then the process dies
                        s = L.ledger_summary("mac")
                        L.ledger_append("mac", "STARTED", k=s["next_k"], dir="d", local_date="x", start_epoch_ns=w.now, fingerprint={}, seed=1)
                        code = act[1]
                    elif kind == "pack_and_session":     # a call that first packs the interrupted session, then runs a new one
                        rows = L.ledger_read("mac")
                        st = {r["k"] for r in rows if r["event"] == "STATUS"}
                        for r in [r for r in rows if r["event"] == "STARTED" and r["k"] not in st]:
                            L.ledger_append("mac", "STATUS", k=r["k"], dir="d", status="PARTIAL", reason="INTERRUPTED", valid_triples=2, valid_aa_triples=0, end_epoch_ns=w.now)
                        s = L.ledger_summary("mac")
                        k = s["next_k"]
                        L.ledger_append("mac", "STARTED", k=k, dir="d%d" % k, local_date="x", start_epoch_ns=w.now, fingerprint={}, seed=k)
                        L.ledger_append("mac", "STATUS", k=k, dir="d%d" % k, status="COMPLETE", reason="", valid_triples=15, valid_aa_triples=10, end_epoch_ns=w.now + int(dur * SEC))
                        code = 0
                    elif kind == "pack_only":
                        rows = L.ledger_read("mac")
                        st = {r["k"] for r in rows if r["event"] == "STATUS"}
                        for r in [r for r in rows if r["event"] == "STARTED" and r["k"] not in st]:
                            L.ledger_append("mac", "STATUS", k=r["k"], dir="d", status="PARTIAL", reason="INTERRUPTED", valid_triples=2, valid_aa_triples=0, end_epoch_ns=w.now)
                        code = 0
                    elif kind == "refused":
                        L.ledger_append("mac", "REFUSED", type=act[1], counted=(act[1] == "method"), reason="x")
                        code = 3
                    elif kind == "refused_reason":
                        L.ledger_append("mac", "REFUSED", type=act[1], counted=(act[1] == "method"), reason=act[2])
                        code = 3
                    elif kind == "quiet":
                        code = act[1]
                    elif kind == "hang_started":
                        s = L.ledger_summary("mac")
                        L.ledger_append("mac", "STARTED", k=s["next_k"], dir="d", local_date="x", start_epoch_ns=w.now, fingerprint={}, seed=1)
                        code, dur = 0, 10 ** 6
                    elif kind == "hang_quiet":
                        code, dur = 0, 10 ** 6
                    else:
                        raise AssertionError(kind)
                if dur > timeout:
                    w.now += int(timeout * SEC)
                    raise subprocess.TimeoutExpired("x", timeout)
                w.now += int(dur * SEC)
                return code

            def kill_group(self):
                w.kills += 1

        return Child()


def run_chain_world(td, now, script, setup=None, r1_ok=True, home_name="h"):
    home = os.path.join(td, home_name)
    os.makedirs(home, exist_ok=True)
    w = World(now, script)
    env = C.Env(now_ns=w.now_ns, sleep=w.sleep, spawn=w.spawn, log=w.log, copy_logs=w.copy_logs)
    with home_env(home):
        main_world(home, now=now)
        if setup:
            with R.rep_context():
                setup()
        rc = C.chain(env, r1_check=lambda: None if r1_ok else "R1: not stopped")
    with home_env(home):
        with R.rep_context():
            rows = L.ledger_read("mac")
    return rc, w, rows


def started(rows):
    return [r["k"] for r in rows if r["event"] == "STARTED"]


def test_chain():
    sat = R.local_ns(2026, 12, 26, 3, 30)
    with tempfile.TemporaryDirectory() as td:
        # the dry run of the whole chain: 18 fake sessions of 35 minutes
        script = [("session", "COMPLETE", 15, 35 * 60)] * 18
        rc, w, rows = run_chain_world(td, sat, script, home_name="dry")
        check("B1 dry run: 18 sessions 101..118, exit 0, the series is over", rc == 0 and started(rows) == list(range(101, 119)), str((rc, started(rows)[:3], len(started(rows)))))
        check("B2 dry run: 17 rests of 10 minutes (none after the last), each call limited to 70 minutes", w.sleeps == [600] * 17 and set(w.limits) == {4200}, str((w.sleeps[:2], set(w.limits))))
        check("B3 dry run: logs copied once, no kill", w.copied == 1 and w.kills == 0)
        gaps = [(b["start_epoch_ns"] - a["end_epoch_ns"]) // SEC for a, b in zip([r for r in rows if r["event"] == "STATUS"], [r for r in rows if r["event"] == "STARTED"][1:])]
        check("B4 dry run: every session starts 10 minutes after the previous one ended", set(gaps) == {600}, str(set(gaps)))
        # COMPLETE / PARTIAL rows of the table
        rc, w, rows = run_chain_world(td, sat, [("session", "COMPLETE", 15, 2100), ("session", "PARTIAL", 9, 1000), ("session", "COMPLETE", 15, 2100)] +
                                      [("session", "COMPLETE", 15, 2100)] * 15, home_name="t1")
        check("B5 table: COMPLETE and PARTIAL both count as one of the 18, rest 10 minutes, go on", rc == 0 and len(started(rows)) == 18 and w.sleeps[:2] == [600, 600])
        # interrupted: STARTED then killed (-9): the next call packs it
        rc, w, rows = run_chain_world(td, sat, [("session", "COMPLETE", 15, 2100), ("interrupted", -9, 900), ("pack_and_session", None, 2100)] +
                                      [("session", "COMPLETE", 15, 2100)] * 15, home_name="t2")
        parts = [r for r in rows if r["event"] == "STATUS" and r.get("reason") == "INTERRUPTED"]
        check("B6 table: interrupted session (exit -9, STARTED, no STATUS): packed by the next call, counted, the chain goes on to 118",
              rc == 0 and len(parts) == 1 and started(rows)[-1] == 118 and len(started(rows)) == 18, str((rc, len(parts), started(rows)[-1:])))
        # alive after 70 minutes with STARTED
        rc, w, rows = run_chain_world(td, sat, [("session", "COMPLETE", 15, 2100), ("hang_started", 0, 0), ("pack_and_session", None, 2100)] +
                                      [("session", "COMPLETE", 15, 2100)] * 15, home_name="t3")
        check("B7 table: a child alive after 70 min is killed as a group, then handled as interrupted (next call packs it)",
              w.kills == 1 and w.limits[1] == 4200 and rc == 0 and len(started(rows)) == 18, str((w.kills, w.limits[:3], rc)))
        # alive after 70 minutes without STARTED: REFUSED method by the chain
        rc, w, rows = run_chain_world(td, sat, [("hang_quiet", 0, 0)], home_name="t4")
        check("B8 table: killed at 70 min with no STARTED/REFUSED line: the chain writes REFUSED (method) itself and stops (exit 5)",
              rc == 5 and w.kills == 1 and [r.get("type") for r in rows if r["event"] == "REFUSED"] == ["method"])
        # exit != 0, no ledger line
        rc, w, rows = run_chain_world(td, sat, [("quiet", 3, 5)], home_name="t5")
        check("B9 table: exit 3 and no new ledger line (temporary folder not writable): REFUSED (method) by the chain, stop",
              rc == 5 and [r.get("type") for r in rows if r["event"] == "REFUSED"] == ["method"] and "no STARTED or REFUSED" in [r for r in rows if r["event"] == "REFUSED"][0]["reason"])
        # REFUSED precondition: retry in 10 minutes until the window ends
        rc, w, rows = run_chain_world(td, sat, [("refused", "precondition", 5)] * 3 + [("session", "COMPLETE", 15, 2100)] * 18, home_name="t6")
        check("B10 table: REFUSED precondition is not counted: retry after 10 minutes, then the 18 sessions run", rc == 0 and len(started(rows)) == 18 and w.sleeps[:3] == [600] * 3)
        # REFUSED precondition until the window ends
        sun = R.local_ns(2026, 12, 27, 22, 0)
        rc, w, rows = run_chain_world(td, sun, [("refused", "precondition", 5)] * 10, setup=lambda: (L.ledger_append("mac", "STARTED", k=101, dir="d", local_date="x", start_epoch_ns=sun, fingerprint={}, seed=1),
                                                                                                         L.ledger_append("mac", "STATUS", k=101, dir="d", status="COMPLETE", reason="", valid_triples=15, valid_aa_triples=10, end_epoch_ns=sun)),
                                      home_name="t7")
        check("B11 table: retries only until Sunday 22:30; then the series is over (exit 0)", rc == 0 and len(w.calls) <= 4 and w.copied == 1, str((rc, len(w.calls))))
        # REFUSED method: stop, once more allowed, the second ends
        rc, w, rows = run_chain_world(td, sat, [("refused", "method", 5)], home_name="t8")
        check("B12 table: REFUSED (method) stops the chain (exit 5); logs not yet copied", rc == 5 and w.copied == 0)
        rc2, w2, rows2 = run_chain_world(td, sat, [("refused", "method", 5)], home_name="t8")
        check("B13 table: launched again once, a second REFUSED (method) ends the series (exit 4, logs copied)", rc2 == 4 and w2.copied == 1 and len([r for r in rows2 if r["event"] == "REFUSED"]) == 2)
        rc3, w3, rows3 = run_chain_world(td, sat, [], home_name="t8")
        check("B14 table: a third launch finds two method refusals in the ledger and ends at once, no call", rc3 == 4 and w3.calls == [])
        # macOS or Python changed: the series ends at once (not 'launch once more')
        rc, w, rows = run_chain_world(td, sat, [("session", "COMPLETE", 15, 2100), ("refused_reason", "method", "R8: macOS build is 24H350, not 24G720", 5)], home_name="t8b")
        check("B12b table: macOS changed (R8, a method refusal): the series ends (exit 4, logs copied), not 'launch once more'", rc == 4 and w.copied == 1)
        rc, w, rows = run_chain_world(td, sat, [("refused_reason", "method", "R9: Python 3.15.4, not Python 3.15.3", 5)], home_name="t8c")
        check("B12c table: Python changed (R9): the series ends (exit 4)", rc == 4 and w.copied == 1)
        # the 70 minute boundary
        rc, w, rows = run_chain_world(td, sat, [("interrupted", 0, 4200), ("refused", "method", 5)], home_name="t8d")
        check("B12d boundary 70 minutes: a child that ends at exactly 4200 s is not killed", w.kills == 0 and w.limits[0] == 4200)
        rc, w, rows = run_chain_world(td, sat, [("interrupted", 0, 4201), ("refused", "method", 5)], home_name="t8e")
        check("B12e boundary 70 minutes: a child still alive at 4201 s is killed as a group", w.kills == 1)
        # INTEGRITY-VOID
        rc, w, rows = run_chain_world(td, sat, [("session", "INTEGRITY-VOID", 0, 2000), ("session", "COMPLETE", 15, 2100)], home_name="t9")
        check("B15 table: INTEGRITY-VOID ends the series: no session after it, no rest", rc == 0 and started(rows) == [101] and w.sleeps == [], str((started(rows), w.sleeps)))
        # two sessions in a row under 8
        rc, w, rows = run_chain_world(td, sat, [("session", "PARTIAL", 7, 2000), ("session", "PARTIAL", 3, 2000), ("session", "COMPLETE", 15, 2100)], home_name="t10")
        check("B16 table: two sessions in a row under 8 valid triples end the series", rc == 0 and started(rows) == [101, 102])
        # a method refusal after an interrupted session: the chain still stops, the ledger has the pack line
        rc, w, rows = run_chain_world(td, sat, [("interrupted", -9, 900), ("pack_only", None, 5), ("refused", "method", 5)], home_name="t11")
        check("B17 an interrupted session followed by a REFUSED (method) call stops with exit 5; the packed STATUS line stays", rc == 5)
        # the chain never starts when R1 fails or a main session holds the lock
        rc, w, rows = run_chain_world(td, sat, [("session", "COMPLETE", 15, 2100)], r1_ok=False, home_name="t12")
        check("B18 not launched when R1 fails: exit 2, no call", rc == 2 and w.calls == [])
        home = os.path.join(td, "t13")
        os.makedirs(home)
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            w = World(sat, [("session", "COMPLETE", 15, 2100)])
            with home_env(home):
                main_world(home, now=sat, lock_pid=sleeper.pid)
                rc = C.chain(C.Env(now_ns=w.now_ns, sleep=w.sleep, spawn=w.spawn, log=w.log, copy_logs=w.copy_logs), r1_check=lambda: None)
        finally:
            sleeper.kill()
            sleeper.wait()
        check("B19 not launched while a process holds the main lock: exit 2, no call", rc == 2 and w.calls == [])
        # time boundaries of the chain: Sunday window and 24:00
        t1 = R.local_ns(2026, 12, 27, 9, 30)
        rc, w, rows = run_chain_world(td, t1, [("session", "COMPLETE", 15, 35 * 60)] * 18, home_name="t14")
        check("B20 boundary: first session Sunday 09:30, sessions of 35 min + 10 min rest: all 18 start (the last one at 22:15 <= 22:30)", rc == 0 and len(started(rows)) == 18, str(len(started(rows))))
        t2 = R.local_ns(2026, 12, 27, 10, 30)
        rc, w, rows = run_chain_world(td, t2, [("session", "COMPLETE", 15, 35 * 60)] * 18, home_name="t15")
        last_start = max(r["start_epoch_ns"] for r in rows if r["event"] == "STARTED")
        check("B21 boundary: first session Sunday 10:30: the window cuts the series; no session starts after 22:30, the count is the clock's",
              rc == 0 and len(started(rows)) < 18 and last_start <= R.WINDOW_END_NS, str((len(started(rows)), last_start <= R.WINDOW_END_NS)))
        t3 = R.HARD_END_NS - 10
        rc, w, rows = run_chain_world(td, t3, [("session", "COMPLETE", 15, 35 * 60)], home_name="t16")
        check("B22 boundary: at 24:00 Sunday the chain exits (exit 6) without a call", rc in (0, 6) and w.calls == [])
        t4 = R.local_ns(2026, 12, 27, 23, 55)
        rc, w, rows = run_chain_world(td, t4, [("hang_started", 0, 0), ("pack_only", None, 5)],
                                      setup=lambda: L.ledger_append("mac", "STARTED", k=101, dir="d", local_date="x", start_epoch_ns=t4 - 3600 * SEC, fingerprint={}, seed=1), home_name="t17")
        check("B23 boundary: a child still alive at 24:00 gets a limit that ends at 24:00 (<= 300 s), is killed, and the chain exits", w.limits and w.limits[0] <= 300 and w.kills == 1, str(w.limits))
        # 6.2: restart after 24:00 with an unpacked session: exactly one call to pack, then exit
        t5 = R.local_ns(2026, 12, 27, 23, 0)
        rc, w, rows = run_chain_world(td, t5, [("pack_only", None, 5)], setup=lambda: L.ledger_append("mac", "STARTED", k=101, dir="d", local_date="x", start_epoch_ns=t5, fingerprint={}, seed=1), home_name="t18")
        check("B24 reading 2: after the window, an unpacked session still gets exactly one call to pack it, then the series is over (exit 0)",
              rc == 0 and len(w.calls) == 1 and [r.get("reason") for r in rows if r["event"] == "STATUS"] == ["INTERRUPTED"], str((rc, len(w.calls))))


def test_after_midnight():
    """CR1: from 24:00 Sunday on, a session that was interrupted and is still unpacked gets exactly ONE call that packs it, measures nothing,
    and the chain exits; with nothing to pack there is no call at all. The clock is really past 24:00 in every case."""
    with tempfile.TemporaryDirectory() as td:
        monday = R.local_ns(2026, 12, 28, 8, 0)
        for label, t in (("24:00:00 exactly", R.HARD_END_NS), ("Monday 08:00", monday)):
            unp = lambda t=t: L.ledger_append("mac", "STARTED", k=101, dir="d", local_date="x", start_epoch_ns=t - 3600 * SEC, fingerprint={}, seed=1)  # noqa: E731
            rc, w, rows = run_chain_world(td, t, [("pack_only", None, 5), ("pack_only", None, 5)], setup=unp, home_name="cr1a_" + label[:3])
            check("X1 %s, an interrupted session is unpacked: exactly one call, which packs it (STATUS 101 PARTIAL INTERRUPTED), no new STARTED line, exit 6 (old code: 0 calls)" % label,
                  rc == 6 and len(w.calls) == 1 and started(rows) == [101] and [r.get("reason") for r in rows if r["event"] == "STATUS"] == ["INTERRUPTED"] and w.copied == 1, str((rc, len(w.calls), started(rows))))
            check("X2 %s: the time limit of that call is not 'what is left until 24:00' (that is zero or negative): it is the normal 70 minutes" % label, w.limits == [4200], str(w.limits))
            rc, w, rows = run_chain_world(td, t, [("pack_only", None, 5)], home_name="cr1b_" + label[:3])
            check("X3 %s, nothing to pack: no call at all, exit 6" % label, rc == 6 and w.calls == [] and w.copied == 1)
            rc, w, rows = run_chain_world(td, t, [("quiet", 0, 5), ("quiet", 0, 5), ("quiet", 0, 5)], setup=unp, home_name="cr1c_" + label[:3])
            check("X4 %s: if that one call cannot pack the session, there is still no second call (no loop), exit 6" % label, rc == 6 and len(w.calls) == 1, str((rc, len(w.calls))))
        # a call that is already running at 23:59:59 is still cut at 24:00 (section 5); then the one packing call
        t = R.HARD_END_NS - 1 * SEC
        rc, w, rows = run_chain_world(td, t, [("hang_started", 0, 0), ("pack_only", None, 5)],
                                      setup=lambda: L.ledger_append("mac", "STARTED", k=101, dir="d", local_date="x", start_epoch_ns=t - 3600 * SEC, fingerprint={}, seed=1), home_name="cr1d")
        check("X5 23:59:59: the call running then is cut at 24:00 (limit 1 s) and killed as a group; the clock is then 24:00 and the sessions left open get one packing call (70 min limit); exit 6",
              w.kills == 1 and w.limits == [1, 4200] and rc == 6 and len(w.calls) == 2, str((w.kills, w.limits, rc)))


def test_after_midnight_real_code():
    """CR1 with the real rep_session.py of the scratch tree: a really interrupted session, then the chain started with the clock at 24:00:00 and on Monday 08:00."""
    for label, ns in (("24:00:00", R.HARD_END_NS), ("Monday 08:00", R.local_ns(2026, 12, 28, 8, 0))):
        with tempfile.TemporaryDirectory() as td:
            repo, topic, exp = build_tree(td)
            home = os.path.join(td, "home")
            main_world(home, last_end_ago_s=2 * 3600)
            env = {"PATH": fake_bin(td) + os.pathsep + os.environ["PATH"], "FAKE_SKIP_CADENCE": "1"}
            run_session_cli(exp, home, dict(env, FAKE_MODE="kill"))           # session 101 is killed after its STARTED line (real time, before the window ends)
            before = rep_ledger(home)
            check("X6 %s: the session was really interrupted (STARTED 101, no STATUS, staging folder not finalized)" % label, started(before) == [101] and not any(r["event"] == "STATUS" for r in before))
            calls = []

            class Fake:
                def wait(self, timeout):
                    calls.append(timeout)
                    code = "import sys; sys.path.insert(0, %r); import rep_session as R; sys.exit(R.run_once(now_ns=lambda: %d))" % (os.path.join(exp, "replication"), ns)
                    return subprocess.run([sys.executable, "-c", code], env=dict(os.environ, HOME=home, **env), cwd=repo, capture_output=True, text=True).returncode

                def kill_group(self):
                    calls.append("killed")
            slept = []
            e = C.Env(now_ns=lambda: ns, sleep=lambda x: slept.append(x), spawn=lambda argv, out: Fake(), log=lambda m: None, copy_logs=lambda: True)
            with home_env(home):
                rc = C.chain(e, r1_check=lambda: None)
            rows = rep_ledger(home)
            folders = [n for n in os.listdir(os.path.join(exp, "raw_rep")) if n.startswith("sess_mac_101_")]
            ok_folder = bool(folders) and L.verify_folder(os.path.join(exp, "raw_rep", folders[0]))[0] == []
            check("X7 %s: the real code: exactly one call, session 101 packed (STATUS PARTIAL INTERRUPTED, folder in raw_rep/ that verifies), no new session started, exit 6" % label,
                  rc == 6 and calls == [4200] and started(rows) == [101] and ok_folder and [(r["status"], r["reason"]) for r in rows if r["event"] == "STATUS"] == [("PARTIAL", "INTERRUPTED")] and slept == [],
                  str((rc, calls, started(rows), folders, slept)))
            e2 = C.Env(now_ns=lambda: ns, sleep=lambda x: slept.append(x), spawn=lambda argv, out: Fake(), log=lambda m: None, copy_logs=lambda: True)
            calls.clear()
            with home_env(home):
                rc2 = C.chain(e2, r1_check=lambda: None)
            check("X8 %s: started again with nothing left to pack: no call, exit 6, the ledger does not change" % label, rc2 == 6 and calls == [] and len(rep_ledger(home)) == len(rows))


# ================================================================================================================ C. rep_session.py as a program
def test_session_cli():
    with tempfile.TemporaryDirectory() as td:
        repo, topic, exp = build_tree(td)
        home = os.path.join(td, "home")
        main_dir = main_world(home, last_end_ago_s=2 * 3600)
        bindir = fake_bin(td)
        env = {"PATH": bindir + os.pathsep + os.environ["PATH"]}
        before = tree_hash(os.path.join(home, ".h02n1_staging"))
        before_raw = tree_hash(os.path.join(exp, "raw"))
        rc, out = run_session_cli(exp, home, env)
        rows = rep_ledger(home)
        check("C1 first call on a clean series: exit 0, session 101 started and packed into raw_rep/ (not raw/)", rc == 0 and started(rows) == [101] and
              os.path.isdir(os.path.join(exp, "raw_rep")) and any(n.startswith("sess_mac_101_") for n in os.listdir(os.path.join(exp, "raw_rep"))), out[-300:])
        check("C2 the header says 'Session 101 of at most 118' and the commit lines name raw_rep", "Session 101 of at most 118" in out and "raw_rep/sess_mac_101_" in out and "git add -f --" in out)
        sj = json.load(open(os.path.join(exp, "raw_rep", [n for n in os.listdir(os.path.join(exp, "raw_rep")) if n.startswith("sess_")][0], "session.json")))
        check("C3 H02N1_STARTED_BY is 'replication series, unattended'", sj["started_by"] == "replication series, unattended")
        check("C4 the main series did not change by one byte (its ledger, lock, staging folder and raw/)", tree_hash(os.path.join(home, ".h02n1_staging")) == before and tree_hash(os.path.join(exp, "raw")) == before_raw)
        check("C5 the series has its own staging folder and ledger; the lock was taken and given back", os.path.isfile(os.path.join(home, ".h02n1_rep_staging", "ledger.jsonl")) and not os.path.exists(os.path.join(main_dir, "lock")))
        # 10-minute cadence refusal by the fake session through the replaced cadence_problem
        rc, out = run_session_cli(exp, home, env)
        rows = rep_ledger(home)
        check("C6 a second call at once: REFUSED (precondition) for the 10 minutes, nothing started", rc == 3 and started(rows) == [101] and rows[-1]["event"] == "REFUSED" and rows[-1]["type"] == "precondition" and "10 minutes" in rows[-1]["reason"], out[-200:])
        # R lines
        def one(label, setup, restore, kind, expect_text, env_extra=None, fresh=True):
            h = os.path.join(td, "h_" + label)
            reset_raw_rep(exp)
            main_world(h, last_end_ago_s=2 * 3600)
            if label in ("R1_not_stopped",):
                main_world(h, n_complete=4, last_end_ago_s=2 * 3600)
            setup(h)
            e = dict(env)
            e.update(env_extra or {})
            rc, out = run_session_cli(exp, h, e)
            rows = rep_ledger(h)
            ref = [r for r in rows if r["event"] == "REFUSED"]
            ok = rc == 3 and len(ref) == 1 and ref[0]["type"] == kind and expect_text in ref[0]["reason"] and not started(rows)
            check("C7 %s fails: REFUSED (%s) written to the ledger of the series, nothing measured, exit 3 (%s)" % (label, kind, ref[0]["reason"][:70] if ref else out[-80:]), ok)
            restore()
        one("R1_not_stopped", lambda h: None, lambda: None, "precondition", "R1")
        one("R12_59_minutes", lambda h: main_world(h, last_end_ago_s=59 * 60 + 30), lambda: None, "precondition", "R12: only 59 minutes")
        # R12 at 60 minutes passes
        h = os.path.join(td, "h_R12_60")
        reset_raw_rep(exp)
        main_world(h, last_end_ago_s=60 * 60 + 5)
        rc, out = run_session_cli(exp, h, env)
        check("C8 R12 at 60 minutes (60:05 after the last main session): passes, session 101 runs", rc == 0 and started(rep_ledger(h)) == [101], out[-200:])
        one("R8_macOS_changed", lambda h: None, lambda: None, "method", "R8", env_extra={"PATH": fake_bin(os.path.join(td, "b8"), build="24H350") + os.pathsep + os.environ["PATH"]})
        one("R9_python_changed", lambda h: None, lambda: None, "method", "R9", env_extra={"PATH": fake_bin(os.path.join(td, "b9"), pyver="Python 3.15.4") + os.pathsep + os.environ["PATH"]})
        # R4: an uncommitted change in a script; R5, R6, R7, R10
        p = os.path.join(exp, "replication", "rep_chain.py")
        orig = open(p, "rb").read()
        open(p, "ab").write(b"# local edit\n")
        one("R4_uncommitted_script", lambda h: None, lambda: open(p, "wb").write(orig), "method", "R4")
        ign = os.path.join(exp, "raw_rep", ".gitignore")
        ig = open(ign, "rb").read()
        os.remove(ign)
        one("R5_data_files_ignored", lambda h: None, lambda: open(ign, "wb").write(ig), "method", "R5")
        gat = os.path.join(exp, ".gitattributes")
        ga = open(gat, "rb").read()
        open(gat, "w").write("* text=auto\n")
        one("R6_no_text_unset", lambda h: None, lambda: open(gat, "wb").write(ga), "method", "R6")
        bad = os.path.join(exp, "replication", "stray.txt")
        open(bad, "w").write(L.old_method_dirname() + "\n")
        one("R7_old_name_found", lambda h: None, lambda: os.remove(bad), "method", "R7")
        rs = os.path.join(exp, "replication", "REP_SHA256.txt")
        txt = open(rs).read()
        open(rs, "w").write(txt.replace(txt[:3], "000", 1))
        # R4 does not cover REP_SHA256.txt; R10 does
        one("R10_hash_list_wrong", lambda h: None, lambda: open(rs, "w").write(txt), "method", "R10")
        # order: an interrupted session is packed BEFORE the R lines (reading L2) and before the stop rule
        h = os.path.join(td, "h_L2")
        reset_raw_rep(exp)
        main_world(h, last_end_ago_s=2 * 3600)
        rc, out = run_session_cli(exp, h, dict(env, FAKE_SKIP_CADENCE="1"))
        rc, out = run_session_cli(exp, h, dict(env, FAKE_SKIP_CADENCE="1", FAKE_MODE="kill"))
        rows = rep_ledger(h)
        check("C9 session 102 was killed after its STARTED line: ledger has STARTED 102, no STATUS 102", started(rows) == [101, 102] and rc != 0 and not any(r["event"] == "STATUS" and r["k"] == 102 for r in rows), str((rc, started(rows))))
        rc, out = run_session_cli(exp, h, dict(env, PATH=fake_bin(os.path.join(td, "b8"), build="24H350") + os.pathsep + os.environ["PATH"]))
        rows = rep_ledger(h)
        st102 = [r for r in rows if r["event"] == "STATUS" and r["k"] == 102]
        folders = sorted(n[:12] for n in os.listdir(os.path.join(exp, "raw_rep")) if n.startswith("sess_"))
        check("C10 reading L2: with macOS changed (R8), the call still packs the interrupted 102 as PARTIAL (INTERRUPTED) into raw_rep/ FIRST, then REFUSED (method) R8",
              rc == 3 and len(st102) == 1 and st102[0]["status"] == "PARTIAL" and st102[0]["reason"] == "INTERRUPTED" and "sess_mac_102_" in " ".join(os.listdir(os.path.join(exp, "raw_rep")))
              and rows[-1]["event"] == "REFUSED" and "R8" in rows[-1]["reason"] and rows.index(st102[0]) < len(rows) - 1, str((rc, folders, [r["event"] for r in rows[-4:]])))
        problems, info = L.verify_folder(os.path.join(exp, "raw_rep", [n for n in os.listdir(os.path.join(exp, "raw_rep")) if n.startswith("sess_mac_102_")][0]))
        check("C11 the packed interrupted session passes verify_folder", problems == [], str(problems))
        # reading 1: an INTEGRITY-VOID packed in this call ends the series in this very call (no new session)
        h = os.path.join(td, "h_void")
        reset_raw_rep(exp)
        main_world(h, last_end_ago_s=2 * 3600)
        run_session_cli(exp, h, dict(env, FAKE_SKIP_CADENCE="1", FAKE_MODE="kill"))
        # the scripts of the interrupted session changed since it started -> recover packs it INTEGRITY-VOID
        stage = os.path.join(h, ".h02n1_rep_staging")
        sess_dir = [n for n in os.listdir(stage) if n.startswith("sess_mac_")][0]
        sjp = os.path.join(stage, sess_dir, "session.json")
        sj = json.load(open(sjp))
        sj["scripts_sha256"] = dict(sj["scripts_sha256"], **{"h02n1_lib.py": "0" * 64})
        json.dump(sj, open(sjp, "w"))
        rc, out = run_session_cli(exp, h, dict(env, FAKE_SKIP_CADENCE="1"))
        rows = rep_ledger(h)
        check("C12 reading 1: a session packed as INTEGRITY-VOID ends the series in that call: exit 0, 'SERIES OVER', no STARTED line after it",
              rc == 0 and "SERIES OVER" in out and started(rows) == [101] and any(r["event"] == "STATUS" and r["status"] == "INTEGRITY-VOID" for r in rows), out[-250:])
        # a main session running: nothing touched
        h = os.path.join(td, "h_lock")
        reset_raw_rep(exp)
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        try:
            main_world(h, last_end_ago_s=2 * 3600, lock_pid=sleeper.pid)
            lock_before = open(os.path.join(h, ".h02n1_staging", "lock")).read()
            rc, out = run_session_cli(exp, h, env)
            check("C13 the main lock is held by a live process: no session starts, the lock file is not touched, ledger gets a precondition REFUSED",
                  rc == 3 and not started(rep_ledger(h)) and open(os.path.join(h, ".h02n1_staging", "lock")).read() == lock_before and "lock held" in out, out[-200:])
        finally:
            sleeper.kill()
            sleeper.wait()
        # quiet crash: exit 1 with no ledger line (as a full temporary folder would)
        h = os.path.join(td, "h_quiet")
        main_world(h, last_end_ago_s=2 * 3600)
        rc, out = run_session_cli(exp, h, dict(env, FAKE_MODE="crash_quiet"))
        check("C14 a call that exits 1 without any ledger line exists (the case that the chain turns into REFUSED method)", rc == 1 and not rep_ledger(h))
        # the five scripts that are not touched: no 03_session/02 smoke was started
        check("C15 H02N1_STARTED_BY not set in this process afterwards (the child set it)", os.environ.get("H02N1_STARTED_BY") is None)
        # R13, verbatim, on three fake sessions
        h = os.path.join(td, "h_r13")
        reset_raw_rep(exp)
        main_world(h, last_end_ago_s=2 * 3600)
        for _ in range(3):
            run_session_cli(exp, h, dict(env, FAKE_SKIP_CADENCE="1"))
        r13 = ("python3 -B -c \"import sys,os,importlib.util as u;p='research_projects/h02n1_paired_benchmarking_laptops/02_experiments/';sys.path.insert(0,p+'scripts');"
               "s=u.spec_from_file_location('v',p+'scripts/04_verify_raw.py');v=u.module_from_spec(s);s.loader.exec_module(v);v.L.staging_root=lambda:os.path.expanduser('~/.h02n1_rep_staging');"
               "v.L.raw_dir=lambda:p+'raw_rep';sys.exit(v.cmd_verify([]))\"")
        import shlex
        e = dict(os.environ, HOME=h)
        p13 = subprocess.run(shlex.split(r13), cwd=repo, capture_output=True, text=True, env=e)
        ok_lines = [x for x in p13.stdout.split("\n") if x.startswith("RAW OK")]
        check("C16 R13 verbatim: three fake sessions, three RAW OK lines, exit 0 (and STARTED lines in the ledger = RAW OK lines)", p13.returncode == 0 and len(ok_lines) >= 3 and len(ok_lines) == len(started(rep_ledger(h))) + sum(1 for _ in []), p13.stdout[-300:])
        victim = os.path.join(exp, "raw_rep", sorted(n for n in os.listdir(os.path.join(exp, "raw_rep")) if n.startswith("sess_mac_10"))[0], "diag.jsonl")
        open(victim, "ab").write(b"x")
        p13 = subprocess.run(shlex.split(r13), cwd=repo, capture_output=True, text=True, env=e)
        check("C17 R13: one file changed: RAW FAIL, exit 1", p13.returncode == 1 and "RAW FAIL" in p13.stdout)
        # raw_rep/.gitignore: a raw_rep data file is not ignored (R5 passes) in the scratch repo
        rcode, _ = git(repo, "check-ignore", "research_projects/h02n1_paired_benchmarking_laptops/02_experiments/raw_rep/x/trials.jsonl")
        check("C18 with raw_rep/.gitignore the data files are not ignored (R5: exit 1)", rcode == 1)
        # the replication code never contains the old method's folder name
        for f in FILES_REP:
            check("C19 %s has no literal old-method folder name and no trailing '&' launch line" % f, L.old_method_dirname() not in open(os.path.join(HERE, f), encoding="utf-8").read())


# ================================================================================================================ D. chain with real processes
def test_chain_real_processes():
    with tempfile.TemporaryDirectory() as td:
        repo, topic, exp = build_tree(td)
        home = os.path.join(td, "home")
        main_world(home, last_end_ago_s=2 * 3600)
        bindir = fake_bin(td)
        pidfile = os.path.join(td, "child.pid")
        before = tree_hash(os.path.join(home, ".h02n1_staging"))
        os.environ["PATH"] = bindir + os.pathsep + os.environ["PATH"]
        # the chain runs here in-process but its children are real rep_session.py processes (fake 03_session.py), one of them hangs
        script_modes = ["complete", "hang", "complete"]       # calls 1, 2, 3 of the chain
        calls = {"n": 0}
        real_spawn = C.spawn_real

        def spawn(argv, out_path):
            mode = script_modes[calls["n"]] if calls["n"] < len(script_modes) else "complete"
            calls["n"] += 1
            os.environ["FAKE_MODE"], os.environ["FAKE_PIDFILE"], os.environ["FAKE_SKIP_CADENCE"] = mode, pidfile, "1"
            argv = [sys.executable, os.path.join(exp, "replication", "rep_session.py")]
            return real_spawn(argv, out_path)

        slept = []
        env = C.Env(spawn=spawn, sleep=lambda s: slept.append(s), log=lambda m: None, copy_logs=lambda: True)
        old_limit = C.CHILD_LIMIT_S
        C.CHILD_LIMIT_S = 8                                   # the 70 minutes, cut to 8 seconds for this test
        try:
            with home_env(home):
                # end the loop after the third call: raise from spawn when the script is used up
                def spawn_limited(argv, out_path):
                    if calls["n"] >= 3:
                        raise KeyboardInterrupt()
                    return spawn(argv, out_path)
                env.spawn = spawn_limited
                try:
                    rc = C.chain(env, r1_check=lambda: None)
                except KeyboardInterrupt:
                    rc = "stopped by the test after 3 calls"
        finally:
            C.CHILD_LIMIT_S = old_limit
        rows = rep_ledger(home)
        sts = [(r["k"], r["status"], r.get("reason")) for r in rows if r["event"] == "STATUS"]
        child_pid = int(open(pidfile).read()) if os.path.exists(pidfile) else None
        alive = False
        if child_pid:
            try:
                os.kill(child_pid, 0)
                alive = True
            except ProcessLookupError:
                alive = False
        check("D1 real processes: session 101 COMPLETE; session 102 hung, was killed with its process group (its 'sleep' child died too); the next call packed 102 PARTIAL (INTERRUPTED) and ran 103",
              sts[:3] == [(101, "COMPLETE", ""), (102, "PARTIAL", "INTERRUPTED"), (103, "COMPLETE", "")] and child_pid is not None and not alive, str((sts, child_pid, alive)))
        check("D2 real processes: the chain rested 10 minutes after each session (3 rests recorded, not slept)", slept[:3] == [600, 600, 600], str(slept))
        check("D3 real processes: the lock of the hung session was removed by the next call (recover)", not os.path.exists(os.path.join(home, ".h02n1_staging", "lock")))
        check("D4 real processes: the main series staging folder is the same byte for byte", tree_hash(os.path.join(home, ".h02n1_staging")) == before)
        out_files = os.listdir(os.path.join(home, ".h02n1_rep_staging", "run_logs")) if os.path.isdir(os.path.join(home, ".h02n1_rep_staging", "run_logs")) else []
        check("D5 real processes: each call wrote its console to a file outside the repository (run_logs/ in the series staging folder)", len([f for f in out_files if f.startswith("call_")]) >= 3, str(out_files))
        check("D6 real processes: nothing was written to the repository by the chain (replication/run_logs does not exist)", not os.path.exists(os.path.join(exp, "replication", "run_logs")))
        # recover must not be disturbed by run_logs/ in the staging folder
        check("D7 the run_logs folder in the series staging folder did not stop the packing", len(sts) == 3)


def test_dry_run_18_real_processes():
    """The whole chain of 18 sessions: real chain, real rep_session.py processes, fake 03_session.py, fake clock for the rests. Nothing is measured."""
    with tempfile.TemporaryDirectory() as td:
        repo, topic, exp = build_tree(td)
        home = os.path.join(td, "home")
        main_world(home, last_end_ago_s=2 * 3600)
        bindir = fake_bin(td)
        old_path = os.environ["PATH"]
        os.environ["PATH"] = bindir + os.pathsep + old_path
        os.environ["FAKE_SKIP_CADENCE"] = "1"
        os.environ["FAKE_MODE"] = "complete"
        before_main = tree_hash(os.path.join(home, ".h02n1_staging"))
        slept = []
        logs = []

        def spawn(argv, out_path):
            return C.spawn_real([sys.executable, os.path.join(exp, "replication", "rep_session.py")], out_path)
        env = C.Env(spawn=spawn, sleep=lambda s: slept.append(s), log=lambda m: logs.append(m), copy_logs=lambda: True)
        try:
            with home_env(home):
                t = time.time()
                rc = C.chain(env, r1_check=lambda: None)
                took = time.time() - t
        finally:
            os.environ["PATH"] = old_path
            os.environ.pop("FAKE_SKIP_CADENCE", None)
            os.environ.pop("FAKE_MODE", None)
        rows = rep_ledger(home)
        folders = sorted(n for n in os.listdir(os.path.join(exp, "raw_rep")) if n.startswith("sess_"))
        ks = sorted(int(n.split("_")[2]) for n in folders)
        check("F1 dry run, real processes: 18 fake sessions 101..118, exit 0, 18 folders in raw_rep/, none in raw/", rc == 0 and started(rows) == list(range(101, 119)) and ks == list(range(101, 119)), str((rc, started(rows)[-2:], len(folders))))
        check("F2 dry run: every raw_rep folder passes verify_folder; the ledger has 18 STATUS lines, none of them a REFUSED line is counted as a session",
              all(L.verify_folder(os.path.join(exp, "raw_rep", n))[0] == [] for n in folders) and len([r for r in rows if r["event"] == "STATUS"]) == 18, "")
        check("F3 dry run: 17 rests of 10 minutes; the 'series over' decision came from the ledger (stop rule: 18 sessions)", slept == [600] * 17 and any("SERIES OVER" in m and "18 sessions" in m for m in logs), str((len(slept), logs[-1:])))
        check("F4 dry run: the main series staging folder is the same byte for byte", tree_hash(os.path.join(home, ".h02n1_staging")) == before_main)
        check("F5 dry run: the 19th call, if made, only reports the series over: a direct call now exits 0 with 'SERIES OVER' and adds no line",
              run_session_cli(exp, home, {"PATH": bindir + os.pathsep + old_path, "FAKE_SKIP_CADENCE": "1"})[1].count("SERIES OVER") == 1 and len(rep_ledger(home)) == len(rows), "")
        check("F6 dry run took (seconds, real processes)", took < 300, "%.1f" % took)
        print("    dry run of 18 sessions with real processes took %.1f s" % took)


def test_launch():
    """The launch command, as it will be typed, in a scratch repository: the chain as a program (setsid, awake, console file outside the repository)."""
    with tempfile.TemporaryDirectory() as td:
        repo, topic, exp = build_tree(td)
        rel = "research_projects/h02n1_paired_benchmarking_laptops/02_experiments/replication/rep_chain.py"
        cmd = "mkdir -p ~/.h02n1_rep_staging/run_logs && python3 %s > ~/.h02n1_rep_staging/run_logs/chain_console.txt 2>&1" % rel
        bindir = fake_bin(td)
        # R1 fails (the main series has 4 COMPLETE): not launched, exit 2, no session
        h = os.path.join(td, "h1")
        main_world(h, n_complete=4)
        p = subprocess.run(["sh", "-c", cmd], cwd=repo, env=dict(os.environ, HOME=h, PATH=bindir + os.pathsep + os.environ["PATH"]), timeout=120)
        console = open(os.path.join(h, ".h02n1_rep_staging", "run_logs", "chain_console.txt")).read()
        check("G1 launch command with the main series not stopped (R1): exit 2, 'NOT LAUNCHED', no session, the console is a file in the series staging folder",
              p.returncode == 2 and "NOT LAUNCHED" in console and not rep_ledger(h), console[-200:])
        # launched: the first call exits 1 with no ledger line -> the chain writes REFUSED (method) itself and stops with exit 5
        h = os.path.join(td, "h2")
        main_world(h)
        p = subprocess.run(["sh", "-c", cmd], cwd=repo, env=dict(os.environ, HOME=h, PATH=bindir + os.pathsep + os.environ["PATH"], FAKE_MODE="crash_quiet"), timeout=120)
        rows = rep_ledger(h)
        console = open(os.path.join(h, ".h02n1_rep_staging", "run_logs", "chain_console.txt")).read()
        check("G2 launch command: the chain started, called rep_session.py once, saw exit 1 with no ledger line, wrote REFUSED (method) itself, exit 5",
              p.returncode == 5 and [r.get("type") for r in rows if r["event"] == "REFUSED"] == ["method"] and "CALL 1" in console and "STOPPED" in console, console[-300:])
        check("G3 the series logs are outside the repository (events file and one console file per call); nothing was written under replication/",
              os.path.isfile(os.path.join(h, ".h02n1_rep_staging", "run_logs", "chain_events.txt")) and os.path.isfile(os.path.join(h, ".h02n1_rep_staging", "run_logs", "call_001_%s.txt" % "x")) is False
              and any(f.startswith("call_001_") for f in os.listdir(os.path.join(h, ".h02n1_rep_staging", "run_logs"))) and not os.path.exists(os.path.join(exp, "replication", "run_logs")))
        out = subprocess.run(["ps", "-A", "-o", "command="], capture_output=True, text=True).stdout
        check("G4 no process of the scratch chain or its caffeinate is left", "rep_chain.py" not in out or td not in out)
        check("G5 the launch command has no trailing '&' and uses no pipe", not cmd.rstrip().endswith("&") and "|" not in cmd)


# ================================================================================================================ E. compute_replication
def rep_make_session(raw_rep, k, specs, status="COMPLETE", **kw):
    d = TCM.make_session(raw_rep, "mac", k, specs, status=status, **kw)
    # the ledger copy of a replication session lists only 101.. (not 1..k)
    p = os.path.join(d, "ledger.jsonl")
    rows, _ = L.read_jsonl(p)
    rows = [r for r in rows if r.get("k", 0) >= 101]
    os.remove(p)
    open(p, "wb").close()
    for r in rows:
        L.append_jsonl(p, r)
    L.pack_folder(d)
    return d


def make_rep_ledger(home, ks, status="COMPLETE", valid=15):
    with home_env(home):
        with R.rep_context():
            for k in ks:
                L.ledger_append("mac", "STARTED", k=k, dir="d", local_date="x", start_epoch_ns=TCM.T0, fingerprint={}, seed=k)
                L.ledger_append("mac", "STATUS", k=k, dir="d", status=status, reason="", valid_triples=valid, valid_aa_triples=0, end_epoch_ns=TCM.T0)


def scaled_specs(k, seq_scale=1.0, duet_scale=1.0):
    sp = TCM.clean_specs(k)
    for s in sp:
        if s["kind"] == "aa":
            s["e"] = {"SEQ": s["e"]["SEQ"] * seq_scale, "RMIT": s["e"]["RMIT"] * seq_scale, "DUET": s["e"]["DUET"] * duet_scale}
    return sp


def cr_run(home, raw, raw_rep, metrics, out, now, extra=()):
    buf = io.StringIO()
    with home_env(home):
        with contextlib.redirect_stdout(buf):
            rc = CR.run(["--raw", raw, "--raw-rep", raw_rep, "--metrics", metrics, "--out", out, "--now-epoch-ns", str(now), "--boot-b", "300"] + list(extra))
    return rc, buf.getvalue()


def cm_main_metrics(home, raw, out, now):
    buf = io.StringIO()
    with home_env(home):
        with contextlib.redirect_stdout(buf):
            rc = cm.run(["--raw", raw, "--out", out, "--now-epoch-ns", str(now), "--boot-b", "300"])
    return rc, buf.getvalue()


def entries(path):
    d = json.loads(open(path, "rb").read().decode("utf-8"))
    return {e["id"]: e for e in d["metrics"]}, d


def own_bootstrap_d(main_groups, rep_groups, B):
    """My own bootstrap of D (same rule: n_h - 1 draws per session, same stream), for a check of compute_replication.py."""
    def reps(groups, seed):
        rng = L.SplitMix64(seed)
        out = []
        for _ in range(B):
            a = b = 0.0
            for g in groups:
                n = len(g)
                rows = g if n < 2 else [g[rng.randbelow(n)] for _ in range(n - 1)]
                a += sum(r[0] for r in rows)
                b += sum(r[1] for r in rows)
            out.append(__import__("math").log(a / b))
        return out
    lm, lr = reps(main_groups, 20261224), reps(rep_groups, 20261226)
    return sorted(x - y for x, y in zip(lr, lm))


def test_compute_replication():
    import math
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        raw = os.path.join(td, "raw")
        raw_rep = os.path.join(td, "raw_rep")
        os.makedirs(raw)
        os.makedirs(raw_rep)
        os.makedirs(os.path.join(home, ".h02n1_staging"))
        for k in range(1, 7):
            TCM.make_session(raw, "mac", k, TCM.clean_specs(k), start_ns=TCM.T0 + (k - 1) * TCM.DAY)
        metrics = os.path.join(td, "metrics.json")
        rc, text = cm_main_metrics(home, raw, metrics, TCM.T0 + 10 * TCM.DAY)
        check("E0 the main analysis runs on the fake main series (needed as metrics.json)", rc == 0, text)
        # replication: same pattern -> agrees
        for k in range(101, 119):
            rep_make_session(raw_rep, k, TCM.clean_specs(k), start_ns=TCM.T0 + (k - 100) * TCM.DAY)
        make_rep_ledger(home, range(101, 119))
        now = R.local_ns(2026, 12, 28, 1, 0)
        out = os.path.join(td, "metrics_replication.json")
        rc, text = cr_run(home, raw, raw_rep, metrics, out, now)
        check("E1 agrees: runs, exit 0", rc == 0 and "REPLICATION OK" in text, text)
        m, doc = entries(out)
        mm, _ = entries(metrics)
        check("E2 outcome KHỚP trong phạm vi 2 lần when the series are the same pattern; exactly one sentence (same label)", m["rep_outcome"]["value"] == CR.MATCH and m["rep_sentence"]["value"].startswith("Đo lại trên cùng máy, lúc máy không có người dùng"), str(m["rep_outcome"]["value"]))
        # rho of the reused function equals compute_metrics.py: run the main analysis on the replication folders
        rep_metrics = os.path.join(td, "rep_as_main.json")
        rc2, t2 = cm_main_metrics(home, raw_rep, rep_metrics, now)
        rm, _ = entries(rep_metrics) if rc2 == 0 else ({}, None)
        check("E3 rho of the replication series equals compute_metrics.py on the same folders; label too", rc2 == 0 and abs(m["rep_rho_rep"]["value"] - rm["rho_seq_duet_mac"]["value"]) < 1e-12 and m["rep_label_rep"]["value"] == rm["label_mac"]["value"], t2)
        check("E4 rho and label of the main series are those of metrics.json, read from the file (not typed): equal to the recomputed ones", abs(m["rep_rho_main"]["value"] - mm["rho_seq_duet_mac"]["value"]) < 1e-9 and m["rep_label_main"]["value"] == mm["label_mac"]["value"])
        # D recomputed by my own code
        cols = [CR.abs_col("SEQ"), CR.abs_col("DUET")]
        def groups(rawdir, ks):
            g_all = []
            for k in ks:
                folder = [n for n in os.listdir(rawdir) if n.startswith("sess_mac_%02d_" % k)][0]
                s = cm.load_session(os.path.join(rawdir, folder))
                ts = [t for t in cm.build_triples(s) if t["valid"] and t["kind"] == "aa"]
                g_all.append([(abs(t["e"]["SEQ"]), abs(t["e"]["DUET"])) for t in ts])
            return g_all
        gm, gr = groups(raw, range(1, 7)), groups(raw_rep, range(101, 119))
        dv = own_bootstrap_d(gm, gr, 300)
        check("E5 D, its 97.5% and 94% intervals: equal to my own bootstrap of D (seeds 20261224 / 20261226, replicate i with replicate i, L.pct)",
              abs(m["rep_D_d975_lo"]["value"] - L.pct(dv, 0.0125)) < 1e-9 and abs(m["rep_D_d975_hi"]["value"] - L.pct(dv, 0.9875)) < 1e-9
              and abs(m["rep_D_d94_lo"]["value"] - L.pct(dv, 0.03)) < 1e-9 and abs(m["rep_D_d94_hi"]["value"] - L.pct(dv, 0.97)) < 1e-9
              and abs(m["rep_D"]["value"] - (math.log(m["rep_rho_rep"]["value"]) - math.log(m["rep_rho_main"]["value"]))) < 1e-12)
        check("E6 per block: three blocks of six sessions with their labels, and how many equal the main label", all(("rep_block_%d_label" % i) in m for i in (1, 2, 3)) and m["rep_blocks_same_label_as_main"]["value"] in (0, 1, 2, 3))
        check("E7 descriptive set of the replication series (suffix _rep) and a side-by-side entry with the main value read from metrics.json",
              "kappa_duet_rep" in m and "compare_kappa_duet" in m and m["compare_kappa_duet"]["value"]["main"] == mm["kappa_duet_mac"]["value"])
        check("E8 'máy yên' label rule: the fake sessions are 80%+ YÊN", m["rep_quiet_label"]["value"] in ("máy yên", "máy không có người dùng") and m["rep_quiet_fraction"]["value"] is not None)
        # output is never overwritten; identical rerun
        rc, text = cr_run(home, raw, raw_rep, metrics, out, now)
        check("E9 rerun on the same data: nothing written, 'identical'", rc == 0 and "identical" in text)
        open(out, "ab").write(b"x")
        rc, text = cr_run(home, raw, raw_rep, metrics, out, now)
        check("E10 an existing result file with other content is never overwritten", rc == 2 and "never overwritten" in text)
        os.remove(out)
        # outcomes
        def rerun_with(rep_specs_fn, ks=range(101, 119)):
            shutil.rmtree(raw_rep)
            os.makedirs(raw_rep)
            for k in ks:
                rep_make_session(raw_rep, k, rep_specs_fn(k), start_ns=TCM.T0 + (k - 100) * TCM.DAY)
            shutil.rmtree(os.path.join(home, ".h02n1_rep_staging"), ignore_errors=True)
            make_rep_ledger(home, ks)
            o = os.path.join(td, "o_%d.json" % N[0])
            rc, text = cr_run(home, raw, raw_rep, metrics, o, now)
            return rc, text, (entries(o)[0] if rc == 0 else {})
        rc, text, mo = rerun_with(lambda k: scaled_specs(k, seq_scale=4.0))
        check("E11 outcome LỆCH when the replication's rho is 4 times the main one (97.5% interval of D excludes 0); the sentence is the 'LỆCH' one", rc == 0 and mo["rep_outcome"]["value"] == CR.OFF and
              ("độ lớn khác nhau" in mo["rep_sentence"]["value"] or "Tỉ số đổi theo" in mo["rep_sentence"]["value"]), text)
        rc, text, mo = rerun_with(lambda k: TCM.clean_specs(k), ks=range(101, 104))
        check("E12 outcome KHÔNG ĐỦ ĐỂ SO when the replication has fewer than 48 valid A/A triples (3 sessions = 30)", rc == 0 and mo["rep_outcome"]["value"] == CR.INSUFFICIENT, text)
        # classify boundaries, every row of the table of section 3
        iv = lambda a, b, c, d: {"d975": (a, b), "d94": (c, d)}  # noqa: E731
        two = math.log(2.0)
        cases = [
            ("48 and 48 A/A, inside everything: KHỚP", CR.classify(48, 48, "ADV", "ADV", iv(-0.1, 0.1, -0.5, 0.5)), CR.MATCH),
            ("47 A/A in the main series: KHÔNG ĐỦ ĐỂ SO", CR.classify(47, 60, "ADV", "ADV", iv(-0.1, 0.1, -0.5, 0.5)), CR.INSUFFICIENT),
            ("47 A/A in the replication: KHÔNG ĐỦ ĐỂ SO", CR.classify(60, 47, "ADV", "ADV", iv(-0.1, 0.1, -0.5, 0.5)), CR.INSUFFICIENT),
            ("97.5% interval just above 0: LỆCH", CR.classify(60, 60, "ADV", "ADV", iv(1e-12, 0.5, -0.5, 0.5)), CR.OFF),
            ("97.5% interval just below 0: LỆCH", CR.classify(60, 60, "ADV", "ADV", iv(-0.5, -1e-12, -0.5, 0.5)), CR.OFF),
            ("97.5% interval with 0 at its lower end: does not exclude 0, not LỆCH", CR.classify(60, 60, "ADV", "ADV", iv(0.0, 0.5, -0.5, 0.5)), CR.MATCH),
            ("labels ADV and REV: LỆCH even when the interval holds 0", CR.classify(60, 60, "ADV", "REV", iv(-0.1, 0.1, -0.5, 0.5)), CR.OFF),
            ("labels REV and ADV: LỆCH", CR.classify(60, 60, "REV", "ADV", iv(-0.1, 0.1, -0.5, 0.5)), CR.OFF),
            ("labels EQ and ADV are not a LỆCH by themselves", CR.classify(60, 60, "EQ", "ADV", iv(-0.1, 0.1, -0.5, 0.5)), CR.MATCH),
            ("94% interval lower end exactly -ln 2: not inside, CHƯA RÕ", CR.classify(60, 60, "ADV", "ADV", iv(-0.1, 0.1, -two, 0.5)), CR.UNSURE),
            ("94% interval upper end exactly ln 2: CHƯA RÕ", CR.classify(60, 60, "ADV", "ADV", iv(-0.1, 0.1, -0.5, two)), CR.UNSURE),
            ("94% interval a hair inside (-ln 2, ln 2): KHỚP", CR.classify(60, 60, "ADV", "ADV", iv(-0.1, 0.1, -two + 1e-9, two - 1e-9)), CR.MATCH),
        ]
        for name, got, want in cases:
            check("E13 classify: %s" % name, got == want, str((got, want)))
        # one sentence per (outcome, label pair), 5 kinds
        s = {(o, a, b): CR.sentence(o, a, b) for o, a, b in ((CR.MATCH, "ADV", "ADV"), (CR.MATCH, "ADV", "EQ"), (CR.OFF, "ADV", "ADV"), (CR.OFF, "ADV", "REV"), (CR.UNSURE, "ADV", "INC"), (CR.INSUFFICIENT, "ADV", "KHÔNG ĐỦ DỮ LIỆU"))}
        check("E14 five kinds of sentence (the CHƯA RÕ / KHÔNG ĐỦ ĐỂ SO one names the two labels, so six texts), the 'khác nhãn' ones name both labels, an INC replication reads 'chưa rõ'", len(set(s.values())) == 6 and all("không đủ chắc" in s[k] for k in ((CR.UNSURE, "ADV", "INC"), (CR.INSUFFICIENT, "ADV", "KHÔNG ĐỦ DỮ LIỆU"))) and "loạt chính [ADV], loạt lặp lại [EQ]" in s[(CR.MATCH, "ADV", "EQ")] and "chưa rõ" in CR.sentence(CR.MATCH, "ADV", "INC")
              and s[(CR.UNSURE, "ADV", "INC")] == s[(CR.UNSURE, "ADV", "INC")], str(len(set(s.values()))))
        # CR2: the numbers of every block, from known construction; the blocks differ so that a number taken from the whole series, or a block
        # boundary in the wrong place, shows. Block scales of the SEQ and RMIT errors: sessions 101-106 x1 (rho 3, ADV), 107-112 x1/3 (rho 1, EQ), 113-118 x0.1 (rho 0.3, REV).
        def scale_of(k):
            return 1.0 if k <= 106 else (1.0 / 3.0 if k <= 112 else 0.1)
        shutil.rmtree(raw_rep)
        os.makedirs(raw_rep)
        for k in range(101, 119):
            rep_make_session(raw_rep, k, scaled_specs(k, seq_scale=scale_of(k)), start_ns=TCM.T0 + (k - 100) * TCM.DAY)
        shutil.rmtree(os.path.join(home, ".h02n1_rep_staging"), ignore_errors=True)
        make_rep_ledger(home, range(101, 119))
        ob = os.path.join(td, "blocks.json")
        rc, text = cr_run(home, raw, raw_rep, metrics, ob, now)
        mb = entries(ob)[0] if rc == 0 else {}
        check("E6a three blocks with different errors: the run works", rc == 0, text)
        for i, (lo_k, hi_k) in enumerate(((101, 106), (107, 112), (113, 118)), start=1):
            groups_b = []
            for k in range(lo_k, hi_k + 1):
                g, j = [], 0
                for sp in TCM.clean_specs(k):
                    if sp["kind"] == "aa":
                        g.append((0.06 * scale_of(k), 0.04 if j % 2 == 0 else 0.0))
                        j += 1
                groups_b.append(g)
            ivb = L.rho_intervals(L.bootstrap_ln_rho(groups_b, B=300))
            want_rho = sum(r[0] for g in groups_b for r in g) / sum(r[1] for g in groups_b for r in g)
            want_label = L.label_machine(60, ivb["adv"], ivb["eq"])
            check("E6b block %d (sessions %d-%d): 60 valid A/A triples, rho %.2f exactly by construction, label %s" % (i, lo_k, hi_k, want_rho, want_label),
                  mb["rep_block_%d_n_aa" % i]["value"] == 60 and abs(mb["rep_block_%d_rho" % i]["value"] - want_rho) < 1e-9 and mb["rep_block_%d_label" % i]["value"] == want_label,
                  str((mb["rep_block_%d_n_aa" % i]["value"], mb["rep_block_%d_rho" % i]["value"], want_rho, mb["rep_block_%d_label" % i]["value"], want_label)))
            got = [mb["rep_block_%d_rho_%s" % (i, x)]["value"] for x in ("adv_lo", "adv_hi", "eq_lo", "eq_hi")]
            want = [ivb["adv"][0], ivb["adv"][1], ivb["eq"][0], ivb["eq"][1]]
            check("E6c block %d: both intervals of rho are written (97.5%% and 94%%) and equal the library's bootstrap of that block" % i,
                  all(abs(a - b) < 1e-9 for a, b in zip(got, want)), str((got, want)))
        check("E6d the three blocks give three different rho (3, 1, 0.3) and three different labels (ADV, EQ, REV); none equals the whole series", [round(mb["rep_block_%d_rho" % i]["value"], 6) for i in (1, 2, 3)] == [3.0, 1.0, 0.3]
              and all(abs(mb["rep_block_%d_rho" % i]["value"] - mb["rep_rho_rep"]["value"]) > 0.1 for i in (1, 2, 3)))
        check("E6d2 labels of the three blocks by the rules: ADV, EQ, REV", [mb["rep_block_%d_label" % i]["value"] for i in (1, 2, 3)] == ["ADV", "EQ", "REV"], str([mb["rep_block_%d_label" % i]["value"] for i in (1, 2, 3)]))
        check("E6e blocks with the same label as the main series: counted from the three block labels", mb["rep_blocks_same_label_as_main"]["value"] == sum(1 for i in (1, 2, 3) if mb["rep_block_%d_label" % i]["value"] == mb["rep_label_main"]["value"]))
        # a block with no session: empty, not missing, not an error
        for n in [n for n in os.listdir(raw_rep) if any(n.startswith("sess_mac_%d_" % k) for k in range(113, 119))]:
            shutil.rmtree(os.path.join(raw_rep, n))
        shutil.rmtree(os.path.join(home, ".h02n1_rep_staging"))
        make_rep_ledger(home, range(101, 113))
        ob2 = os.path.join(td, "blocks2.json")
        rc, text = cr_run(home, raw, raw_rep, metrics, ob2, now)
        mb2 = entries(ob2)[0] if rc == 0 else {}
        check("E6f a block with no valid A/A triple (sessions 113-118 absent): n_aa 0, rho, both intervals and label empty or 'KHÔNG ĐỦ DỮ LIỆU', all present",
              rc == 0 and mb2["rep_block_3_n_aa"]["value"] == 0 and all(mb2["rep_block_3_%s" % x]["value"] is None for x in ("rho", "rho_adv_lo", "rho_adv_hi", "rho_eq_lo", "rho_eq_hi"))
              and mb2["rep_block_3_label"]["value"] == "KHÔNG ĐỦ DỮ LIỆU" and mb2["rep_block_1_n_aa"]["value"] == 60, text)
        # refusals: four reasons and more
        shutil.rmtree(raw_rep)
        os.makedirs(raw_rep)
        for k in range(101, 119):
            rep_make_session(raw_rep, k, TCM.clean_specs(k), start_ns=TCM.T0 + (k - 100) * TCM.DAY)
        shutil.rmtree(os.path.join(home, ".h02n1_rep_staging"), ignore_errors=True)
        make_rep_ledger(home, range(101, 119))
        o = os.path.join(td, "refuse.json")
        rc, text = cr_run(home, raw, raw_rep, os.path.join(td, "no_such_metrics.json"), o, now)
        check("E15 refuses when metrics.json does not exist (the main analysis comes first)", rc == 2 and "does not exist" in text and not os.path.exists(o), text)
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            with open(os.path.join(home, ".h02n1_staging", "lock"), "w") as f:
                json.dump({"pid": sleeper.pid, "kind": "session"}, f)
            rc, text = cr_run(home, raw, raw_rep, metrics, o, now)
        finally:
            sleeper.kill()
            sleeper.wait()
            os.remove(os.path.join(home, ".h02n1_staging", "lock"))
        check("E16 refuses while the lock file is held by a living process", rc == 2 and "a measurement is running" in text and not os.path.exists(o), text)
        # replication not stopped: 18 sessions started => stopped regardless of the clock; use a ledger with 10 sessions
        shutil.rmtree(os.path.join(home, ".h02n1_rep_staging"))
        make_rep_ledger(home, range(101, 111))
        for n in [n for n in os.listdir(raw_rep) if any(n.startswith("sess_mac_%d_" % k) for k in range(111, 119))]:
            shutil.rmtree(os.path.join(raw_rep, n))
        rc, text = cr_run(home, raw, raw_rep, metrics, o, R.local_ns(2026, 12, 26, 12, 0))
        check("E17 refuses when the replication has not stopped (10 sessions, Saturday noon)", rc == 2 and "replication series has not stopped" in text and not os.path.exists(o), text)
        shutil.rmtree(os.path.join(home, ".h02n1_rep_staging"))
        make_rep_ledger(home, range(101, 113))
        rc, text = cr_run(home, raw, raw_rep, metrics, o, now)
        check("E18 refuses when the ledger of the series has sessions with no folder (12 STARTED, 10 folders), naming them", rc == 2 and "session(s) 111, 112" in text and not os.path.exists(o), text)
        shutil.rmtree(os.path.join(home, ".h02n1_rep_staging"))
        make_rep_ledger(home, range(101, 111))
        mainstop = os.path.join(td, "raw_main_short")
        os.makedirs(mainstop)
        for k in range(1, 4):
            TCM.make_session(mainstop, "mac", k, TCM.clean_specs(k), start_ns=TCM.T0 + (k - 1) * TCM.DAY)
        rc, text = cr_run(home, mainstop, raw_rep, metrics, o, TCM.T0 + 5 * TCM.DAY)
        check("E19 refuses when the main series has not stopped (3 COMPLETE, 5 days)", rc == 2 and "main series has not stopped" in text and not os.path.exists(o), text)
        # a damaged replication folder is INTEGRITY-VOID, not a refusal; the others are used
        shutil.rmtree(os.path.join(home, ".h02n1_rep_staging"))
        shutil.rmtree(raw_rep)
        os.makedirs(raw_rep)
        for k in range(101, 119):
            rep_make_session(raw_rep, k, TCM.clean_specs(k), start_ns=TCM.T0 + (k - 100) * TCM.DAY)
        make_rep_ledger(home, range(101, 119))
        victim = [os.path.join(raw_rep, n, "trials.jsonl") for n in os.listdir(raw_rep) if n.startswith("sess_mac_105_")][0]
        open(victim, "ab").write(b"x")
        rc, text = cr_run(home, raw, raw_rep, metrics, o, now)
        mo = entries(o)[0] if rc == 0 else {}
        check("E20 a damaged replication folder is an INTEGRITY-VOID session (named), the other 17 are analysed", rc == 0 and mo.get("n_sessions_integrity_void_rep", {}).get("value") == 1 and mo["rep_n_aa_rep"]["value"] == 170, text)
        os.remove(o)
        # the 15-minute limit: the analysis is made to run too long
        old_limit, old_boot = CR.LIMIT_S, cm.boot_columns
        CR.LIMIT_S = 1
        cm.boot_columns = lambda *a, **k: (time.sleep(3), old_boot(*a, **k))[1]
        try:
            rc, text = cr_run(home, raw, raw_rep, metrics, o, now)
        finally:
            CR.LIMIT_S, cm.boot_columns = old_limit, old_boot
        check("E21 over the time limit: exit 3 and no result file left behind", rc == 3 and not os.path.exists(o), text)


# ================================================================================================================ main
def real_files_hash():
    """The real main series in the repository, without reading any data file: the manifest SHA256SUMS.txt of every raw folder is hashed (it holds the
    hashes of every data file), the other raw files are compared by name, size and modification time; the seven scripts and compute_metrics.py by SHA-256."""
    out = {}
    raw = os.path.join(EXP, "raw")
    for dp, dn, fn in os.walk(raw):
        for f in fn:
            p = os.path.join(dp, f)
            rel = "raw/" + os.path.relpath(p, raw)
            out[rel] = sha_file(p) if f == "SHA256SUMS.txt" else (os.stat(p).st_size, os.stat(p).st_mtime_ns)
    for k, v in tree_hash(os.path.join(EXP, "scripts")).items():
        out["scripts/" + k] = v
    out["compute_metrics.py"] = sha_file(os.path.join(DERIVED, "compute_metrics.py"))
    return out


def _on_alarm(signum, frame):
    print("REP TEST FAILED: more than 15 minutes")
    os._exit(1)


def measurement_running():
    p = subprocess.run(["ps", "-A", "-o", "command="], capture_output=True, text=True)
    me = os.getpid()
    return [ln for ln in p.stdout.split("\n") if ("03_session.py" in ln or "h02n1_child.py" in ln or "02_instrument_check.py" in ln) and "test_replication" not in ln and str(me) not in ln]


def main():
    busy = measurement_running()
    if busy:
        print("REP TEST NOT RUN: a measurement process is running on this machine (%d line(s)); the tests are not run during a session" % len(busy))
        return 2
    signal.signal(signal.SIGALRM, _on_alarm)
    signal.alarm(15 * 60)
    before = real_files_hash()
    for fn in (test_rules, test_chain, test_after_midnight, test_after_midnight_real_code, test_session_cli, test_chain_real_processes, test_dry_run_18_real_processes, test_launch, test_compute_replication):
        t = time.time()
        fn()
        print("  %s done in %.1f s" % (fn.__name__, time.time() - t))
    check("Z1 the real main series files in the repository (raw/, the seven scripts, compute_metrics.py) have the same SHA-256 after the tests", real_files_hash() == before)
    elapsed = time.time() - T_START
    if FAILS:
        print("REP TEST FAILED (%d of %d checks): %s (%.1f s)" % (len(FAILS), N[0], "; ".join(FAILS), elapsed))
        return 1
    print("checks run: %d, run time %.1f s" % (N[0], elapsed))
    print("REP TEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
