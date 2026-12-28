"""04_verify_raw.py - checks of the raw data folders and of the set-up (protocol_lock.md P2, P5, Appendix A).

  04_verify_raw.py                        verify every folder under raw/ (hashes, LF, schema, valid-triple count)
  04_verify_raw.py <folder> [<folder>]    verify the given folders
  04_verify_raw.py --scripts              the seven measurement files against SCRIPTS_SHA256.txt  -> SCRIPTS OK 7/7
  04_verify_raw.py --go                   permission to run on this machine                        -> GO OK ...
  04_verify_raw.py --ic                   an instrument check with PASS 14/14 exists               -> IC PASS 14/14 <folder>
  04_verify_raw.py --recover              package an interrupted session or instrument check
  04_verify_raw.py --committed <folder>   count the files of a raw folder in HEAD                  -> COMMITTED ...

This file never computes an error, a ratio, a MAE, a rho or a kappa. It counts files and valid triples only.
Exit code 0 means what the printed line says; anything else is a failure.
"""
import sys

sys.dont_write_bytecode = True

import json
import os
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h02n1_lib as L  # noqa: E402


def git_out(args, input_bytes=None):
    p = subprocess.run(["git", "-c", "core.autocrlf=false"] + args, cwd=L.repo_root(), capture_output=True, input=input_bytes)
    return p.returncode, p.stdout


def cmd_scripts():
    ok, total, problems = L.scripts_lock_report()
    if ok == total and not problems:
        print("SCRIPTS OK %d/%d" % (ok, total))
        return 0
    print("SCRIPTS FAIL %d/%d" % (ok, total))
    for p in problems:
        print("  " + p)
    return 1


def cmd_ic():
    machine = L.machine_id()
    name, _path, _ir, problems = L.ic_gate(machine)
    if name is None:
        print("IC NOT PASSED: " + "; ".join(problems))
        return 1
    print("IC PASS 14/14 %s" % name)
    return 0


def resolve_review(path_text):
    topic = L.topic_dir()
    for base in (L.repo_root(), topic):
        cand = os.path.normpath(os.path.join(base, path_text))
        if os.path.isfile(cand):
            return cand
    return None


def cmd_go():
    machine = L.machine_id()
    if machine == "y545":
        print("GO OK y545 started-by-a-person")
        return 0
    go = L.go_json_read()
    problems = []
    if go is None:
        print("GO REFUSED: GO.json missing or unreadable")
        return 1
    for key in ("ic", "sessions"):
        if go.get(key) != L.CODE_NAME:
            problems.append("GO.json entry %r is not %s" % (key, L.CODE_NAME))
    for key in ("ic_folder", "ic_review", "ic_review_sha256"):
        if not isinstance(go.get(key), str) or not go.get(key):
            problems.append("GO.json entry %r missing" % key)
    if problems:
        print("GO REFUSED: " + "; ".join(problems))
        return 1
    review = resolve_review(go["ic_review"])
    reviews_root = os.path.normpath(os.path.join(L.topic_dir(), "06_reviews"))
    if review is None:
        print("GO REFUSED: ic_review file not found: %s" % go["ic_review"])
        return 1
    if not os.path.normpath(review).startswith(reviews_root + os.sep):
        print("GO REFUSED: ic_review is not under 06_reviews/ of this topic")
        return 1
    rc, _out = git_out(["ls-files", "--error-unmatch", "--", L.rel_repo(review)])
    if rc != 0:
        print("GO REFUSED: ic_review is not tracked by git")
        return 1
    if L.sha256_file(review) != go["ic_review_sha256"]:
        print("GO REFUSED: SHA-256 of ic_review differs from ic_review_sha256")
        return 1
    with open(review, "rb") as f:
        text = f.read().decode("utf-8", "replace")
    if not any(ln.startswith("Kết quả: CHẤP THUẬN") for ln in text.split("\n")):
        print("GO REFUSED: no line starting with 'Kết quả: CHẤP THUẬN' in ic_review")
        return 1
    if go["ic_folder"] not in text:
        print("GO REFUSED: ic_review does not name the folder %s" % go["ic_folder"])
        return 1
    gate_name, _p, _i, gate_problems = L.ic_gate(machine)
    if gate_name is None or gate_name != go["ic_folder"]:
        print("GO REFUSED: ic_folder %s is not the folder that --ic reports as PASS 14/14 (%s)" % (
            go["ic_folder"], gate_name or "; ".join(gate_problems)))
        return 1
    print("GO OK mac %s review=%s result=CHẤP THUẬN ic=%s" % (L.CODE_NAME, go["ic_review"], go["ic_folder"]))
    return 0


def cmd_recover():
    L.recover(L.machine_id())
    return 0


