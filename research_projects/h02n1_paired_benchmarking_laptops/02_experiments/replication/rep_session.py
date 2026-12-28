"""rep_session.py - one session of the replication series (protocol_addendum_replication.md, section 5, item 1).

It loads h02n1_lib.py and 03_session.py unchanged, replaces in memory exactly the names of the table in section 5, and calls the original
main of 03_session.py (which calls session()). Nothing in the seven measurement scripts is copied or edited. Order, as the addendum
requires (section 5, line 117): replace the names; L.recover("mac") (packs an interrupted session, before any R line and any stop rule);
the stop rule of the series; the R lines R1, R4-R10 and R12 of section 6 (R2 and R3 are in the old pre-flight); then session().
A failed R line writes REFUSED into the ledger of this series and measures nothing: R1 and R12 are of type "precondition", the others of type
"method". Exit codes: 0 session done or series over, 3 REFUSED (as 03_session.py), 1 and 130 as 03_session.py.

Nothing here touches the main series: its ledger (~/.h02n1_staging/ledger.jsonl), its raw/ and its staging folder are never written. The
only shared thing is the lock file ~/.h02n1_staging/lock (one measurement at a time on this machine).
"""
import sys

sys.dont_write_bytecode = True

import contextlib
import importlib.util
import os
import shlex
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, SCRIPTS)
import h02n1_lib as L  # noqa: E402

TOPIC = "research_projects/h02n1_paired_benchmarking_laptops"
FIRST_K = 101
SERIES_SESSIONS = 18
MAX_SESSIONS_PRINTED = 118
TARGET_PRINTED = 18
GAP_NS = 10 * 60 * L.SEC                    # a session starts at least 10 minutes after the previous one ended
MAIN_GAP_MIN = 60                           # and at least 60 minutes after the last main session ended (R12)
EXPECTED_BUILD = "24G720"
EXPECTED_PYTHON = "Python 3.15.3"


def local_ns(y, mo, d, h, mi):
    return int(time.mktime((y, mo, d, h, mi, 0, 0, 0, -1))) * L.SEC


FIRST_LATEST_NS = local_ns(2026, 12, 27, 18, 0)      # the first session starts no later than Sunday 27/12 18:00
WINDOW_END_NS = local_ns(2026, 12, 27, 22, 30)       # no session starts after Sunday 27/12 22:30
HARD_END_NS = local_ns(2026, 12, 28, 0, 0)           # 24:00 Sunday 27/12: the chain kills its child and exits


def rep_staging():
    return os.path.join(os.path.expanduser("~"), ".h02n1_rep_staging")


def main_lock():
    return os.path.join(os.path.expanduser("~"), ".h02n1_staging", "lock")


def raw_rep():
    return os.path.join(L.exp_dir(), "raw_rep")


# ---------------------------------------------------------------------------------------------------------- the replaced names
def make_replacements(orig):
    """The replacement functions, built over the original ones (orig: dict of the original attributes)."""

    def ic_gate(machine):
        # the original function, run with the original raw_dir (the instrument check lives in raw/, not in raw_rep/)
        keep = L.raw_dir
        L.raw_dir = orig["raw_dir"]
        try:
            return orig["ic_gate"](machine)
        finally:
            L.raw_dir = keep

    def ledger_summary(machine):
        s = orig["ledger_summary"](machine)
        if s["n_started"] == 0:                       # no STARTED line yet (REFUSED lines do not count): the first session is 101
            s["next_k"] = FIRST_K
        return s

    def stop_reason(machine, now_ns):
        return rep_stop_reason(machine, now_ns)

    def cadence_problem(machine, now_ns):
        return rep_cadence_problem(machine, now_ns)

    def printed_commit_lines(name):
        rel = "%s/02_experiments/raw_rep/%s" % (TOPIC, name)
        py = "python" if sys.platform == "win32" else "python3"
        return ["git add -f -- %s" % rel,
                'git commit -m "H02N1 raw_rep: %s" -- %s' % (name, rel),
                "%s %s/02_experiments/scripts/04_verify_raw.py --committed %s" % (py, TOPIC, rel),
                "git push origin main"]

    return {"staging_root": rep_staging, "lock_path": main_lock, "raw_dir": raw_rep, "ic_gate": ic_gate,
            "ledger_summary": ledger_summary, "stop_reason": stop_reason, "cadence_problem": cadence_problem,
            "MAX_SESSIONS": MAX_SESSIONS_PRINTED, "TARGET_COMPLETE": TARGET_PRINTED, "printed_commit_lines": printed_commit_lines}


