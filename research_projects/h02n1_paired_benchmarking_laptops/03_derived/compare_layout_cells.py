"""compare_layout_cells.py - cell-by-cell check of a layout change of the tables: old = a commit (git blobs), new = the working tree.

Every value cell of every data row is compared as exact text (the first cell of a row is its label and may be reworded; changed labels are printed, with
their section line, so that a row cannot silently move). Captions, footnotes and the sequence of (table, id, file) reads are compared too. Header rows and
section lines are not data rows. Nothing is written; the output is for a person to read (rows that differ are listed, the exit code does not judge them).

Run (repository root):  python3 h02_cross_hardware_latency/h02n1_paired_benchmarking_laptops/03_derived/compare_layout_cells.py [COMMIT]
The default commit 7df74514e is the state before the layout fix of 2026-12-27.
"""
import json, re, subprocess, sys, os
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OLD = sys.argv[1] if len(sys.argv) > 1 else "7df74514e"
REL = "h02_cross_hardware_latency/h02n1_paired_benchmarking_laptops/03_derived/tables"
NAMES = ["tab_01_design_machine", "tab_02_sessions_triples", "tab_03_results", "tab_04_replication", "tab_05_per_workload", "appendix_online_tables"]
def old(n): return subprocess.run(["git", "show", "%s:%s/%s" % (OLD, REL, n)], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")
def new(n): return open(os.path.join(ROOT, REL, n), "rb").read().decode("utf-8").replace("\r\n", "\n")

def tables(tex):
    out = []
    for block in tex.split("\\begin{table*}[t]")[1:]:
        cap = re.search(r"\\caption\{.*\}\\label\{(tab:\w+)\}", block)
        rows, sec, notes, header_seen = [], "", [], False
        for line in block.split("\n"):
            if line.startswith(r"{\footnotesize") or line.startswith(r"\begin{flushleft}"):
                notes.append(line); continue
            if not line.endswith(r"\\"):
                continue
            body = line[:-2]
            m = re.match(r"\\multicolumn\{\d+\}\{[^ ]*?p\{[^}]*\}@\{\}\}\{\\textit\{(.*)\}\}$", body)
            if m:
                sec = m.group(1); continue
            if body.startswith(r"\textbf") or body.startswith("& \\textbf"):
                continue                                     # header and sub-header rows
            cells = body.split(" & ")
            vals = []
            for c in cells[1:]:
                sm = re.match(r"\\multicolumn\{\d+\}\{.*?p\{[^}]*\}@\{\}\}\{(.*)\}$", c)
                vals.append(sm.group(1) if sm else c)
            rows.append((sec, cells[0], vals))
        out.append((cap.group(1), cap.group(0), rows, notes))
    return out

total = differ = 0
for n in NAMES:
    for (la, ca, ra, na), (lb, cb, rb, nb) in zip(tables(old(n + ".tex")), tables(new(n + ".tex"))):
        assert la == lb, (la, lb)
        print("== %-18s rows old %d new %d | caption identical: %s | footnotes identical: %s" % (la, len(ra), len(rb), ca == cb, na == nb))
        if len(ra) != len(rb):
            differ += 1; print("   ROW COUNT DIFFERS"); continue
        for (sa, x, va), (sb, y, vb) in zip(ra, rb):
            va2 = [v for v in va if v != ""]; vb2 = [v for v in vb if v != ""]
            total += len(va2)
            if x != y:
                print("   label: %r [section %r] -> %r [section %r]" % (x, sa[:45], y, sb[:45]))
            if va2 != vb2:
                differ += 1
                print("   VALUES DIFFER in row %r\n      old %s\n      new %s" % (y, va2, vb2))
o = json.loads(old("tables_sources.json"))["sources"]; w = json.loads(new("tables_sources.json"))["sources"]
key = lambda s: [(u["table"], u["id"], u["file"]) for u in s]
print("value cells compared: %d; rows that differ: %d" % (total, differ))
print("tables_sources.json: reads old %d new %d; (table, id, file) sequence identical: %s" % (len(o), len(w), key(o) == key(w)))