def cmd_committed(folder):
    root = L.repo_root()
    absf = os.path.abspath(folder if os.path.isabs(folder) else os.path.join(root, folder))
    rel = L.rel_repo(absf)
    name = os.path.basename(absf.rstrip("/\\"))
    rc, sums_blob = git_out(["cat-file", "blob", "HEAD:%s/SHA256SUMS.txt" % rel])
    if rc != 0:
        print("COMMIT INCOMPLETE %s: 0/0 manifest files in HEAD, 0/0 blob hashes match, SHA256SUMS.txt in HEAD: no; missing: SHA256SUMS.txt" % name)
        return 1
    try:
        manifest = L.parse_sums(sums_blob.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        print("COMMIT INCOMPLETE %s: SHA256SUMS.txt in HEAD is unreadable (%s)" % (name, e))
        return 1
    in_head, ok = set(), set()
    for n, h in manifest.items():
        rc, blob = git_out(["cat-file", "blob", "HEAD:%s/%s" % (rel, n)])
        if rc == 0:
            in_head.add(n)
            if L.sha256_bytes(blob) == h:
                ok.add(n)
    good, text = L.committed_report(name, sorted(manifest), in_head, ok, True)
    print(text)
    return 0 if good else 1


def ledger_problems(name, folder, cache):
    """C4: the machine's own ledger (~/.h02n1_staging) must agree with a session folder. Skipped when this machine has no
    ledger for that machine id (for example a reviewer's copy of the repository)."""
    parts = name.split("_")
    if parts[0] != "sess" or len(parts) < 4:
        return []
    machine, k = parts[1], int(parts[2])
    if machine not in cache:
        cache[machine] = L.ledger_read(machine)
    rows = cache[machine]
    if not rows:
        return []
    out = []
    if not any(r["event"] == "STARTED" and r.get("k") == k for r in rows):
        out.append("the ledger has no STARTED line for session %d (run --recover to rebuild it)" % k)
    st = [r for r in rows if r["event"] == "STATUS" and r.get("k") == k]
    try:
        with open(os.path.join(folder, "session.json"), "rb") as fh:
            sj = json.loads(fh.read().decode("utf-8"))
    except (OSError, ValueError):
        return out
    if not st:
        out.append("the ledger has no STATUS line for session %d" % k)
    elif st[-1].get("status") != sj.get("status") or st[-1].get("valid_triples") != sj.get("valid_triples"):
        out.append("the ledger says %s with %s valid triples, the folder says %s with %s" % (
            st[-1].get("status"), st[-1].get("valid_triples"), sj.get("status"), sj.get("valid_triples")))
    return out


def cmd_verify(folders):
    if not folders:
        d = L.raw_dir()
        folders = [os.path.join(d, n) for n in sorted(os.listdir(d)) if os.path.isdir(os.path.join(d, n)) and L.folder_kind(n)] if os.path.isdir(d) else []
    if not folders:
        print("RAW: no folders under raw/")
        return 0
    rc = 0
    ledger_rows = {}
    for f in folders:
        problems, info = L.verify_folder(f)
        name = os.path.basename(f.rstrip("/\\"))
        problems += ledger_problems(name, f, ledger_rows)
        if problems:
            rc = 1
            print("RAW FAIL %s: %s" % (name, "; ".join(problems)))
        else:
            extra = ""
            if info["valid_triples"] is not None:
                extra = ", status %s, valid triples %d (A/A %d)" % (info["status"], info["valid_triples"], info["aa_valid"])
            elif info["status"] is not None:
                extra = ", %s" % info["status"]
            print("RAW OK %s: %d manifest files hash-matched, 0 CR bytes%s" % (name, info["files"], extra))
    return rc


def lock_conflict():
    """P:155: nothing may run on a machine while a measurement is running. The lock holder's own children (03 calls this
    script, 02 calls it for IC12) are allowed: the parent pid of this process may hold the lock."""
    cur = L.lock_read()
    if cur and L.pid_alive(cur.get("pid")) and cur.get("pid") not in (os.getpid(), os.getppid()):
        return "a measurement is running (pid %s, %s); this script does not run while the lock is held" % (cur.get("pid"), cur.get("kind"))
    return None


def main(argv):
    conflict = None if (argv and argv[0] == "--recover") else lock_conflict()     # recover() checks the lock itself
    if conflict:
        print("04_verify_raw.py REFUSED: " + conflict)
        return 3
    if argv and argv[0] == "--scripts":
        return cmd_scripts()
    if argv and argv[0] == "--go":
        return cmd_go()
    if argv and argv[0] == "--ic":
        return cmd_ic()
    if argv and argv[0] == "--recover":
        return cmd_recover()
    if argv and argv[0] == "--committed":
        if len(argv) != 2:
            print("usage: 04_verify_raw.py --committed <folder>")
            return 2
        return cmd_committed(argv[1])
    if argv and argv[0].startswith("--"):
        print("unknown flag %s" % argv[0])
        return 2
    return cmd_verify(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