_ORIG = {}


def install():
    """Replace the names in h02n1_lib, in memory only. Returns a function that puts the originals back."""
    if _ORIG:
        return restore
    for name in ("staging_root", "lock_path", "raw_dir", "ic_gate", "ledger_summary", "stop_reason", "cadence_problem",
                 "MAX_SESSIONS", "TARGET_COMPLETE", "printed_commit_lines"):
        _ORIG[name] = getattr(L, name)
    for name, value in make_replacements(dict(_ORIG)).items():
        setattr(L, name, value)
    return restore


def restore():
    for name, value in _ORIG.items():
        setattr(L, name, value)
    _ORIG.clear()


@contextlib.contextmanager
def rep_context():
    """The names replaced for the length of a block (the chain and the tests read the ledger of this series through it)."""
    already = bool(_ORIG)
    install()
    try:
        yield
    finally:
        if not already:
            restore()


# ---------------------------------------------------------------------------------------------------------- the rules of section 1
def rep_stop_reason(machine, now_ns):
    """Why the series is over, or None (section 1): 18 sessions started, the time window, two sessions in a row under 8 valid triples, an
    INTEGRITY-VOID session. Reads the ledger of this series through the replaced staging_root."""
    s = L.ledger_summary(machine)
    if s["n_started"] >= SERIES_SESSIONS:
        return "stop rule: %d sessions of the series started" % s["n_started"]
    if now_ns > WINDOW_END_NS:
        return "stop rule: no session starts after Sunday 27/12 22:30"
    if s["n_started"] == 0 and now_ns > FIRST_LATEST_NS:
        return "stop rule: the first session must start by Sunday 27/12 18:00"
    for r in s["status"].values():
        if r.get("status") == "INTEGRITY-VOID":
            return "stop rule: session %s is INTEGRITY-VOID, the series ends" % r.get("k")
    if s["tech_stop_valid"]:
        return "stop rule: two consecutive sessions with fewer than %d valid triples" % L.TECH_STOP_VALID
    return None


def rep_cadence_problem(machine, now_ns):
    s = L.ledger_summary(machine)
    if s["last_end_epoch_ns"] is not None and now_ns - s["last_end_epoch_ns"] < GAP_NS:
        wait = (GAP_NS - (now_ns - s["last_end_epoch_ns"])) // L.SEC + 1
        return "less than 10 minutes since the previous session ended (about %d more seconds)" % wait
    return None


def has_unpackaged(machine="mac"):
    """True if the ledger of this series has a STARTED line without STATUS line, or the staging folder holds a session folder that was not
    finalized (a session that was interrupted and must be packed by the next call)."""
    rows = L.ledger_read(machine)
    started = {r["k"] for r in rows if r["event"] == "STARTED"}
    done = {r["k"] for r in rows if r["event"] == "STATUS"}
    if started - done:
        return True
    root = L.staging_root()
    if os.path.isdir(root):
        for n in L.stage_dir_names():
            if n.startswith("sess_") and not os.path.exists(os.path.join(root, n + ".FINALIZED")):
                return True
    return False


# ---------------------------------------------------------------------------------------------------------- the R lines (section 6)
def py_c(code):
    return "python3 -B -c \"%s\"" % code


