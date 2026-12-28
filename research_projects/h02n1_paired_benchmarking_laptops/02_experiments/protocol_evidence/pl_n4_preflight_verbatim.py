#!/usr/bin/env python3
"""H02N1 protocol_lock evidence (series s2, point N4): run the printed pre-flight commands of P5 VERBATIM.

Every command and every expected result is EXTRACTED from the table of P5 in the protocol_lock.md that lies next to this
folder; no command is retyped here. The two set-up files (.gitattributes, .gitignore) are extracted from the tree of
Appendix B, the run-time expression of note J1 from Appendix C. The commands run through /bin/sh from the root of a
throw-away clone (shared object store, sparse checkout) in a temporary directory that is deleted at the end. Files are
PLACEHOLDERS; no measurement script exists, nothing is measured, nothing is written to the real repository.

How an "expected" cell is read (the part before the first parenthesis only):
  "rong" / "khong dong nao"  -> standard output is empty          "ma thoat N"      -> exit code is N
  "ket thuc bang `X`"        -> one line, and it ends with X      "so >= N"         -> one integer, at least N
Anything else is "not comparable today" and is listed with its reason, never counted as met.
Run from this folder:  python3 pl_n4_preflight_verbatim.py > pl_n4_preflight_verbatim_stdout.txt   (exit code 1 if an expectation fails)
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = pathlib.Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip())
TOPIC = "research_projects/h02n1_paired_benchmarking_laptops"
EXP, DER = f"{TOPIC}/02_experiments", f"{TOPIC}/03_derived"
proto = (HERE.parent / "protocol_lock.md").read_text(encoding="utf-8")
OLD = "aabaeaba1"   # the version the round-3 ruling was about; used only as a control in section 6
fails = 0


def expect(cond, text):
    global fails
    print(("PASS | " if cond else "FAIL | ") + text)
    fails += 0 if cond else 1


def rows_of_p5(text):
    """(line number, condition, command cell, expected cell) of every row of the P5 table."""
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("## P5. "))
    end = next(i for i, l in enumerate(lines) if l.startswith("## P6. "))
    out = []
    for i in range(start, end):
        if lines[i].startswith("| ") and not lines[i].startswith("| Điều kiện |"):
            cells = [c.strip() for c in lines[i].strip().strip("|").split(" | ")]
            assert len(cells) == 3, f"line {i + 1}: {len(cells)} cells"
            out.append((i + 1, *cells))
    return out


def compare(expected, code, stdout):
    """True / False, or None when the cell cannot be compared today."""
    need = expected.split(" (")[0]
    tests = []
    if "không dòng nào" in need or "rỗng" in need:
        tests.append(stdout == "")
    m = re.search(r"mã thoát (\d+)", need)
    if m:
        tests.append(code == int(m.group(1)))
    m = re.search(r"kết thúc bằng `([^`]+)`", need)
    if m:
        tests.append(len(stdout.splitlines()) == 1 and stdout.rstrip("\n").endswith(m.group(1)))
    m = re.search(r"số ≥ (\d+)", need)
    if m:
        tests.append(stdout.strip().isdigit() and int(stdout) >= int(m.group(1)))
    return all(tests) if tests else None


def run(cmd, clone):
    r = subprocess.run(["/bin/sh", "-c", cmd], cwd=clone, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def git(clone, *args):
    subprocess.run(["git", "-c", "user.name=scratch", "-c", "user.email=scratch@example.invalid", "-c", "core.autocrlf=false",
                    "-c", "commit.gpgsign=false", *args], cwd=clone, capture_output=True, text=True, check=True)


def main():
    rows = rows_of_p5(proto)
    tree = proto.split("## Phụ lục B")[1].split("```")[1]
    setup = {n: re.search(rf"^├── {re.escape(n)}\s+`([^`]+)`", tree, flags=re.M).group(1) + "\n" for n in (".gitattributes", ".gitignore")}
    seven = re.findall(r"^\| `scripts/([a-z0-9_]+\.py)` \|", proto, flags=re.M)
    print(f"P5 table: {len(rows)} rows, protocol lines {rows[0][0]}-{rows[-1][0]}; set-up read from Appendix B: {setup}; script names read from P2: {len(seven)}")

    print("\n== 1. which rows can be run today ==")
    runnable, not_run = [], []
    for ln, cond, cell, exp in rows:
        cmds = [c for c in re.findall(r"`([^`]+)`", cell) if re.match(r"(git|grep|python3) ", c)]
        needs = [s for c in cmds for s in re.findall(r"scripts/(\d\d_\w+\.py)", c) if not (REPO / EXP / "scripts" / s).exists()]
        if len(cmds) == 1 and not needs:
            runnable.append((ln, cond, cmds[0], exp))
            print(f"RUN     | L{ln} | {cond}")
        else:
            why = f"needs scripts/{needs[0]}, not written yet" if needs else "no command printed: a self-check inside a measurement script that is not written yet"
            not_run.append(ln)
            print(f"NOT RUN | L{ln} | {cond} | {why}")
    print(f"rows run: {len(runnable)}; rows not run: {len(not_run)}")
    find = lambda prefix: next(r for r in runnable if r[2].startswith(prefix))
    ignore, grep, attr, status = find("git check-ignore"), find("grep"), find("git check-attr"), find("git status")

    real_status = lambda: subprocess.run(["git", "status", "--short", "--ignored", "--", EXP, DER], cwd=REPO, capture_output=True, text=True).stdout
    before = real_status()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="h02n1_n4_"))
    try:
        clone = tmp / "clone"
        subprocess.run(["git", "clone", "--quiet", "--shared", "--no-checkout", str(REPO), str(clone)], check=True, capture_output=True)
        git(clone, "sparse-checkout", "set", "--no-cone", "/.gitignore", f"/{EXP}/", f"/{DER}/")
        git(clone, "checkout", "--quiet")
        exp_dir, scripts = clone / EXP, clone / EXP / "scripts"
        scripts.mkdir(exist_ok=True)
        for s in seven:
            (scripts / s).write_bytes(b"# placeholder, not a measurement script\n")
        for n, text in setup.items():
            (exp_dir / n).write_bytes(text.encode())
        git(clone, "add", "-f", "--", EXP)
        git(clone, "commit", "--quiet", "--allow-empty", "-m", "scratch: set-up of Appendix B with placeholder scripts")

        def remove(name):      # state "the worker never created the file": absent from the folder AND from git (git reads attributes from its index too)
            git(clone, "rm", "--quiet", "--", f"{EXP}/{name}")
            git(clone, "commit", "--quiet", "-m", f"scratch: without {name}")

        def put_back(name):
            (exp_dir / name).write_bytes(setup[name].encode())
            git(clone, "add", "-f", "--", f"{EXP}/{name}")
            git(clone, "commit", "--quiet", "-m", f"scratch: with {name}")

        def show(row, want, state):
            ln, _, cmd, exp = row
            code, out, err = run(cmd, clone)
            met = compare(exp, code, out)
            shown = "one integer" if out.strip().isdigit() else (out.rstrip("\n").replace("\t", " <TAB> ") or "(nothing)")
            print(f"  L{ln} $ {cmd}\n      exit {code}; stdout: {shown}; stderr: {err.strip() or '(nothing)'}\n      expected cell: {exp}")
            if met is None:
                print("      NOT COMPARABLE TODAY: the command runs, but the value it must equal lives in a file that does not exist yet")
            else:
                expect(met == want, f"L{ln}, {state}: expected result {'met' if met else 'NOT met'} (must be: {'met' if want else 'NOT met'})")
            return code, out

        print("\n== 2. set-up of Appendix B in place: every runnable row, verbatim, must give its expected result ==")
        good = {row[0]: show(row, True, "set-up in place") for row in runnable}

        print("\n== 3. N4: topic-level .gitignore missing: the ignore row must give a DIFFERENT result ==")
        remove(".gitignore")
        bad = show(ignore, False, "topic-level .gitignore missing")
        expect(bad[0] != good[ignore[0]][0] and bad[1] != good[ignore[0]][1],
               f"exit code and stdout both differ between the two states: {good[ignore[0]][0]} vs {bad[0]}; {len(good[ignore[0]][1].splitlines())} vs {len(bad[1].splitlines())} line(s)")
        said = re.search(r"thiếu file đó thì .*mã thoát (\d+)", ignore[3])
        path = ignore[2].split()[-1]
        expect(bool(said) and bad[0] == int(said.group(1)) and bad[1] == path + "\n", "the cell also states the failing result (the path is printed, with that exit code), and that is what is seen")
        put_back(".gitignore")
        code, out, _ = run(ignore[2], clone)
        expect((code, out) == good[ignore[0]], "file put back: the good result returns")

        print("\n== 4. the other rows can fail too (one broken state each) ==")
        victim = scripts / seven[0]
        keep = victim.read_bytes()
        victim.write_bytes(keep + b"# edited after commit\n")
        show(status, False, "a script edited after its commit")
        needle = re.search(r'grep -rn "([^"]+)"', grep[2]).group(1)
        victim.write_bytes(f"OLD = '{needle}'\n".encode())
        show(grep, False, "a script that holds the old path as a literal")
        victim.write_bytes(keep)
        remove(".gitattributes")
        show(attr, False, "topic-level .gitattributes missing")
        put_back(".gitattributes")

        print("\n== 5. note J1: the expression of Appendix C keeps the grep row silent, also in the compiled .pyc file ==")
        expr = re.search(r"`(\"[^`]*\.join\([^`]*\))`", proto.split("## Phụ lục C")[1].split("## Phụ lục D")[0]).group(1)
        half = len(needle) // 2
        for label, source, want in (("expression of Appendix C", expr, True), ("two literals joined by +", f"{needle[:half]!r} + {needle[half:]!r}", False)):
            victim.write_bytes(f"OLD = {source}\n".encode())
            code, out, _ = run(f'"{sys.executable}" -c "import sys;sys.path.insert(0,\'{EXP}/scripts\');import {victim.stem};print({victim.stem}.OLD)"', clone)
            expect(out.strip() == needle and any((scripts / "__pycache__").iterdir()), f"{label}: imported, compiled, evaluates to the string of the grep row")
            code, out, _ = run(grep[2], clone)
            expect(compare(grep[3], code, out) == want, f"{label}: the grep row prints {len(out.splitlines())} line(s)")
            shutil.rmtree(scripts / "__pycache__")
        victim.write_bytes(keep)

        print(f"\n== 6. control: the ignore row as printed at {OLD}, same test: this script must catch the defect of the ruling ==")
        text = subprocess.run(["git", "show", f"{OLD}:{EXP}/protocol_lock.md"], cwd=REPO, capture_output=True, check=True).stdout.decode("utf-8")
        ln, cond, cell, exp = next(r for r in rows_of_p5(text) if "check-ignore" in r[2])
        show((ln, cond, cell.strip("`"), exp), False, f"text of {OLD}, set-up in place")

        expect(real_status() == before, "git status of the real 02_experiments/ and 03_derived/ is the same before and after this script")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("RESULT:", "ALL PASS" if fails == 0 else f"{fails} FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
