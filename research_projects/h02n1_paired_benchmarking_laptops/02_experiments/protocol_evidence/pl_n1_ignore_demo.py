#!/usr/bin/env python3
"""H02N1 protocol_lock evidence (round 3, point N1): do the commit commands of Appendix A get every file of a raw
folder into git, although the repository ignores *.jsonl?

Standard library only. Works in a throw-away clone of this repository (shared object store, sparse checkout of the
repository's own .gitignore and of this topic's 02_experiments folder) inside a temporary directory that is deleted at
the end. Nothing is written to, staged in, or committed to the real repository. The files are PLACEHOLDERS with the
names of Appendix B; no measurement script exists and nothing is measured.
Run from this folder:  python3 pl_n1_ignore_demo.py > pl_n1_ignore_demo_stdout.txt      (exit code 1 if an expectation fails)
"""
import hashlib
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = pathlib.Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip())
EXP = "research_projects/h02n1_paired_benchmarking_laptops/02_experiments"
LAYOUT = {   # Appendix B of protocol_lock.md
    "sess": ["session.json", "schedule.json", "trials.jsonl", "triples.jsonl", "diag.jsonl", "ledger.jsonl", "README.txt"],
    "ic": ["ic_result.json", "calibration.json", "trials.jsonl", "README.txt"],
    "state": ["state.json", "cmd_outputs.txt", "README.txt"],
}
fails = 0


def git(clone, *args, ok=(0,)):
    r = subprocess.run(["git", "-c", "user.name=scratch", "-c", "user.email=scratch@example.invalid", "-c", "core.autocrlf=false", *args],
                       cwd=clone, capture_output=True, text=True)
    if r.returncode not in ok:
        raise RuntimeError(f"git {' '.join(args)} -> {r.returncode}: {r.stderr.strip()}")
    return r


def expect(cond, text):
    global fails
    print(("PASS | " if cond else "FAIL | ") + text)
    if not cond:
        fails += 1


def make_folder(clone, name, kind):
    d = clone / EXP / "raw" / name
    d.mkdir(parents=True)
    lines = []
    for f in LAYOUT[kind]:
        data = f"placeholder for {f} in {name}; not measurement data\n".encode()
        (d / f).write_bytes(data)
        lines.append(f"{hashlib.sha256(data).hexdigest()}  {f}\n")
    (d / "SHA256SUMS.txt").write_bytes("".join(lines).encode())
    return f"{EXP}/raw/{name}"


def committed_check(clone, rel):
    """The check protocol_lock.md assigns to `04_verify_raw.py --committed <folder>`; returns (line, exit code)."""
    manifest = {}
    for line in (clone / rel / "SHA256SUMS.txt").read_text().splitlines():
        h, f = line.split("  ", 1)
        manifest[f] = h
    in_head = set(git(clone, "ls-tree", "-r", "--name-only", "HEAD", "--", rel).stdout.split())
    present = [f for f in manifest if f"{rel}/{f}" in in_head]
    match = 0
    for f in present:
        blob = subprocess.run(["git", "cat-file", "blob", f"HEAD:{rel}/{f}"], cwd=clone, capture_output=True, check=True).stdout
        match += hashlib.sha256(blob).hexdigest() == manifest[f]
    sums = f"{rel}/SHA256SUMS.txt" in in_head
    n = len(manifest)
    name = rel.split("/")[-1]
    if len(present) == n and match == n and sums:
        return f"COMMITTED {name}: {len(present)}/{n} manifest files in HEAD, {match}/{n} blob hashes match, SHA256SUMS.txt in HEAD: yes", 0
    missing = sorted(f for f in manifest if f not in present)
    return (f"COMMIT INCOMPLETE {name}: {len(present)}/{n} manifest files in HEAD, {match}/{n} blob hashes match, "
            f"SHA256SUMS.txt in HEAD: {'yes' if sums else 'no'}; missing: {', '.join(missing)}"), 1


