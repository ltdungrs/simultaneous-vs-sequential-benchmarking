"""package_release_redacted.py - a redacted COPY of the topic's tracked files for a release; the repository itself is never changed.

What it does
  1. lists the tracked files of this topic (git ls-files; it refuses when one of them has uncommitted changes),
  2. copies every file byte for byte into a new folder that you give with --out (outside the repository),
     except the text files that contain the login name of this computer or an absolute home path, which are copied with
     the login name replaced by <user> and the home path (/Users/<name>, /home/<name>, C:\\Users\\<name>) by <HOME>,
  3. refuses (exit 2, nothing left behind) when a file of an evidence folder (raw/ or raw_rep/) or a binary file contains one,
     because evidence is never edited and a binary cannot be redacted by text replacement,
  4. when a redacted file is listed in a SHA256SUMS.txt of its own folder, rewrites that line of the copy and says so in the report,
  5. writes REDACTION_REPORT.json into the copy (per changed file: counts of each kind, SHA-256 before and after, manifest lines
     rewritten; and the list of home-relative design paths such as ~/.h02n1_staging that were left as they are because they name no person),
  6. re-scans the whole copy with a second, separate scan; any hit left is a failure (exit 3).
The login name is read at run time (getpass.getuser(), or --login) and is never printed or stored in the report; it is shown as <LOGIN>.
Nothing is published or sent anywhere: releasing is the user's own act.

Run (from the repository root):
    python3 research_projects/h02n1_paired_benchmarking_laptops/03_derived/package_release_redacted.py --out <empty folder outside the repo>
    python3 .../package_release_redacted.py --check-only        list what would change; writes nothing
    python3 .../package_release_redacted.py --selftest           tests on a small fake tree
Plain Python 3, standard library only.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import getpass
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC_DIR = os.path.dirname(HERE)
EVIDENCE_PARTS = ("/raw/", "/raw_rep/")
HOME_RE = re.compile(r"(?<![\w$}\)])/Users/[A-Za-z0-9._-]+|(?<![\w$}\)])/home/[A-Za-z0-9._-]+|[A-Za-z]:\\Users\\[^\\\s\"']+|[A-Za-z]:/Users/[^/\s\"']+")
TILDE_RE = re.compile(r"~/\.[A-Za-z0-9_]+")


class Refused(Exception):
    pass


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def git(args, cwd):
    p = subprocess.run(["git"] + args, cwd=cwd, capture_output=True)
    if p.returncode != 0:
        raise Refused("git %s failed: %s" % (" ".join(args[:2]), p.stderr.decode("utf-8", "replace").strip()))
    return p.stdout


def repo_root():
    return git(["rev-parse", "--show-toplevel"], HERE).decode("utf-8").strip()


def tracked_files(root, topic_rel):
    out = git(["ls-files", "-z", "--", topic_rel], root).decode("utf-8").split("\0")
    return [f for f in out if f]


def is_binary(b):
    return b"\0" in b or not _utf8_ok(b)


def _utf8_ok(b):
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def login_re(login):
    return re.compile(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(login))


def redact_text(text, lre):
    """-> (new text, {'home_path': n, 'login': m}). Home paths first (they may contain the login), then a bare login name."""
    text, n_home = HOME_RE.subn("<HOME>", text)
    text, n_login = lre.subn("<user>", text)
    return text, {"home_path": n_home, "login": n_login}


def scan_bytes(b, lre):
    """Second, independent scan used for the final check: returns the kinds found in the bytes."""
    kinds = []
    low = b
    if lre.pattern.encode("utf-8") and re.search(lre.pattern.encode("utf-8"), low):
        kinds.append("login")
    if re.search(rb"(?<![\w$}\)])(/Users/|/home/)[A-Za-z0-9._-]+", low) or re.search(rb"[A-Za-z]:[\\/]Users[\\/]", low):
        kinds.append("home_path")
    return kinds


def broad_scan(b, login):
    """The final check, built differently from the first pass on purpose: no regular expression for the login (a plain case-insensitive substring search),
    and a home path is any "/Users/", "/home/" or "\\Users\\" followed by a letter or digit, except where it follows a shell variable such as $w or ${S}
    (a scratch folder inside a test script). Returns the kinds found."""
    t = b.decode("utf-8", "replace")
    kinds = []
    if login.lower() in t.lower():
        kinds.append("login")
    for m in re.finditer(r"(/Users/|/home/|\\Users\\)[A-Za-z0-9]", t):
        if re.search(r"\$\{?\w+\}?$", t[max(0, m.start() - 16):m.start()]):
            continue
        kinds.append("home_path")
        break
    return kinds


def package(root, topic_rel, out, login, check_only=False):
    names = tracked_files(root, topic_rel)
    if not names:
        raise Refused("no tracked file under %s" % topic_rel)
    dirty = git(["status", "--porcelain", "--untracked-files=no", "--", topic_rel], root).decode("utf-8").strip()
    if dirty and not check_only:
        raise Refused("uncommitted changes under the topic folder; commit or stash them first:\n" + dirty[:600])
    lre = login_re(login)
    plan, tilde = [], {}
    problems = []
    for rel in names:
        p = os.path.join(root, rel)
        with open(p, "rb") as f:
            b = f.read()
        if is_binary(b):
            if scan_bytes(b, lre):
                problems.append("%s: binary file contains the login name or a home path (cannot be redacted by text replacement)" % rel)
            continue
        text = b.decode("utf-8")
        for t in TILDE_RE.findall(text):
            tilde.setdefault(rel, set()).add(t)
        new, counts = redact_text(text, lre)
        if counts["home_path"] or counts["login"]:
            if any(part in "/" + rel for part in EVIDENCE_PARTS):
                problems.append("%s: an evidence file contains the login name or a home path (evidence is never edited)" % rel)
            else:
                plan.append((rel, b, new.encode("utf-8"), counts))
    if problems:
        raise Refused("; ".join(problems))
    if check_only:
        return {"tracked_files": len(names), "files_to_redact": [(r, c) for r, _b, _n, c in plan], "tilde_design_paths": {k: sorted(v) for k, v in tilde.items()}}
    if os.path.exists(out) and os.listdir(out):
        raise Refused("--out %s exists and is not empty" % out)
    out_abs = os.path.abspath(out)
    if out_abs.startswith(os.path.abspath(root) + os.sep) or out_abs == os.path.abspath(root):
        raise Refused("--out must be outside the repository")
    os.makedirs(out_abs, exist_ok=True)
    try:
        redacted = {rel: (new, counts, sha256(old)) for rel, old, new, counts in plan}
        for rel in names:
            dst = os.path.join(out_abs, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if rel in redacted:
                with open(dst, "wb") as f:
                    f.write(redacted[rel][0])
            else:
                shutil.copyfile(os.path.join(root, rel), dst)
        manifests = []
        for rel, (new, counts, before) in sorted(redacted.items()):
            man = os.path.join(out_abs, os.path.dirname(rel), "SHA256SUMS.txt")
            if os.path.exists(man):
                with open(man, "rb") as f:
                    lines = f.read().decode("utf-8").split("\n")
                base = os.path.basename(rel)
                changed = False
                for i, ln in enumerate(lines):
                    m = re.match(r"^([0-9a-f]{64})(\s+\*?)(.+)$", ln)
                    if m and m.group(3).strip() == base:
                        lines[i] = "%s%s%s" % (sha256(new), m.group(2), m.group(3))
                        changed = True
                if changed:
                    with open(man, "wb") as f:
                        f.write("\n".join(lines).encode("utf-8"))
                    manifests.append({"manifest": os.path.relpath(man, out_abs).replace(os.sep, "/"), "line_for": base})
        report = {"_note": "login name shown as <LOGIN>; replacements are <user> and <HOME>; evidence folders are copied byte for byte",
                  "topic": topic_rel, "files_copied": len(names),
                  "files_redacted": [{"file": rel, "home_path_replacements": c["home_path"], "login_replacements": c["login"], "sha256_before": b, "sha256_after": sha256(new)}
                                     for rel, (new, c, b) in sorted(redacted.items())],
                  "manifest_lines_rewritten": manifests,
                  "left_unchanged_design_paths": {k: sorted(v) for k, v in sorted(tilde.items())}}
        with open(os.path.join(out_abs, "REDACTION_REPORT.json"), "wb") as f:
            f.write((json.dumps(report, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
        # the check: a second scan of every file of the copy (the report included)
        left = []
        for dp, _dn, fn in os.walk(out_abs):
            for n in fn:
                p = os.path.join(dp, n)
                with open(p, "rb") as f:
                    kinds = broad_scan(f.read(), login)
                if kinds:
                    left.append("%s (%s)" % (os.path.relpath(p, out_abs).replace(os.sep, "/"), ",".join(kinds)))
        if left:
            shutil.rmtree(out_abs, ignore_errors=True)               # a leaking copy must not stay on disk
            raise Refused("CHECK FAILED, %d file(s) still hold the login name or a home path: %s" % (len(left), "; ".join(left[:10])))
        report["_check"] = "second scan (a different, broader one) of %d files found no login name and no home path" % sum(len(f) for _d, _n, f in os.walk(out_abs))
        return report
    except Refused:
        raise


def selftest():
    login = "tester7"
    users, homes = "/" + "Users" + "/", "/" + "home" + "/"                      # built here so that this file holds no home path itself
    with tempfile.TemporaryDirectory() as d:
        root = os.path.join(d, "repo")
        topic = "research_projects/t1"
        os.makedirs(os.path.join(root, topic, "logs"))
        os.makedirs(os.path.join(root, topic, "raw/s1"))
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.email", "t@example.invalid"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)
        w = lambda rel, data: open(os.path.join(root, topic, rel), "wb").write(data)
        w("logs/out.txt", ("OK written to " + users + "tester7/Projects/x/metrics.json by tester7\nC:\\" + "Users\\tester7\\a and ~/.h02n1_staging stay\n").encode())
        w("logs/SHA256SUMS.txt", ("%s  out.txt\n" % sha256(b"old")).encode())
        w("logs/clean.txt", b"nothing here\n")
        w("raw/s1/trials.jsonl", b"{\"a\": 1}\n")
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "t"], cwd=root, check=True)
        out = os.path.join(d, "out")
        rep = package(root, topic, out, login)
        got = open(os.path.join(out, topic, "logs/out.txt"), "rb").read().decode()
        assert "tester7" not in got and "<HOME>/Projects" in got and "by <user>" in got and "<HOME>\\a" in got and "~/.h02n1_staging" in got, got
        assert open(os.path.join(out, topic, "logs/clean.txt"), "rb").read() == b"nothing here\n"
        man = open(os.path.join(out, topic, "logs/SHA256SUMS.txt"), "rb").read().decode()
        assert sha256(got.encode()) in man, man
        assert len(rep["manifest_lines_rewritten"]) == 1 and rep["files_redacted"][0]["home_path_replacements"] == 2
        assert broad_scan(("x " + users + "tester7/a").encode(), login) == ["login", "home_path"]
        assert broad_scan(("cp a $w" + homes + ".h02n1_staging/b").encode(), login) == []
        assert broad_scan(("p=${S}" + homes + "x").encode(), login) == []
        assert broad_scan(b"Tester7 here", login) == ["login"]
        # evidence containing the login: refused
        w("raw/s1/trials.jsonl", ("{\"p\": \"" + homes + "tester7/x\"}\n").encode())
        subprocess.run(["git", "commit", "-q", "-am", "t2"], cwd=root, check=True)
        try:
            package(root, topic, os.path.join(d, "out2"), login)
            raise AssertionError("evidence file with a home path was accepted")
        except Refused as r:
            assert "evidence" in str(r)
        assert not os.path.exists(os.path.join(d, "out2")), "a refusal left a folder behind"
        # binary containing the login: refused
        w("raw/s1/trials.jsonl", b"{\"a\": 1}\n")
        w("logs/pic.bin", b"\0\1tester7\2")
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "t3"], cwd=root, check=True)
        try:
            package(root, topic, os.path.join(d, "out3"), login)
            raise AssertionError("binary file with the login was accepted")
        except Refused as r:
            assert "binary" in str(r)
        # uncommitted change: refused
        os.remove(os.path.join(root, topic, "logs/pic.bin"))
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "t4"], cwd=root, check=True)
        w("logs/clean.txt", b"edited\n")
        try:
            package(root, topic, os.path.join(d, "out4"), login)
            raise AssertionError("dirty tree was accepted")
        except Refused as r:
            assert "uncommitted" in str(r)
    print("SELFTEST OK: redaction, manifest line, evidence refusal, binary refusal, dirty-tree refusal, no folder left after a refusal")


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--login", default=None)
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    root = repo_root()
    topic_rel = os.path.relpath(TOPIC_DIR, root).replace(os.sep, "/")
    login = args.login or getpass.getuser()
    try:
        if args.check_only:
            r = package(root, topic_rel, None, login, check_only=True)
            print("CHECK: %d tracked files; %d would be redacted:" % (r["tracked_files"], len(r["files_to_redact"])))
            for rel, c in r["files_to_redact"]:
                print("  %s  home paths: %d, login name: %d" % (rel, c["home_path"], c["login"]))
            print("design paths of the form ~/.name left as they are: %d files" % len(r["tilde_design_paths"]))
            return 0
        if not args.out:
            print("REDACTION REFUSED: give --out <empty folder outside the repository>")
            return 2
        rep = package(root, topic_rel, args.out, login)
        print("REDACTION OK: %d files copied to %s; %d redacted; %s" % (rep["files_copied"], args.out, len(rep["files_redacted"]), rep["_check"]))
        return 0
    except Refused as r:
        msg = str(r)
        if "CHECK FAILED" in msg:
            print("REDACTION FAILED: " + msg)
            return 3
        print("REDACTION REFUSED: " + msg)
        if args.out and os.path.isdir(args.out) and not args.check_only and not os.listdir(args.out):
            pass
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
