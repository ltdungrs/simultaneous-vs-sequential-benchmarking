#!/usr/bin/env python3
"""H02N1 protocol_lock evidence (rounds 2 and 3, series s2): mechanical cross-check of protocol_lock.md against its evidence files.
Standard library only. Reads files; section 8 also runs `git diff -U0` and `git show` on protocol_lock.md (read-only).
Exit code 1 if any check fails.
Run from this folder:  python3 pl_refcheck.py > pl_refcheck_stdout.txt
"""
import hashlib
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
TOPIC = HERE.parent.parent
REPO = TOPIC.parent.parent
proto = (HERE.parent / "protocol_lock.md").read_text(encoding="utf-8")
flat = re.sub(r"\s+", " ", proto)
calc = (HERE / "pl_calc_stdout.txt").read_text(encoding="utf-8")
sim = (HERE / "pl_size_sim_stdout.txt").read_text(encoding="utf-8")
summ = (HERE / "pl_size_summary_stdout.txt").read_text(encoding="utf-8")
calc_src = (HERE / "pl_calc.py").read_text(encoding="utf-8")
fails = 0


def check(ok, label):
    global fails
    print(("PASS | " if ok else "FAIL | ") + label)
    if not ok:
        fails += 1


def vn(x):
    return x.replace(".", ",")


print("== 1. every #ID cited in protocol_lock.md exists as [ID] in pl_calc_stdout.txt or pl_size_summary_stdout.txt ==")
ids = sorted(set(re.findall(r"#([A-Za-z][A-Za-z0-9.\-]*)", proto)) - {"ID"})   # "#ID" is the placeholder used in Appendix D
known = set(re.findall(r"^\[([^\]]+)\]", calc, flags=re.M)) | set(re.findall(r"^\[([^\]]+)\]", summ, flags=re.M))
for i in ids:
    check(i in known, "#" + i)
print("cited ids:", len(ids), "| ids defined in the two stdout files:", len(known))

print("== 2. table of P1: the four probabilities of every row equal the phase B line of pl_size_sim_stdout.txt ==")
rows = re.findall(r"^\| `(B-\d\d)` \| (\d+) \| [^|]* \| [^|]* \| [^|]* \| (\d+) \| ([0-9,]+) \| ([0-9,]+) \| ([0-9,]+) \| ([0-9,]+) \|$", proto, flags=re.M)
sim_rows = {}
for line in sim.splitlines():
    m = re.match(r"\[(B-\d\d)\] (.*?) \| machines (\d+) \| ADV=([0-9.]+) EQ=([0-9.]+) REV=([0-9.]+) INC=([0-9.]+)", line)
    if m:
        sim_rows[m.group(1)] = (re.search(r"n=(\d+)", m.group(2)).group(1), m.group(3), [vn(m.group(k)) for k in (4, 5, 6, 7)])
for rid, n, mach, a, e, r, i in rows:
    want = sim_rows.get(rid)
    check(want is not None and want == (n, mach, [a, e, r, i]), f"{rid} | protocol n={n} machines={mach} {[a, e, r, i]} | stdout {want}")
check(len(rows) == len(sim_rows) == 28, f"rows in protocol {len(rows)}, phase B rows in stdout {len(sim_rows)}")

print("== 3. ranges quoted in the text equal the lines of pl_size_summary_stdout.txt ==")
for sid, n_expected in (("S-FD", 1), ("S-FD-60", 1), ("S-FD-TWO", 1), ("S-FE", 1), ("S-EQ-NULL-60", 2), ("S-PWR15-ALL", 1),
                        ("S-PWR20-60", 1), ("S-PWR20-48", 1), ("S-MCSE", 1)):
    line = [l for l in summ.splitlines() if l.startswith("[" + sid + "]")]
    pairs = re.findall(r"([0-9]\.[0-9]{4}) to ([0-9]\.[0-9]{4})", line[0]) if len(line) == 1 else []
    ok = len(pairs) == n_expected and all(f"{vn(a)} đến {vn(b)}" in flat for a, b in pairs)
    check(ok, f"[{sid}] {pairs} quoted in the protocol with decimal commas")