def main():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="h02n1_n1_"))
    try:
        clone = tmp / "clone"
        subprocess.run(["git", "clone", "--quiet", "--shared", "--no-checkout", str(REPO), str(clone)], check=True, capture_output=True)
        git(clone, "sparse-checkout", "set", "--no-cone", "/.gitignore", f"/{EXP}/")
        git(clone, "checkout", "--quiet")
        rules = (clone / ".gitignore").read_text(encoding="utf-8").splitlines()
        hits = [i + 1 for i, l in enumerate(rules) if l.strip() == "*.jsonl"]
        print(f"scratch clone: repository's own .gitignore checked out ({len(rules)} lines); rule '*.jsonl' on line(s) {hits}; "
              f"topic-level {EXP}/.gitignore present in the clone before the test: {(clone / EXP / '.gitignore').exists()}")

        print("== A. which names of the Appendix B layout does the repository ignore? (git check-ignore) ==")
        names = ([f"raw/sess_mac_01_20270101T000000Z/{f}" for f in LAYOUT["sess"] + ["SHA256SUMS.txt"]]
                 + [f"raw/ic_mac_20270101T000000Z/{f}" for f in LAYOUT["ic"] + ["SHA256SUMS.txt"]]
                 + [f"raw/state_mac_20270101T000000Z/{f}" for f in LAYOUT["state"] + ["SHA256SUMS.txt"]]
                 + ["GO.json", ".gitattributes", ".gitignore", "scripts/SCRIPTS_SHA256.txt", "scripts/03_session.py"])
        ignored = []
        for nme in names:
            r = git(clone, "check-ignore", "-v", f"{EXP}/{nme}", ok=(0, 1))
            if r.returncode == 0:
                ignored.append(nme)
                print(f"IGNORED | {nme} | by {r.stdout.split(chr(9))[0]}")
        print(f"names tested: {len(names)}; ignored: {len(ignored)}; every ignored name ends in .jsonl: {all(x.endswith('.jsonl') for x in ignored)}")
        expect(len(ignored) == 5 and all(x.endswith(".jsonl") for x in ignored), "the five .jsonl names of the layout are ignored, nothing else")

        print("== B. the round-2 command (plain `git add <folder>`): reproduces the reviewer's finding, and the new check catches it ==")
        s3 = make_folder(clone, "sess_mac_03_20270103T000000Z", "sess")
        r = git(clone, "add", s3)
        git(clone, "commit", "--quiet", "-m", "scratch: plain add", "--", s3)
        line, code = committed_check(clone, s3)
        print(f"$ git add <folder> -> exit {r.returncode}, output {r.stdout + r.stderr!r}")
        print(f"$ 04_verify_raw.py --committed <folder>   (logic of the check, run here) -> exit {code}")
        print(line)
        expect(code == 1 and "3/7" in line, "plain add leaves the four .jsonl files out; the --committed check exits 1 and names them")

        print("== C. the corrected commands of Appendix A (`git add -f -- <folder>`, commit, check), no topic-level .gitignore ==")
        for name, kind in (("sess_mac_01_20270101T000000Z", "sess"), ("ic_mac_20270101T000000Z", "ic"), ("state_mac_20270101T000000Z", "state")):
            rel = make_folder(clone, name, kind)
            git(clone, "add", "-f", "--", rel)
            git(clone, "commit", "--quiet", "-m", f"scratch: {name}", "--", rel)
            line, code = committed_check(clone, rel)
            print(line)
            expect(code == 0, f"{name}: every manifest file is in the commit and every blob hash matches")
        left = git(clone, "status", "--short", "--ignored", "--", f"{EXP}/raw").stdout.split("\n")
        left = [l for l in left if l.startswith("!!") and "sess_mac_03" not in l]
        expect(not left, f"`git status --ignored` under raw/ lists no ignored file left untracked in the three folders (lines: {len(left)})")

        print("== D. the topic-level .gitignore the worker creates (`!raw/**/*.jsonl`): plain add then works too ==")
        (clone / EXP / ".gitignore").write_text("!raw/**/*.jsonl\n", encoding="utf-8")
        still = [nme for nme in names if git(clone, "check-ignore", "-q", f"{EXP}/{nme}", ok=(0, 1)).returncode == 0]
        print(f"names still ignored after the topic-level file exists: {len(still)}")
        expect(not still, "git check-ignore reports none of the layout names as ignored")
        rel = make_folder(clone, "sess_mac_02_20270102T000000Z", "sess")
        git(clone, "add", "--", rel)
        git(clone, "commit", "--quiet", "-m", "scratch: plain add with topic-level rule", "--", rel)
        line, code = committed_check(clone, rel)
        print(line)
        expect(code == 0, "plain add under the topic-level rule: every manifest file is in the commit")
        real = subprocess.run(["git", "status", "--short", "--", EXP + "/raw"], cwd=REPO, capture_output=True, text=True).stdout
        expect(real.strip() == "", "the real repository's raw/ folder was not touched by this demo")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("RESULT:", "ALL PASS" if fails == 0 else f"{fails} FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
