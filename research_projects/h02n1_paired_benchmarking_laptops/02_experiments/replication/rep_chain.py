"""rep_chain.py - runs the replication series: up to 18 sessions one after another (protocol_addendum_replication.md, sections 1 and 5).

Each session is a fresh process of rep_session.py in its own process group. The chain holds the machine awake for its whole life, waits for a
child with a blocking wait that has a deadline (no polling, no writing into the repository), and decides by the exit code AND by the new
lines of the ledger of this series, following the incident table of section 1. A child that is still alive 70 minutes after its launch is
killed as a group (SIGKILL; nothing else is ever killed, and never by name). Logs go outside the repository, to ~/.h02n1_rep_staging/run_logs/;
they are copied once into replication/run_logs/ when the series is over. The chain never calls git.

Launch (only after the last main session has ended and R1 holds):
  mkdir -p ~/.h02n1_rep_staging/run_logs && python3 research_projects/h02n1_paired_benchmarking_laptops/02_experiments/replication/rep_chain.py \\
      > ~/.h02n1_rep_staging/run_logs/chain_console.txt 2>&1
with the tool's background mode and no trailing &. The chain makes itself a session leader (os.setsid) and has no pipe to its launcher.
Exit codes: 0 series over; 2 not launched (a measurement holds the lock, or R1 fails); 4 the series ends (a second method refusal, or macOS or Python changed: R8, R9);
5 stopped on a method refusal (it may be launched once more); 6 the hard end 24:00 Sunday 27/12 was reached.
"""
import sys

sys.dont_write_bytecode = True

import json
import os
import shutil
import signal
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rep_session as R  # noqa: E402

L = R.L
CHILD_LIMIT_S = 70 * 60
REST_S = 10 * 60


def log_dir():
    return os.path.join(R.rep_staging(), "run_logs")


class RealChild:
    def __init__(self, argv, out_path):
        self.out = open(out_path, "ab")
        self.p = subprocess.Popen(argv, stdout=self.out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)

    def wait(self, timeout):
        return self.p.wait(timeout=timeout)

    def kill_group(self):
        try:
            os.killpg(self.p.pid, signal.SIGKILL)       # the group that this chain created for this child, and no other process
        except (ProcessLookupError, PermissionError):
            pass
        try:
            self.p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            pass
        self.out.close()


def spawn_real(argv, out_path):
    return RealChild(argv, out_path)