for sid in ("S-WORST-FD", "S-WORST-FE"):
    line = [l for l in summ.splitlines() if l.startswith("[" + sid + "]")][0]
    val = re.search(r"= ([0-9.]+) ; target 0.05 ; (\w+)", line)
    check(val.group(2) == "HELD" and vn(val.group(1)) in flat, f"[{sid}] {val.group(1)} {val.group(2)}")
rnd = [l for l in summ.splitlines() if l.startswith("[S-ROUND]")][0]
for a, b in re.findall(r"([0-9]\.[0-9]{2,3}) to ([0-9]\.[0-9]{2,3})", rnd):
    check(f"{vn(a)} đến {vn(b)}" in flat, f"[S-ROUND] {a} to {b} in the plain-language summary")
choice = [l for l in sim.splitlines() if l.startswith("[A-CHOICE]")][0]
a_nom = re.search(r"a_nom = ([0-9.]+)", choice).group(1)
a_eq = re.search(r"a_eq = ([0-9.]+)", choice).group(1)
check(f"A_NOM = {a_nom} " in calc_src and f"A_EQ = {a_eq} " in calc_src, f"pl_calc.py constants equal the simulation's choice a_nom={a_nom}, a_eq={a_eq}")
check("97,5%" in flat and "94%" in flat and "1,25 và 98,75" in flat and "phân vị 3 và 97" in flat, "interval levels 97.5% / 94% and their percentiles stated in the protocol")

print("== 4. headline numbers of the summary, P3, P4 and P6 appear on the cited pl_calc line ==")
for label, needle, in_proto in (
        ("T-SESS", "40.4 min", "40,4"), ("T-IC", "8.0 min; watchdog 19 min, occupies at most 20 min", "8,0"),
        ("T-WATCH", "after 68 min", "68 phút"), ("T-WATCH", "at most 70 min", "70 phút"), ("T-NOWATCH", "5.0 h per session", "5 giờ"),
        ("H-PLAN-1", "= 4.17 h", "4,17"), ("H-CAP-1", "= 10.33 h", "10,33"), ("H-PLAN-2", "8.34 h", "8,34"), ("H-CAP-2", "20.67 h", "20,67"),
        ("N-PLAN", "A/A triples 60, injected triples 30", "60 bộ ba A/A"), ("N-FLOOR", "= 48 valid A/A triples", "48"),
        ("N-FLOOR", "= 12 valid triples of which at least 80% of 10 = 8 are A/A", "ít nhất 12 hợp lệ trong đó ít nhất 8 là A/A"),
        ("IC-SKEW", "40 ms", "40 ms"), ("V-TIMEOUT", "20 s", "20 giây"), ("SESOI", "2.25 times", "2,25"), ("CV-SEQ", "3.68%", "3,7%"),
        ("DAYS", ">= 3 days", "ít nhất 3 ngày"), ("CAL-CAP", "21 days", "21 ngày"), ("T-AA", "148.5 s", "2,5 phút"),
        ("IC-DUR", "0.99 s to 1.25 s", "[0,99 ; 1,25]"), ("IC-SKEWCTL", "0.18 s to 0.40 s", "[0,18 ; 0,40]"), ("IC-TMIN", "30 s", "30 giây"),
        ("V4-THR", "Limit 0.1 s", "0,1 giây"), ("POWER-READS", "about 58 s", "58 giây"), ("IC-MEM", "256 MiB", "256 MiB"),
        ("LEVELS", "percentiles 1.25 and 98.75", "1,25 và 98,75"), ("B-COUNT", "B = 10000", "10 000"), ("CLASS", "at least 12 valid A/A triples", "dưới 12 bộ ba A/A"),
        ("IC-CTL-BUG", "cannot expose: a unit error common to both sides", "không lộ được lỗi đơn vị chung"), ("DISK", "1 GB", "1 GB")):
    line = [l for l in calc.splitlines() if l.startswith("[" + label + "]")]
    check(len(line) == 1 and needle in line[0] and in_proto in flat, f"[{label}] has '{needle}' and the protocol has '{in_proto}'")