def r_commands():
    t = TOPIC + "/02_experiments"
    scripts = "import sys,time;sys.path.insert(0,'%s/scripts');import h02n1_lib as L;" % t
    return [
        ("R1", "precondition", py_c(scripts + "print(L.ledger_summary('mac')['n_complete'],L.stop_reason('mac',time.time_ns()))")),
        ("R4", "method", "git status --short -- %s/replication/rep_session.py %s/replication/rep_chain.py %s/replication/compute_replication.py" % (t, t, t)),
        ("R5", "method", "git check-ignore %s/raw_rep/x/trials.jsonl" % t),
        ("R6", "method", "git check-attr text -- %s/raw_rep/x" % t),
        ("R7", "method", 'grep -rn "%s" %s/replication' % (L.old_method_dirname(), t)),
        ("R8", "method", "sw_vers -buildVersion"),
        ("R9", "method", "python3 --version"),
        ("R10", "method", "shasum -a 256 -c %s/replication/REP_SHA256.txt" % t),
        ("R12", "precondition", py_c(scripts + "print((time.time_ns()-L.ledger_summary('mac')['last_end_epoch_ns'])//(60*L.SEC))")),
    ]


def run_command(cmd):
    p = subprocess.run(shlex.split(cmd), cwd=L.repo_root(), capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def check_r(label, cmd):
    """Run one R line verbatim. Returns None if it holds, else the reason text."""
    rc, out, err = run_command(cmd)
    o = out.strip()
    if label == "R1":
        return None if (rc == 0 and "stop rule:" in out) else "R1: the main series has not met its stop rule (%s)" % o
    if label == "R4":
        return None if (rc == 0 and not o) else "R4: uncommitted change in a replication script (%s)" % o[:120]
    if label == "R5":
        return None if (rc == 1 and not o) else "R5: raw_rep data files are ignored by git (exit %d)" % rc
    if label == "R6":
        return None if (rc == 0 and o.endswith("text: unset")) else "R6: line-ending attribute of raw_rep is not 'text: unset' (%s)" % o[:120]
    if label == "R7":
        return None if (rc == 1 and not o) else "R7: the retired method's folder name was found under replication/ (exit %d)" % rc
    if label == "R8":
        return None if (rc == 0 and o == EXPECTED_BUILD) else "R8: macOS build is %s, not %s" % (o, EXPECTED_BUILD)
    if label == "R9":
        return None if (rc == 0 and o == EXPECTED_PYTHON) else "R9: %s, not %s" % (o, EXPECTED_PYTHON)
    if label == "R10":
        lines = [x for x in out.split("\n") if x.strip()]
        return None if (rc == 0 and lines and all(x.endswith(": OK") for x in lines)) else "R10: REP_SHA256.txt does not match (exit %d)" % rc
    if label == "R12":
        try:
            minutes = int(o)
        except ValueError:
            return "R12: unreadable (%r)" % o[:60]
        return None if minutes >= MAIN_GAP_MIN else "R12: only %d minutes since the last main session ended (need %d)" % (minutes, MAIN_GAP_MIN)
    return "unknown R line"


def load_03():
    spec = importlib.util.spec_from_file_location("sess03", os.path.join(SCRIPTS, "03_session.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_once(session_main=None, now_ns=None):
    """One call of this script. session_main: the function that measures (03_session.main by default); now_ns: clock for the stop rule."""
    now_ns = now_ns or time.time_ns
    install()
    os.environ["H02N1_STARTED_BY"] = "replication series, unattended"
    machine = "mac"
    L.ensure_staging()
    # 1. pack an interrupted session before every R line and every stop rule
    L.recover(machine)
    # 2. the stop rule of the series (an interrupted session is already packed): nothing more is started
    why = L.stop_reason(machine, now_ns())
    if why:
        print("SERIES OVER: %s" % why)
        return 0
    # 3. the R lines; one that fails is a REFUSED line in the ledger of this series and nothing is measured
    for label, kind, cmd in r_commands():
        bad = check_r(label, cmd)
        if bad:
            L.ledger_append(machine, "REFUSED", type=kind, counted=(kind == "method"), reason=bad)
            print("REFUSED (%s): %s" % (kind, bad))
            return 3
        print("%s: ok" % label)
    # 4. the session, by the original main of 03_session.py
    if session_main is None:
        session_main = load_03().main
    return session_main([])


def main():
    return run_once()


if __name__ == "__main__":
    sys.exit(main())