def stamp(ns):
    return time.strftime("%Y%m%dT%H%M%S", time.localtime(ns // L.SEC))


class Env:
    """Everything the chain needs from the outside, so that the tests can give it a fake clock, fake children and a fake ledger."""

    def __init__(self, now_ns=None, sleep=None, spawn=None, log=None, copy_logs=None):
        self.now_ns = now_ns or time.time_ns
        self.sleep = sleep or time.sleep
        self.spawn = spawn or spawn_real
        self.log = log or self._file_log
        self.copy_logs = copy_logs or copy_logs_once

    def _file_log(self, msg):
        os.makedirs(log_dir(), exist_ok=True)
        line = "%s %s" % (time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime()), msg)
        with open(os.path.join(log_dir(), "chain_events.txt"), "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
        print(line, flush=True)


def copy_logs_once():
    """Copy the log folder into replication/run_logs/ once, when the series is over."""
    dest = os.path.join(R.HERE, "run_logs")
    if os.path.exists(dest) or not os.path.isdir(log_dir()):
        return False
    shutil.copytree(log_dir(), dest)
    return True


def ledger_rows():
    with R.rep_context():
        return L.ledger_read("mac")


def main_lock_alive():
    try:
        with open(R.main_lock(), "rb") as f:
            cur = json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError):
        return False
    return bool(cur) and L.pid_alive(cur.get("pid")) and cur.get("pid") != os.getpid()


def method_refusals(rows):
    return sum(1 for r in rows if r["event"] == "REFUSED" and r.get("type") == "method")


def chain(env, r1_check=None):
    """The whole series. Returns the exit code."""
    log = env.log
    if main_lock_alive():
        log("NOT LAUNCHED: a measurement of the main series holds the lock")
        return 2
    bad = (r1_check or (lambda: R.check_r("R1", R.r_commands()[0][2])))()
    if bad:
        log("NOT LAUNCHED: %s" % bad)
        return 2
    rows = ledger_rows()
    if method_refusals(rows) >= 2:
        log("SERIES ENDED: the ledger already holds %d method refusals (the second one ends the series)" % method_refusals(rows))
        env.copy_logs()
        return 4
    n_calls = 0
    post_end_calls = 0
    while True:
        now = env.now_ns()
        rows = ledger_rows()
        with R.rep_context():
            why = L.stop_reason("mac", now)
            unpacked = R.has_unpackaged("mac")
        post_end = now >= R.HARD_END_NS
        if post_end and (not unpacked or post_end_calls >= 1):
            # 24:00 Sunday 27/12 or later. A session that was interrupted and is still unpacked gets exactly ONE call that packs it (the call
            # measures nothing: rep_session.py ends with SERIES OVER after packing, the window being over); then the chain exits.
            log("HARD END: 24:00 Sunday 27/12 reached%s" % (" (a session is still unpacked after the one packing call)" if unpacked else ""))
            env.copy_logs()
            return 6
        if why and not unpacked:
            log("SERIES OVER: %s" % why)
            env.copy_logs()
            return 0
        n_calls += 1
        seq_before = max([r["seq"] for r in rows], default=0)
        out_path = os.path.join(log_dir(), "call_%03d_%s.txt" % (n_calls, stamp(now)))
        os.makedirs(log_dir(), exist_ok=True)
        if post_end:
            post_end_calls += 1
            limit = CHILD_LIMIT_S                       # the packing call after 24:00 is not cut at 24:00 (that would kill it at once)
        else:
            limit = max(1, min(CHILD_LIMIT_S, (R.HARD_END_NS - now) // L.SEC))
        log("CALL %d: rep_session.py (limit %d s)" % (n_calls, limit))
        child = env.spawn([sys.executable, os.path.join(HERE, "rep_session.py")], out_path)
        killed = False
        try:
            code = child.wait(limit)
        except subprocess.TimeoutExpired:
            child.kill_group()
            killed, code = True, -9
            log("CALL %d: still alive after %d s, its process group was killed" % (n_calls, limit))
        new = [r for r in ledger_rows() if r["seq"] > seq_before]
        started = [r for r in new if r["event"] == "STARTED"]
        refused = [r for r in new if r["event"] == "REFUSED"]
        log("CALL %d: exit %s; new ledger lines: %s" % (n_calls, code, "; ".join(
            "%s%s" % (r["event"], (" k=%s %s" % (r.get("k"), r.get("status", ""))) if "k" in r else (" %s" % r.get("type", ""))) for r in new) or "none"))
        if any(r.get("type") == "method" and str(r.get("reason", "")).startswith(("R8", "R9")) for r in refused):
            log("SERIES ENDED: macOS or Python changed (R8 or R9); the data already taken stay")      # section 1: "macOS hoặc Python đổi: loạt kết thúc"
            env.copy_logs()
            return 4
        if any(r.get("type") == "method" for r in refused):
            log("STOPPED: REFUSED (method). The chain may be launched once more if the reason can be removed without editing a script")
            if method_refusals(ledger_rows()) >= 2:
                log("SERIES ENDED: second method refusal")
                env.copy_logs()
                return 4
            return 5
        if refused and not started:
            log("REFUSED (precondition): try again in 10 minutes")
            env.sleep(REST_S)
            continue
        if started or (code == 0 and new):
            with R.rep_context():
                over, unpacked = L.stop_reason("mac", env.now_ns()), R.has_unpackaged("mac")
            if not (over and not unpacked):
                env.sleep(REST_S)                       # rest 10 minutes after a session, finished or interrupted
            continue
        if code == 0:
            with R.rep_context():
                again = L.stop_reason("mac", env.now_ns())
            if again:
                continue                                # nothing was left to pack and the series is over: the top of the loop ends it
        # a non-zero exit (or a quiet exit) that added no STARTED and no REFUSED line: a method refusal, written by the chain itself
        with R.rep_context():
            L.ledger_append("mac", "REFUSED", type="method", counted=True,
                            reason="rep_session.py exited %s%s and added no STARTED or REFUSED line" % (code, " (killed at the limit)" if killed else ""))
        log("STOPPED: exit %s with no ledger line, counted as REFUSED (method)" % code)
        if method_refusals(ledger_rows()) >= 2:
            log("SERIES ENDED: second method refusal")
            env.copy_logs()
            return 4
        return 5


def main():
    try:
        os.setsid()                                     # survive the end of the launching session; no controlling terminal
    except (OSError, PermissionError):
        pass
    awake = L.keep_awake_start()
    env = Env()
    try:
        if awake is None:
            env.log("NOT LAUNCHED: could not hold the machine awake")
            return 2
        return chain(env)
    finally:
        L.keep_awake_stop(awake)


if __name__ == "__main__":
    sys.exit(main())