print("== 5. sentences quoted from sources are present, character for character, in the cited files ==")
E = "research_projects/h02n1_paired_benchmarking_laptops/02_experiments/protocol_evidence/"
quotes = (
    ("h02_cross_hardware_latency/pivot_2026-12-23/evidence/N1_revised_log.txt", "We did not examine the synchronized interference of benchmarks in depth."),
    ("h02_cross_hardware_latency/pivot_2026-12-23/evidence/N1_revised_log.txt", "More measurements could also examine the required number of runs to achieve reasonable accuracy."),
    ("h02_cross_hardware_latency/pivot_2026-12-23/evidence/N1_revised_log.txt", "the results were similar in the cloud and bare-metal environments"),
    # [message removed]
    # [message removed]
    # [message removed]
    ("research_pipeline/NEEDS_USER.md", "the instrument check and the sessions that an agent can start on this Mac M3 Pro are approved (no sudo, no installs outside a project venv)"),
    (E + "tosem_3838807_access_stdout.txt", "a personal laptop"),
    (E + "tosem_3838807_access_stdout.txt", "hardware optimizations, system settings, and runtime options"),
    (E + "mac_round2_docs_stdout.txt", "will continue to increment while the system is asleep"),
    (E + "mac_round2_docs_stdout.txt", "in the same manner as CLOCK_MONOTONIC_RAW, but that does not increment while the system is asleep"),
    (E + "win_clock_docs_log.txt", "The unbiased interrupt-time count does not include time the system spends in sleep or hibernation."),
    ("research_projects/h02n1_paired_benchmarking_laptops/00_meta/devices.json", "PRIMARY and only required measurement machine"),
    ("research_projects/h02n1_paired_benchmarking_laptops/00_meta/devices.json", "OPTIONAL EXTENSION ONLY"),
)
for rel, q in quotes:
    text = re.sub(r"\s+", " ", (REPO / rel).read_text(encoding="utf-8"))
    check(q in text and q in flat, f"{rel.split('/')[-1]} :: {q[:70]}")

print("== 6. repo paths named in protocol_lock.md exist ==")
paths = sorted(set(re.findall(r"`((?:h02_cross_hardware_latency|research_pipeline|00_meta|06_reviews|protocol_evidence)/[A-Za-z0-9_./\-]+)", proto)))
for rel in paths:
    rel = rel.split("#")[0].rstrip(".")
    cand = [REPO / rel, TOPIC / rel, HERE.parent / rel]
    check(any(c.exists() for c in cand), rel)

print("== 7. structure and wording rules ==")
for k in range(1, 8):
    check(len(re.findall(rf"^## P{k}\. ", proto, flags=re.M)) == 1, f"heading P{k}")
check("harness/" not in proto.replace("`h02_cross_hardware_latency/harness/`", ""), "old harness named only once, in the forbidden column")
check(not re.search(r"python3? T/|-- T/|grep -rn [^\n]* T/", proto), "no command uses the shorthand T/ (code F5)")
check(not re.search(r"0,052(?![0-9])|0,193(?![0-9])", proto) and "tự chấm không đổi" not in proto, "no probability-of-success scoring by the producer (NO-QUESTIONS-1)")
check("@@" not in proto, "no unfilled placeholder")
check(len(re.findall(r"^\| IC\d+ \|", proto, flags=re.M)) == 14 and "PASS (14/14)" in proto and "12/12" not in proto, "14 instrument-check items, stated consistently")
check("M = 2" not in proto, "no two-test family left in the decision rule")
check("Cần anh trả lời" not in proto, "no step waits for a user answer")

print("== 8. every changed block of protocol_lock.md is a row of Appendix F (27e9ec20a to aabaeaba1) or Appendix G (aabaeaba1 to this file) ==")


def span(start, length):
    length = 1 if length == "" else int(length)
    if length == 0:
        return "—"
    return start if length == 1 else f"{start}-{int(start) + length - 1}"


def appendix(text, letter):
    """(line of the heading, text of the appendix up to the next level-2 heading)"""
    m = re.search(rf"^## Phụ lục {letter} .*?(?=^## )", text, flags=re.M | re.S)
    return (text[:m.start()].count("\n") + 1, m.group(0)) if m else (None, "")


proto_r3 = subprocess.run(["git", "show", "aabaeaba1:./protocol_lock.md"], cwd=HERE.parent, capture_output=True).stdout.decode("utf-8")
check(appendix(proto, "F")[1] == appendix(proto_r3, "F")[1] != "", "Appendix F is byte-identical to the one of aabaeaba1")
for letter, revs, text in (("F", ["27e9ec20a", "aabaeaba1"], proto_r3), ("G", ["aabaeaba1"], proto)):
    diff = subprocess.run(["git", "diff", "-U0", *revs, "--", "protocol_lock.md"], cwd=HERE.parent, capture_output=True, text=True)
    hunks = re.findall(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", diff.stdout, flags=re.M)
    check(diff.returncode == 0 and len(hunks) > 0, f"git diff against {revs[0]} ran and found {len(hunks)} changed blocks")
    app_start, app = appendix(text, letter)
    check(app_start is not None, f"Appendix {letter} present")
    listed = 0
    for o_s, o_l, n_s, n_l in hunks:
        if app_start and int(n_s) <= app_start < int(n_s) + (1 if n_l == "" else int(n_l)):
            check(o_l == "0", f"the block of new lines {span(n_s, n_l)} is Appendix {letter} itself (heading on line {app_start}), a pure addition")
            continue
        row = f"| {span(o_s, o_l)} | {span(n_s, n_l)} |"
        ok = any(l.startswith(row) for l in app.splitlines())
        listed += ok
        check(ok, f"changed block old {span(o_s, o_l)} -> new {span(n_s, n_l)} has the row '{row}'")
    table_rows = len(re.findall(r"^\| (?:\d+(?:-\d+)?|—) \| \d+(?:-\d+)? \| [^|]+ \|", app, flags=re.M))
    check(table_rows == listed == len(hunks) - 1, f"rows in Appendix {letter} {table_rows} = changed blocks outside the appendix {len(hunks) - 1}")

print("== 9. round 3: points N1, N2 and the unchanged simulation ==")
demo = (HERE / "pl_n1_ignore_demo_stdout.txt").read_text(encoding="utf-8")
check(demo.rstrip().endswith("RESULT: ALL PASS"), "pl_n1_ignore_demo_stdout.txt ends with RESULT: ALL PASS")
for needle in ("COMMIT INCOMPLETE sess_mac_03_20270103T000000Z: 3/7 manifest files in HEAD",
               "COMMITTED sess_mac_01_20270101T000000Z: 7/7 manifest files in HEAD, 7/7 blob hashes match",
               "COMMITTED ic_mac_20270101T000000Z: 4/4 manifest files in HEAD, 4/4 blob hashes match",
               "COMMITTED state_mac_20270101T000000Z: 3/3 manifest files in HEAD, 3/3 blob hashes match",
               "names tested: 22; ignored: 5; every ignored name ends in .jsonl: True",
               "names still ignored after the topic-level file exists: 0"):
    check(needle in demo, "demo stdout has: " + needle[:80])
check("3/7 và phép kiểm báo đúng bốn file thiếu" in flat and "7/7, 4/4 và 3/3" in flat and "đúng 5 tên" in flat, "the protocol quotes the demo's counts 3/7, 7/7, 4/4, 3/3 and 5")
check(not re.search(r"^git add (?!-f -- )", proto, flags=re.M) and len(re.findall(r"^git add -f -- research_projects/", proto, flags=re.M)) == 1,
      "the printed commit command is `git add -f -- <folder>`; no plain `git add <folder>` line is left")
check(len(re.findall(r"04_verify_raw\.py --committed research_projects/", proto)) == 1 and "COMMITTED <tên thư mục>: n/n manifest files in HEAD, n/n blob hashes match" in flat,
      "the --committed check and the line it must print are stated")
check("!raw/**/*.jsonl" in proto and "`git check-ignore research_projects/h02n1_paired_benchmarking_laptops/02_experiments/raw/x/trials.jsonl" in proto,
      "topic-level .gitignore rule and its pre-flight row are stated")
check("Kết quả: CHẤP THUẬN" in proto and "ic_review_sha256" in proto and "TRẢ VỀ hay BÁC BỎ thì KHÔNG buổi nào được chạy" in flat and "do research-worker ghi" in flat,
      "GO for sessions names the required verdict, who writes GO.json and what --go checks")
for word in ("cây git ở phần script không sạch", "`grep` thấy đường dẫn của cách đo cũ", "thuộc tính xuống dòng của `raw/` chưa đặt"):
    check(word in flat, "pre-flight row classified as a counted refusal: " + word)
for name, want in (("pl_size_sim.py", "6a20f5b2fd035579e45409e81ed37661c885b5be4c070abc66f593371bccfec1"),
                   ("pl_size_sim_stdout.txt", "b2f5337cdcd6a5433950dac2787c6a5d83cfe35d87dde6c9157b6b0362110ecb")):
    got = hashlib.sha256((HERE / name).read_bytes()).hexdigest()
    check(got == want and want in proto, f"{name} unchanged since 27e9ec20a (SHA-256 {got[:16]}...) and the hash is quoted in Appendix F")
print("== 10. series s2: point N4, the ignore row of P5 ==")
verb = (HERE / "pl_n4_preflight_verbatim_stdout.txt").read_text(encoding="utf-8")
row = [l for l in proto.split("## P5. ")[1].split("## P6. ")[0].splitlines() if "check-ignore" in l]
cells = [c.strip() for c in row[0].strip("| ").split(" | ")] if len(row) == 1 else ["", "", ""]
check(len(row) == 1 and " -v " not in cells[1], "one ignore row in P5, printed without -v")
check(cells[1] != "" and verb.count("$ " + cells[1].strip("`") + "\n") == 2 and verb.count("expected cell: " + cells[2] + "\n") == 2,
      "the command and the expected cell of that row are, character for character, the ones pl_n4_preflight_verbatim.py ran in the two states")
check(verb.rstrip().endswith("RESULT: ALL PASS") and "\nFAIL" not in verb, "pl_n4_preflight_verbatim_stdout.txt ends with RESULT: ALL PASS")
for needle in ("set-up in place: expected result met (must be: met)", "topic-level .gitignore missing: expected result NOT met (must be: NOT met)",
               "text of aabaeaba1, set-up in place: expected result NOT met (must be: NOT met)"):
    check(re.search(r"^PASS \| L520, " + re.escape(needle), verb, flags=re.M) is not None, "verbatim run has: L520, " + needle)
not_run = re.findall(r"^NOT RUN \| L(\d+) ", verb, flags=re.M)
sentence = re.search(r"\*\*Chưa chạy được (\d+) dòng\*\*: ([^.]*)\.", flat)
check(sentence is not None and int(sentence.group(1)) == len(not_run) and sorted(re.findall(r"\d+", sentence.group(2))) == sorted(not_run),
      f"Appendix G names exactly the {len(not_run)} rows that could not be run: {', '.join(not_run)}")
print("RESULT:", "ALL PASS" if fails == 0 else f"{fails} FAIL")
sys.exit(1 if fails else 0)
