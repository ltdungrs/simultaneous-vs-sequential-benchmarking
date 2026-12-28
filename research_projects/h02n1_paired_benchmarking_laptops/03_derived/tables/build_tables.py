"""build_tables.py - the LaTeX tables of the H02N1 paper, written from the result files by id.

Reads 03_derived/metrics.json (main series), 03_derived/metrics_replication.json (replication series) and 03_derived/metrics_posthoc.json (numbers
computed after the results were seen: per-session counts and calendar spans) and nothing else of the results; it computes no estimate. The only
arithmetic is formatting: x100 for a proportion shown as a percentage, exp() of rep_D and its bounds (the ratio rho_rep / rho_main), the smallest of the
omit-one-session values, and counts of such values below a threshold. Machine facts of tab_01 are read as text from the raw state folder
(raw/state_mac_*/cmd_outputs.txt); design constants come from h02n1_lib.py and rep_session.py; the refused-start reasons come from the committed
ledger copy of the replication series. Nothing is typed in.

Body tables (the plan in 04_manuscript/FLOAT_PLAN.md; five floats, with the three figures eight):
  tab_01_design_machine.tex      tab:design        design and machine, both series
  tab_02_sessions_triples.tex    tab:sessions      sessions, comparisons, machine-state labels, user-present A/A by session, calendar span
  tab_03_results.tex             tab:results       confirmatory rho, rho by machine state (exploratory), other ratios, sensitivity, false alarms
  tab_04_replication.tex         tab:replication   replication against the main series, D, blocks
  tab_05_per_workload.tex        tab:workload      per workload, both series
Online appendix (one file, seven tables):
  appendix_online_tables.tex     tab:s1 false alarms (RMIT, DUET), coverage and detection; tab:s2 bias, smallest detectable slowdown, time, rank correlation;
                                 tab:s3 injected-pair bias of SEQ and RMIT per workload; tab:s4 per-session data description and calendar span (X1, X2);
                                 tab:s5 the exploratory diagnostics X3 and X4; tab:s6 ratios of two medians of |e| (X5, X5b, exploratory); tab:s7 the medians
and tables_sources.json (for every cell that came from a result file: the id and the file). The two series are never pooled: each table has a column
or a block of its own for each series. A missing id (in any of the three files) stops the script (exit 2) after printing every missing id; it is
never replaced by a typed value. Every entry of metrics_posthoc.json (X1 to X5b) enters a table (tab:s4 to tab:s7), except the control bounds of X5/X5b (equal to the locked intervals of rho by construction), the
numbers of comparisons of the omit-one runs and the counts of empty groups. "Enters" means: printed as such, or (the 72 values of the omit-one runs of analysis S4) read to print the
smallest ratio, the smallest lower bound and a count. The script checks, before it writes anything, that no other entry is left out, and reports both numbers.

Run (from the repository root, plain python 3, no packages needed):
    python3 research_projects/h02n1_paired_benchmarking_laptops/03_derived/tables/build_tables.py
Test-only flags: --metrics, --metrics-rep, --metrics-posthoc, --raw-state DIR, --ledger-rep FILE, --out DIR.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DERIVED = os.path.dirname(HERE)
TOPIC = os.path.dirname(DERIVED)
sys.path.insert(0, os.path.join(TOPIC, "02_experiments", "scripts"))
sys.path.insert(0, os.path.join(TOPIC, "02_experiments", "replication"))
import h02n1_lib as L  # noqa: E402  (constants of the design only)
import rep_session as RS  # noqa: E402  (SERIES_SESSIONS only)

USAGE = ("CÓ NGƯỜI", "NỀN BẬN", "YÊN", "KHÔNG RÕ")
USAGE_EN = {"YÊN": "quiet", "CÓ NGƯỜI": "user present", "NỀN BẬN": "background busy", "KHÔNG RÕ": "unclear"}
LAYOUTS = ("SEQ", "RMIT", "DUET")
WORKLOADS = L.WORKLOADS
WORKLOAD_TEX = {w: r"\texttt{%s}" % w.replace("_", r"\_\allowbreak ") for w in WORKLOADS}
KAPPA_EN = {"triệt": "suppressed", "giành nhau": "contending", "không thấy bằng chứng triệt": "no evidence of suppression"}
OUTCOME_EN = {"KHÔNG ĐỦ ĐỂ SO": "too few data", "LỆCH": "differs", "KHỚP trong phạm vi 2 lần": "agrees within a factor of 2", "CHƯA RÕ": "unclear"}
LABEL_CODES = ("ADV", "EQ", "REV", "INC", "KHÔNG ĐỦ DỮ LIỆU")
BLOCKS = ((1, 101, 106), (2, 107, 112), (3, 113, 118))
MINUS = "$-$"
TAG_MAIN, TAG_REP, TAG_POST = "metrics.json", "metrics_replication.json", "metrics_posthoc.json"
# Column widths in cm. The text block of the venue template is 372 TeX pt (13.07 cm) wide; one column gap is 2 x 3 pt = 0.21 cm.
W_HEAD = "12.4cm"                         # width of a section line


def uid(u):
    return u.replace(" ", "_")


def P(width):
    """a left-aligned paragraph column (needs \\usepackage{array} next to booktabs)"""
    return r">{\raggedright\arraybackslash}p{%s}" % width


class Metrics:
    """The result files by id. Every read is recorded; a missing id is recorded and gives None, and the script stops after the build."""

    def __init__(self, paths):
        self.files, self.entries = {}, {}
        for tag, path in paths.items():
            with open(path, "rb") as f:
                doc = json.loads(f.read().decode("utf-8"))
            self.files[tag] = doc
            self.entries[tag] = {e["id"]: e for e in doc["metrics"]}
        self.used, self.missing = [], []
        self.summary_reads = set()                 # (id, file) read to find a smallest value or a count over a set of runs
        self.summary_printed = set()               # of those, the ones whose own value is printed (the smallest)
        self.table = self.cell = "?"

    def where(self, table, cell):
        self.table, self.cell = table, cell

    def entry(self, i, tag):
        e = self.entries[tag].get(i)
        if e is None:
            self.missing.append((self.table, self.cell, i, tag))
            return None
        self.used.append({"table": self.table, "cell": self.cell, "id": i, "file": tag})
        return e

    def v(self, i, tag, summary=False):
        e = self.entry(i, tag)
        if summary and e is not None:
            self.summary_reads.add((i, tag))
        return None if e is None else e["value"]


def tag_of(ser):
    return TAG_MAIN if ser == "mac" else TAG_REP


# ---------------------------------------------------------------------------------------------------- number formatting
def tex_num(s):
    return s.replace("-", MINUS) if s.startswith("-") else s


def fx(x, nd):
    if x is None:
        return None
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        raise ValueError("non-finite value in a result file")
    return tex_num(("%." + str(nd) + "f") % x)


def pct(x, nd):
    return None if x is None else fx(100.0 * x, nd)


def interval(lo, hi, nd):
    if lo is None or hi is None:
        return None
    return "[%s, %s]" % (fx(lo, nd), fx(hi, nd))


def cell(*parts):
    """Join the formatted parts; any None part (a missing or null value) gives the cell 'n/a'."""
    if any(p is None for p in parts):
        return "n/a"
    return " ".join(parts)


def nz(x):
    """text of a value that may be missing"""
    return "n/a" if x is None else str(x)


def di(x):
    """an integer that may be missing"""
    return "n/a" if x is None else "%d" % x


def esc(s):
    return s.replace("_", r"\_").replace("%", r"\%").replace("&", r"\&")


def close(a, b):
    return a is not None and b is not None and abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


class Table:
    def __init__(self, name, label, caption, colspec, header, M, width=None):
        self.name, self.label, self.caption, self.colspec, self.header = name, label, caption, colspec, header
        self.rows, self.notes, self.M = [], [], M
        self.extra = []                      # further tabulars inside the same float: (colspec, header, rows)
        self.par_end = False                 # close the footnote paragraph before the font group ends (keeps the line spacing of the footnote size)
        self.head_raw = None                 # optional raw header lines (two-row headers) used instead of the one-row header
        self.head_width = W_HEAD             # width of a section line
        self.span_width = "9.3cm"            # width of a text that spans all columns but the label

    def section(self, text):
        head = r"\multicolumn{%d}{@{}p{%s}@{}}{\textit{%s}}\\" % (len(self.header), self.head_width, text)
        self.rows.append(head if not self.rows else r"\midrule" + "\n" + head)

    def row(self, *cells):
        assert len(cells) == len(self.header), (self.name, cells)
        self.rows.append(" & ".join(nz(c) for c in cells) + r"\\")

    def text_row(self, text):
        self.rows.append(r"\multicolumn{%d}{@{}p{%s}@{}}{%s}\\" % (len(self.header), W_HEAD, text))

    def row_span(self, label, text):
        """a label and one text that spans the other columns"""
        self.rows.append(r"%s & \multicolumn{%d}{@{}>{\raggedright\arraybackslash}p{%s}@{}}{%s}\\" % (nz(label), len(self.header) - 1, self.span_width, nz(text)))

    def subheader(self, *cells):
        """a second header row inside the table, for a part whose columns hold other quantities than the top header names; (n, text) is one name over n columns"""
        assert sum(c[0] if isinstance(c, tuple) else 1 for c in cells) == len(self.header), (self.name, cells)
        out = [r"\multicolumn{%d}{l@{}}{\textbf{%s}}" % c if isinstance(c, tuple) else (r"\textbf{%s}" % c if c else "") for c in cells]
        self.rows.append(" & ".join(out) + r"\\")
        self.rows.append(r"\midrule")

    def add_block(self, colspec, header):
        rows = []
        self.extra.append((colspec, header, rows))
        return rows

    def note(self, text):
        """Registers a footnote and returns the superscript marker to put next to the thing it explains."""
        self.notes.append(text)
        return r"\textsuperscript{%s}" % "abcdefghijklmnopqrstuvwxyz"[len(self.notes) - 1]

    def tex(self):
        out = [r"\begin{table*}[t]", r"\centering\small\setlength{\tabcolsep}{3pt}", r"\caption{%s}\label{%s}" % (self.caption, self.label),
               r"\begin{tabular}{%s}" % self.colspec, r"\toprule"]
        out += self.head_raw if self.head_raw else [" & ".join(r"\textbf{%s}" % h for h in self.header) + r"\\"]
        out += [r"\midrule"]
        out += self.rows
        out += [r"\bottomrule", r"\end{tabular}"]
        for colspec, header, rows in self.extra:
            out += [r"\par\medskip", r"\begin{tabular}{%s}" % colspec, r"\toprule", " & ".join(r"\textbf{%s}" % h for h in header) + r"\\", r"\midrule"] + rows + [r"\bottomrule", r"\end{tabular}"]
        if self.notes:
            body = r" \quad ".join(r"\textsuperscript{%s}\,%s" % ("abcdefghijklmnopqrstuvwxyz"[i], n) for i, n in enumerate(self.notes))
            if self.par_end:                 # tables S6 and S7: a left-aligned footnote-size paragraph that is closed inside its own environment
                out.append(r"\par\smallskip")
                out.append(r"\begin{flushleft}\footnotesize " + body + r"\end{flushleft}")
            else:
                out.append(r"\par\smallskip")
                out.append(r"{\footnotesize\raggedright " + body + "}")
        out.append(r"\end{table*}")
        return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------------------------------- facts read from files
def machine_facts(raw_state_dir):
    with open(os.path.join(raw_state_dir, "cmd_outputs.txt"), "rb") as f:
        text = f.read().decode("utf-8")
    blocks = {}
    for m in re.finditer(r"^\$ (.+?)\n\[exit (\d+)\]\n(.*?)(?=\n\$ |\Z)", text, re.S | re.M):
        blocks[m.group(1)] = (int(m.group(2)), m.group(3).strip("\n"))

    def one(cmd):
        rc, out = blocks[cmd]
        if rc != 0:
            raise ValueError("state command failed: " + cmd)
        return out.strip()
    sw = dict(re.findall(r"^(\w+):\s+(.*)$", one("sw_vers"), re.M))
    with open(os.path.join(raw_state_dir, "state.json"), "rb") as f:
        st = json.loads(f.read().decode("utf-8"))
    return {"brand": one("sysctl -n machdep.cpu.brand_string"), "ncpu": int(one("sysctl -n hw.ncpu")),
            "perf": int(one("sysctl -n hw.perflevel0.physicalcpu")), "eff": int(one("sysctl -n hw.perflevel1.physicalcpu")),
            "mem_gib": int(one("sysctl -n hw.memsize")) / 2.0 ** 30, "os": sw["ProductVersion"], "build": sw["BuildVersion"],
            "python": st["fields"]["python_version"], "power": st["fields"]["power_source"], "lowpower": st["fields"]["lowpowermode"],
            "state_folder": os.path.basename(raw_state_dir.rstrip("/"))}


def refused_reasons(ledger_path):
    """(number of REFUSED lines, number of them whose reason starts with 'R12:') in the committed ledger copy of the replication series."""
    n = n12 = 0
    with open(ledger_path, "rb") as f:
        for ln in f.read().decode("utf-8").split("\n"):
            if ln.strip():
                r = json.loads(ln)
                if r.get("event") == "REFUSED":
                    n += 1
                    n12 += 1 if str(r.get("reason", "")).startswith("R12:") else 0
    return n, n12


# ---------------------------------------------------------------------------------------------------- body tables
def tab_design(M, facts):
    t = Table("tab_01_design_machine", "tab:design", "Design and machine, both series. One Apple M3 Pro Mac; five workloads, three layouts (SEQ, RMIT, DUET), "
              "A/A and injected-5\\% comparisons. Facts are read from the raw state folder and the locked constants.",
              "@{}%s%s@{}" % (P("5.3cm"), P("7.5cm")), ("Item", "Value"), M)
    M.where("tab_01", "machine")
    mk = t.note("Machine rows are the text of the commands recorded before the first session.")
    t.section("Machine%s" % mk)
    t.row("Processor", esc(facts["brand"]))
    t.row("Logical CPUs", "%d (%d performance, %d efficiency)" % (facts["ncpu"], facts["perf"], facts["eff"]))
    t.row("Memory", "%s GiB" % fx(facts["mem_gib"], 0))
    t.row("Operating system", "macOS %s (build %s)" % (facts["os"], facts["build"]))
    t.row("Python", facts["python"])
    t.row("Power at the state check", "%s; low-power mode %s" % ("AC" if facts["power"] == "AC" else esc(facts["power"]), esc(facts["lowpower"])))
    M.where("tab_01", "state_class")
    d = {s: (M.v("state_class_DEFAULT_%s" % s, tag_of(s)), M.v("n_sessions_started_%s" % s, tag_of(s)), M.v("state_n_changed_sessions_%s" % s, tag_of(s))) for s in ("mac", "rep")}
    ok = all(x is not None for v in d.values() for x in v)
    t.row("Sessions in the default machine state", "n/a" if not ok else "%d of %d (main series); %d of %d (replication)" % (d["mac"][0], d["mac"][1], d["rep"][0], d["rep"][1]))
    t.row("Sessions whose state changed", "n/a" if not ok else "%d (main series); %d (replication)" % (d["mac"][2], d["rep"][2]))
    t.section("Design constants (from the locked scripts)")
    t.row("Workloads", ", ".join(WORKLOAD_TEX[w] for w in WORKLOADS))
    t.row("Layouts", "SEQ: ten runs of one side, then ten of the other, the side that runs first chosen at random; RMIT: randomised interleaving; DUET: both sides at once")
    t.row("Runs per side in one comparison", "%d" % L.R_TRIALS)
    t.row("Comparisons per session", "%d (5 workloads $\\times$ (2 A/A + 1 injected))" % L.TRIPLES_PER_SESSION)
    t.row("Injected slowdown of side B", "%s\\%%" % fx(100.0 * (L.INJECT_NUM / L.INJECT_DEN - 1.0), 0))
    t.row("DUET start skew limit", "%d ms; at most %d extra pairs" % (L.SKEW_LIMIT_NS // 1_000_000, L.DUET_EXTRA_PAIRS))
    t.row("Main series stop rule", "%d complete sessions" % L.TARGET_COMPLETE)
    M.where("tab_01", "bootstrap")
    bm, br = M.files[TAG_MAIN]["bootstrap"], M.files[TAG_REP]["bootstrap"]
    if (br["B"], br["seed_main"]) != (bm["B"], bm["seed"]):      # the row states one B and one within-series seed for both series
        raise ValueError("the two result files disagree on B or on the seed of the main series")
    t.row("Bootstrap", "B = %d. Intervals within one series, main or replication: seed %d. Comparisons of the two series ($D$, $D$ by medians, "
          "MAE ratios replication / main): seed %d for the main series, %d for the replication, replicate $i$ paired with $i$"
          % (bm["B"], bm["seed"], br["seed_main"], br["seed_rep"]))
    M.used.append({"table": "tab_01", "cell": "bootstrap", "id": "bootstrap.B/seed", "file": TAG_MAIN})
    M.used.append({"table": "tab_01", "cell": "bootstrap", "id": "bootstrap.seed_main", "file": TAG_REP})
    M.used.append({"table": "tab_01", "cell": "bootstrap", "id": "bootstrap.seed_rep", "file": TAG_REP})
    return t


def per_session(M, ser, what):
    ks = range(1, 7) if ser == "mac" else range(101, 119)
    out = []
    for k in ks:
        key = ("%02d" % k) if ser == "mac" else ("%d" % k)
        out.append(M.v("x1_%s_session_%s_%s" % (what, key, ser), TAG_POST))
    return out


def tab_sessions(M, ledger_rep):
    t = Table("tab_02_sessions_triples", "tab:sessions", "Sessions, comparisons and machine-state labels, per series. A triple is one comparison made by all three layouts; none was dropped.",
              "@{}%srr@{}" % P("6.3cm"), ("Item", "Main series", "Replication"), M)

    def both(label, base, nd=None):
        M.where("tab_02", label)
        vals = []
        for ser in ("mac", "rep"):
            v = M.v("%s_%s" % (base, ser), tag_of(ser))
            vals.append("n/a" if v is None else ("%d" % v if nd is None else fx(v, nd)))
        t.row(label, *vals)

    def each_zero(label, bases):
        """one line 'values in each' when every value is zero, else the values slash-separated"""
        M.where("tab_02", label)
        cells = []
        for ser in ("mac", "rep"):
            vs = [M.v("%s_%s" % (b, ser), tag_of(ser)) for b in bases]
            cells.append("n/a" if any(v is None for v in vs) else ("0 in each" if all(v == 0 for v in vs) else " / ".join("%d" % v for v in vs)))
        t.row(label, *cells)

    t.section("Sessions")
    M.where("tab_02", "planned")
    t.row("Planned", "%d complete" % L.TARGET_COMPLETE, "%d" % RS.SERIES_SESSIONS)
    both("Started", "n_sessions_started")
    both("Complete", "n_sessions_complete")
    each_zero("Partial; integrity-void; refused on a method rule; truncated log lines", ("n_sessions_partial", "n_sessions_integrity_void", "n_refused_method", "n_truncated_lines"))
    M.where("tab_02", "refused")
    nref, n12 = ledger_rep
    r = [M.v("n_refused_precondition_%s" % s, tag_of(s)) for s in ("mac", "rep")]
    mk = t.note("%s of the %s refused starts of the replication have the same reason: fewer than 60 minutes since the last main session ended (ledger copy of the replication series)." % (
        "All" if n12 == nref else "%d" % n12, nref))
    if r[1] is not None and r[1] != nref:
        raise ValueError("n_refused_precondition_rep (%s) differs from the REFUSED lines of the ledger copy (%d)" % (r[1], nref))
    t.row("Start refused before measuring%s" % mk, *["n/a" if x is None else "%d" % x for x in r])
    both("Machine hours of the sessions", "hours_sessions", 2)
    M.where("tab_02", "span")
    sp = [M.v("x2_calendar_span_hours_%s" % s, TAG_POST) for s in ("mac", "rep")]
    mkc = t.note("Calendar span and the user-present counts per session are a data description computed after the results were seen (online appendix, Table S4).")
    t.row("Calendar span, first start to last end (h)%s" % mkc, *["n/a" if x is None else fx(x, 1) for x in sp])
    t.section("Comparisons (triples)")
    both("Run", "n_triples_run")
    both("Valid", "n_triples_valid")
    both("Valid A/A", "n_aa_valid")
    both("Valid injected-5\\%", "n_inj_valid")
    each_zero("Voided by a validity rule (each of six rules)", ["n_void_v%d" % i for i in (1, 2, 3, 4, 5, 7)])
    both("DUET pairs started late (skewed)", "n_duet_skewed_pairs")
    both("DUET pairs replaced", "n_duet_replaced_pairs")
    mkl = t.note("User present: the shortest time since the last keyboard or pointer input over four readings is under %d s. Background busy: otherwise, if the median CPU use of all other "
                 "processes is at least %d\\%% of one core. Quiet: otherwise. Unclear: a reading is missing and could change the label. Work done by software agents is not seen by the "
                 "first label, only in the total load." % (L.IDLE_PRESENT_S, int(L.BUSY_OTHER_CPU)))
    t.section("Machine state during the comparison%s (cells: triples; valid A/A; DUET pairs replaced)" % mkl)
    for u in ("YÊN", "CÓ NGƯỜI", "NỀN BẬN", "KHÔNG RÕ"):
        M.where("tab_02", u)
        cells = []
        for ser in ("mac", "rep"):
            vs = [M.v("%s_usage_%s_%s" % (b, uid(u), ser), tag_of(ser)) for b in ("n_triples", "n_aa", "n_duet_replaced_pairs")]
            cells.append("n/a" if any(v is None for v in vs) else "%d; %d; %d" % tuple(vs))
        t.row(USAGE_EN[u], *cells)
    M.where("tab_02", "x1")
    cells = []
    for ser in ("mac", "rep"):
        v = per_session(M, ser, "aa_user_present")
        cells.append("n/a" if any(x is None for x in v) else ("0 in each of %d" % len(v) if all(x == 0 for x in v) else ", ".join("%d" % x for x in v)))
    t.row("User-present A/A by session%s" % mkc, *cells)
    t.section("Sensitivity coverage")
    both("S2: A/A triples (first 10 DUET pairs, any skew)", "s2_n_aa")
    both("S2: A/A triples that the rule on late DUET starts (sides more than %d ms apart) would void" % (L.SKEW_LIMIT_NS // 1_000_000), "s2_n_v3_voided")
    both("S3: A/A triples (sessions without a state change)", "s3_n_aa")
    return t


def usage_cell(M, ser, u):
    tag = tag_of(ser)
    n = M.v("n_aa_usage_%s_%s" % (uid(u), ser), tag)
    r = M.v("rho_usage_%s_%s" % (uid(u), ser), tag)
    if n is None:
        return "n/a"
    if n == 0:
        return "n = 0"
    if r is None:
        return ("not computed, n = %d" % n) if n < L.CLASS_MIN_AA else "n/a, n = %d" % n
    lo, hi = M.v("rho_usage_%s_d95_lo_%s" % (uid(u), ser), tag), M.v("rho_usage_%s_d95_hi_%s" % (uid(u), ser), tag)
    return cell(fx(r, 2), interval(lo, hi, 2)) + ", n = %d" % n


def rho_cell(M, ser, base, nd=2, ivl="d95"):
    tag = tag_of(ser)
    return cell(fx(M.v("%s_%s" % (base, ser), tag), nd), interval(M.v("%s_%s_lo_%s" % (base, ivl, ser), tag), M.v("%s_%s_hi_%s" % (base, ivl, ser), tag), nd))


def prop_cell(M, ser, base, nd=3):
    tag = tag_of(ser)
    e = M.entry("%s_%s" % (base, ser), tag)
    lo, hi = M.v("%s_%s_wilson_lo" % (base, ser), tag), M.v("%s_%s_wilson_hi" % (base, ser), tag)
    if e is None:
        return "n/a"
    kn = "(%d/%d)" % (e["numerator"], e["denominator"]) if e.get("numerator") is not None and e.get("denominator") else ""
    return cell(fx(e["value"], nd), interval(lo, hi, nd), kn)


def s4_pieces(M, ser):
    tag = tag_of(ser)
    ks = range(1, 7) if ser == "mac" else range(101, 119)
    key = (lambda k: "%02d" % k) if ser == "mac" else (lambda k: "%d" % k)
    return [(k, M.v("s4_rho_without_session_%s_%s" % (key(k), ser), tag), M.v("s4_rho_without_session_%s_adv_lo_%s" % (key(k), ser), tag),
             M.v("s4_label_without_session_%s_%s" % (key(k), ser), tag)) for k in ks]


def tab_results(M):
    t = Table("tab_03_results", "tab:results", "Results per series, A/A comparisons unless stated. $\\rho$ is the mean absolute A/A error (MAE) of SEQ divided by that of DUET. "
              "Only $\\rho$ SEQ/DUET of the main series is confirmatory; every other cell is exploratory. Intervals are 95\\% nominal bootstrap intervals unless a level is given.",
              "@{}%s%s%s@{}" % (P("4.3cm"), P("3.95cm"), P("4.35cm")), ("Quantity", "Main series", "Replication"), M)
    t.head_width = "13.0cm"

    def both(label, fn):
        M.where("tab_03", label)
        t.row(label, fn("mac"), fn("rep"))

    t.section("Confirmatory for the main series; the same quantity in the replication")
    both("Valid A/A comparisons", lambda s: "n/a" if M.v("n_aa_valid_%s" % s, tag_of(s)) is None else "%d" % M.v("n_aa_valid_%s" % s, tag_of(s)))
    for lay in LAYOUTS:
        both("MAE, %s (ln units)" % lay, lambda s, lay=lay: fx(M.v("mae_%s_%s" % (lay.lower(), s), tag_of(s)), 5))

    def rho_lab(s):
        v, lab = M.v("rho_seq_duet_%s" % s, tag_of(s)), M.v("label_%s" % s, tag_of(s))
        if lab not in LABEL_CODES:
            raise ValueError("unknown label code %r" % (lab,))
        return cell(fx(v, 2), "(%s)" % nz(lab))
    both("$\\rho$ SEQ/DUET (label)", rho_lab)
    both("\\quad 97.5\\% interval (ADV test)", lambda s: interval(M.v("rho_seq_duet_adv_lo_%s" % s, tag_of(s)), M.v("rho_seq_duet_adv_hi_%s" % s, tag_of(s)), 2) or "n/a")
    both("\\quad 94\\% interval (EQ test)", lambda s: interval(M.v("rho_seq_duet_eq_lo_%s" % s, tag_of(s)), M.v("rho_seq_duet_eq_hi_%s" % s, tag_of(s)), 2) or "n/a")
    up = per_session(M, "mac", "aa_user_present")
    n_up = M.v("n_aa_usage_CÓ_NGƯỜI_mac", TAG_MAIN)
    if None not in up and n_up is not None and sum(up) != n_up:
        raise ValueError("user-present A/A comparisons by session (%d) do not add up to n_aa_usage_CÓ_NGƯỜI_mac (%d)" % (sum(up), n_up))
    ids = ["%d" % (k + 1) for k, x in enumerate(up) if x] if None not in up else ["n/a"]
    where = " and ".join(ids) if len(ids) <= 2 else ", ".join(ids[:-1]) + " and " + ids[-1]
    mk = t.note("Groups with fewer than %d valid A/A comparisons are not estimated (only n is shown). The machine-state label is not a cause: the user-present A/A comparisons of the main "
                "series are all in sessions %s; %s." % (L.CLASS_MIN_AA, where, "the replication has none" if per_session(M, "rep", "aa_user_present") == [0] * RS.SERIES_SESSIONS else "see the replication counts in the sessions table"))
    t.section("Exploratory: $\\rho$ SEQ/DUET by machine state during the comparison, 95\\%% nominal interval%s" % mk)
    for u in ("CÓ NGƯỜI", "NỀN BẬN", "YÊN"):
        both(USAGE_EN[u], lambda s, u=u: usage_cell(M, s, u))
    # S1 / S2 / S3: read and compared here; printed as notes or merged rows
    s1_a = all(close(M.v("s1_rho_rmitpaired_duet%s_%s" % (suf, s), tag_of(s)), M.v("rho_rmit_duet%s_%s" % (suf, s), tag_of(s))) for s in ("mac", "rep") for suf in ("", "_d95_lo", "_d95_hi"))
    s1_b = all(close(M.v("s1_rho_seq_rmitpaired%s_%s" % (suf, s), tag_of(s)), M.v("rho_seq_rmit%s_%s" % (suf, s), tag_of(s))) for s in ("mac", "rep") for suf in ("", "_d95_lo", "_d95_hi"))
    if not (s1_a and s1_b):
        raise ValueError("S1 differs from the two RMIT ratios: it needs rows of its own (FLOAT_PLAN section 1.2)")
    mk1 = t.note("S1 analyses RMIT in pairs; it gives the same two ratios by algebra, so it is no further check.")
    t.section("Exploratory: other ratios and shared noise")
    both("$\\rho$ RMIT/DUET%s" % mk1, lambda s: rho_cell(M, s, "rho_rmit_duet"))
    both("$\\rho$ SEQ/RMIT%s" % mk1, lambda s: rho_cell(M, s, "rho_seq_rmit"))
    labs = {}
    for lay in ("duet", "rmit"):
        for s_ in ("mac", "rep"):
            v = M.v("kappa_%s_label_%s" % (lay, s_), tag_of(s_))
            if v not in KAPPA_EN:
                raise ValueError("unknown kappa label %r" % (v,))
            labs[(lay, s_)] = KAPPA_EN[v]
    mkk = t.note("$\\kappa$ below 1 means shared noise is suppressed. Descriptive label (its error rate was not simulated), main series then replication: DUET %s, %s; RMIT %s, %s." % (
        labs[("duet", "mac")], labs[("duet", "rep")], labs[("rmit", "mac")], labs[("rmit", "rep")]))
    for lay in ("duet", "rmit"):
        both("$\\kappa$, %s%s" % (lay.upper(), mkk), lambda s, lay=lay: rho_cell(M, s, "kappa_%s" % lay))
    t.section("Exploratory: sensitivity, analyses fixed in advance")
    same23 = all(close(M.v("s2_rho_seq_duet%s_%s" % (suf, s), tag_of(s)), M.v("rho_seq_duet%s_%s" % (suf, s), tag_of(s))) and close(M.v("s3_rho_seq_duet%s_%s" % (suf, s), tag_of(s)), M.v("rho_seq_duet%s_%s" % (suf, s), tag_of(s)))
                 for s in ("mac", "rep") for suf in ("_d95_lo", "_d95_hi", "")) and all(M.v("s3_label_%s" % s, tag_of(s)) == M.v("label_%s" % s, tag_of(s)) for s in ("mac", "rep"))
    if same23:
        mk23 = t.note("Nothing was filtered, so S2 and S3 both equal the main estimate; the S3 label is the label of the series.")
        both("S2, S3: $\\rho$ SEQ/DUET%s" % mk23, lambda s: rho_cell(M, s, "s2_rho_seq_duet"))
    else:
        both("S2: first 10 DUET pairs, any skew", lambda s: rho_cell(M, s, "s2_rho_seq_duet"))
        both("S3: without sessions with a state change", lambda s: cell(rho_cell(M, s, "s3_rho_seq_duet"), "(%s)" % nz(M.v("s3_label_%s" % s, tag_of(s)))))

    def s4_min(s, col):
        v = s4_pieces(M, s)
        if any(x[col] is None for x in v):
            return "n/a"
        m = min(v, key=lambda x: x[col])
        return "%s (session %d)" % (fx(m[col], 2), m[0])

    def s4_lab(s):
        v = s4_pieces(M, s)
        if any(x[2] is None or x[3] is None for x in v):
            return "n/a"
        adv = sum(1 for x in v if x[3] == "ADV")
        below = sum(1 for x in v if x[2] < L.SESOI)
        return "%d of %d; below %g in %d of %d" % (adv, len(v), L.SESOI, below, len(v))
    mk4 = t.note("S4 omits one session at a time; every omit-one value is drawn in Fig.~\\ref{fig:rho}, part c.")
    both("S4: smallest $\\rho$ when one session is omitted%s" % mk4, lambda s: s4_min(s, 1))
    both("S4: smallest 97.5\\% lower bound (session omitted)", lambda s: s4_min(s, 2))
    both("S4: runs labelled ADV; runs with lower bound below %g" % L.SESOI, s4_lab)
    both("S5: $\\rho$ with RMSE in place of~MAE", lambda s: rho_cell(M, s, "s5_rho_rmse_seq_duet"))
    both("S6: $\\rho$ with A/A and injected errors together", lambda s: rho_cell(M, s, "s6_rho_seq_duet"))
    t.section("Exploratory: false alarms of the 95\\% interval on A/A comparisons (Wilson 95\\%)")
    mkf = t.note("RMIT and DUET: Table S1 of the online appendix.")
    both("False-alarm rate, SEQ%s" % mkf, lambda s: prop_cell(M, s, "fpr_seq"))
    return t


def tab_replication(M):
    t = Table("tab_04_replication", "tab:replication", "Replication series against the main series, same machine. D = ln $\\rho_{\\mathrm{rep}}$ $-$ ln $\\rho_{\\mathrm{main}}$; "
              "the series are compared, not pooled.", "@{}" + P("4.34cm") + "r" + P("1.46cm") + P("2.4cm") + P("3.25cm") + "@{}",
              ("Series or block", "A/A", "$\\rho$", "97.5\\% interval", "94\\% interval (label)"), M)
    t.span_width = "8.4cm"
    tag = TAG_REP
    plan, comp, part, void = (M.v(i, tag) for i in ("rep_n_sessions_rep_started", "n_sessions_complete_rep", "n_sessions_partial_rep", "n_sessions_integrity_void_rep"))
    mk_s = t.note("Sessions of the replication: %d planned, %s started, %s complete, %s partial, %s integrity-void." % tuple(
        ["n/a" if x is None else x for x in (RS.SERIES_SESSIONS, plan, comp, part, void)]))
    M.where("tab_04", "series")
    t.section("Series")
    for name, ser in (("Main series, sessions 1--6", "mac"), ("Replication, sessions 101--118%s" % mk_s, "rep")):
        tg = tag_of(ser)
        n = M.v("n_aa_valid_%s" % ser, tg)
        lab = M.v("label_%s" % ser, tg)
        t.row(name, "n/a" if n is None else "%d" % n, fx(M.v("rho_seq_duet_%s" % ser, tg), 2) or "n/a",
              interval(M.v("rho_seq_duet_adv_lo_%s" % ser, tg), M.v("rho_seq_duet_adv_hi_%s" % ser, tg), 2) or "n/a",
              cell(interval(M.v("rho_seq_duet_eq_lo_%s" % ser, tg), M.v("rho_seq_duet_eq_hi_%s" % ser, tg), 2), "(%s)" % nz(lab)))
    M.where("tab_04", "blocks")
    t.section("Exploratory: replication blocks (six sessions each; the label rule applied to a block)")
    for b, k1, k2 in BLOCKS:
        n, lab = M.v("rep_block_%d_n_aa" % b, tag), M.v("rep_block_%d_label" % b, tag)
        t.row("Block %d, sessions %d--%d" % (b, k1, k2), "n/a" if n is None else "%d" % n, fx(M.v("rep_block_%d_rho" % b, tag), 2) or "n/a",
              interval(M.v("rep_block_%d_rho_adv_lo" % b, tag), M.v("rep_block_%d_rho_adv_hi" % b, tag), 2) or "n/a",
              cell(interval(M.v("rep_block_%d_rho_eq_lo" % b, tag), M.v("rep_block_%d_rho_eq_hi" % b, tag), 2), "(%s)" % nz(lab)))
    M.where("tab_04", "yen")
    ny = [M.v("n_aa_usage_YÊN_%s" % s, tag_of(s)) for s in ("mac", "rep")]
    if M.v("rep_D_yen", tag) is not None:
        raise ValueError("rep_D_yen is not null: the note on quiet comparisons is wrong")
    M.where("tab_04", "D")
    mk_r = t.note("The comparison rule was fixed in the dated addendum, before any estimate was computed. Outcomes: differs (the 97.5\\% interval of D excludes 0, or one series is ADV "
                  "and the other REV); agrees within a factor of 2 (not differs, and the 94\\% interval of D lies inside $\\pm\\ln 2$); unclear; too few data.")
    mk_d = t.note("exp of the stored D and of its bounds.")
    mk_y = t.note("D on quiet comparisons was not computed: there are %s and %s valid quiet A/A comparisons (main series, replication), fewer than %d." % (nz(ny[0]), nz(ny[1]), L.CLASS_MIN_AA))
    t.section("Difference D between the series%s" % mk_r)
    t.subheader("Quantity", "", "Estimate", "97.5\\% interval", "94\\% interval")
    D = M.v("rep_D", tag)
    d975, d94 = (M.v("rep_D_d975_lo", tag), M.v("rep_D_d975_hi", tag)), (M.v("rep_D_d94_lo", tag), M.v("rep_D_d94_hi", tag))
    t.row("D (ln units)", "", fx(D, 3) or "n/a", interval(*d975, 3) or "n/a", interval(*d94, 3) or "n/a")
    ex = lambda x: None if x is None else math.exp(x)
    t.row("$\\rho_{\\mathrm{rep}} / \\rho_{\\mathrm{main}}$ = exp(D)%s" % mk_d, "", fx(ex(D), 2) or "n/a", interval(ex(d975[0]), ex(d975[1]), 2) or "n/a", interval(ex(d94[0]), ex(d94[1]), 2) or "n/a")
    outc, same = M.v("rep_outcome", tag), M.v("rep_same_label", tag)
    if outc not in OUTCOME_EN:
        raise ValueError("unknown outcome %r" % (outc,))
    t.row_span("Outcome of the comparison%s" % mk_y, "%s; same label in both series: %s" % (OUTCOME_EN[outc], "n/a" if same is None else ("yes" if same else "no")))
    M.where("tab_04", "mae_ratio")
    t.section("Exploratory: error of the replication relative to the main series")
    t.subheader("Quantity", "", "Estimate", (2, "95\\% nominal interval"))
    for lay in LAYOUTS:
        t.row("MAE ratio rep / main, %s" % lay, "", fx(M.v("rep_mae_ratio_%s" % lay.lower(), tag), 2) or "n/a",
              interval(M.v("rep_mae_ratio_%s_d95_lo" % lay.lower(), tag), M.v("rep_mae_ratio_%s_d95_hi" % lay.lower(), tag), 2) or "n/a", "")
    return t


def tab_workload(M):
    t = Table("tab_05_per_workload", "tab:workload", "Per workload, both series, one block per series. $\\rho$ SEQ/DUET on the A/A comparisons of one workload (95\\% nominal bootstrap interval) "
              "and the DUET bias on the injected comparisons (95\\% $t$ interval). Exploratory, not tested.",
              "@{}" + P("2.7cm") + "r" + P("3.0cm") + "r" + P("4.3cm") + "@{}",
              ("Workload", "$n_{\\mathrm{A/A}}$\\textsuperscript{a}", "$\\rho$ SEQ/DUET", "$n_{\\mathrm{inj}}$", "DUET bias (ln units)"), M)
    t.note("$n$ counts the valid comparisons of the workload in the series: $n_{\\mathrm{A/A}}$ the A/A comparisons, $n_{\\mathrm{inj}}$ the injected comparisons (the denominator of the bias entry).")
    for ser, name in (("mac", "Main series"), ("rep", "Replication")):
        tag = tag_of(ser)
        t.section(name)
        for w in WORKLOADS:
            M.where("tab_05", "%s %s" % (name, w))
            e, b = M.entry("rho_workload_%s_%s" % (w, ser), tag), M.entry("bias_inj_duet_%s_%s" % (w, ser), tag)
            n, nb = (None if e is None else e.get("n")), (None if b is None else b.get("denominator"))
            bias = cell(fx(M.v("bias_inj_duet_%s_%s" % (w, ser), tag), 4), interval(M.v("bias_inj_t95_lo_duet_%s_%s" % (w, ser), tag), M.v("bias_inj_t95_hi_duet_%s_%s" % (w, ser), tag), 4))
            t.row(WORKLOAD_TEX[w], "n/a" if n is None else "%d" % n, rho_cell(M, ser, "rho_workload_%s" % w), "n/a" if nb is None else "%d" % nb, bias)
    return t


# ---------------------------------------------------------------------------------------------------- online appendix
def app_tables(M):
    cols1 = "@{}%s%s%s@{}" % (P("3.2cm"), P("4.6cm"), P("4.6cm"))
    cols2 = "@{}%s%s%s@{}" % (P("4.5cm"), P("4.05cm"), P("4.05cm"))
    hdr3 = ("Quantity", "Main series", "Replication")
    s1 = Table("tab_s1", "tab:s1", "Online appendix S1. Exploratory: false alarms on A/A comparisons (RMIT and DUET; SEQ is in the results table), coverage of the true value and detection of the injected 5\\% slowdown, per layout (Wilson 95\\% intervals).", cols1, hdr3, M)
    mk = s1.note("Coverage counts A/A and injected comparisons together; detection counts injected comparisons whose 95\\% $t$ interval lies above 0.")
    s1.section("False-alarm rate")
    for lay in ("RMIT", "DUET"):
        M.where("tab_s1", lay)
        s1.row(lay, prop_cell(M, "mac", "fpr_%s" % lay.lower()), prop_cell(M, "rep", "fpr_%s" % lay.lower()))
    s1.section("Coverage of the true value%s" % mk)
    for lay in LAYOUTS:
        M.where("tab_s1", lay)
        s1.row(lay, prop_cell(M, "mac", "coverage_%s" % lay.lower()), prop_cell(M, "rep", "coverage_%s" % lay.lower()))
    s1.section("Detection of the 5\\% slowdown")
    for lay in LAYOUTS:
        M.where("tab_s1", lay)
        s1.row(lay, prop_cell(M, "mac", "detect_%s" % lay.lower()), prop_cell(M, "rep", "detect_%s" % lay.lower()))
    s2 = Table("tab_s2", "tab:s2", "Online appendix S2. Exploratory: bias on the injected comparisons, smallest detectable slowdown, time per comparison and rank correlation.", cols2, hdr3, M)
    mkb = s2.note("Mean error of the injected comparisons in ln units, true value ln 1.05; 95\\% $t$ interval.")
    mkm = s2.note("Median and quartiles of exp($t$ SE) $-$ 1 over the valid comparisons.")
    mkw = s2.note("Median and quartiles of the seconds from the first launch to the last result of the comparison.")
    mks = s2.note("Spearman rank correlation of $|e|$ with 1 $-$ (CPU time / wall time) of the comparison; $n$ is the number of A/A comparisons; the last two rows use the CPU share of the side that started first or second.")
    s2.section("Bias%s" % mkb)
    for lay in LAYOUTS:
        M.where("tab_s2", lay)

        def bias(s, lay=lay):
            tg = tag_of(s)
            return cell(fx(M.v("bias_inj_%s_%s" % (lay.lower(), s), tg), 4), interval(M.v("bias_inj_t95_lo_%s_%s" % (lay.lower(), s), tg), M.v("bias_inj_t95_hi_%s_%s" % (lay.lower(), s), tg), 4))
        s2.row(lay, bias("mac"), bias("rep"))
    s2.section("Smallest detectable slowdown%s" % mkm)
    for lay in LAYOUTS:
        M.where("tab_s2", lay)

        def mds(s, lay=lay):
            tg = tag_of(s)
            med, q1, q3 = (M.v("mds_%s_%s_%s" % (lay.lower(), s, k), tg) for k in ("median", "q1", "q3"))
            pc = lambda x: None if x is None else 100.0 * x
            return cell(None if med is None else pct(med, 2) + "\\%", interval(pc(q1), pc(q3), 2))
        s2.row(lay, mds("mac"), mds("rep"))
    s2.section("Wall time of one comparison%s" % mkw)
    for lay in LAYOUTS:
        M.where("tab_s2", lay)

        def wt(s, lay=lay):
            tg = tag_of(s)
            return cell(fx(M.v("walltime_%s_%s_median" % (lay.lower(), s), tg), 1), interval(M.v("walltime_%s_%s_q1" % (lay.lower(), s), tg), M.v("walltime_%s_%s_q3" % (lay.lower(), s), tg), 1)) + " s"
        s2.row(lay, wt("mac"), wt("rep"))
    s2.section("Spearman rank correlation%s" % mks)
    for lay in LAYOUTS:
        M.where("tab_s2", lay)

        def sp(s, lay=lay):
            e = M.entry("spearman_abs_e_idle_%s_%s" % (lay.lower(), s), tag_of(s))
            return "n/a" if e is None else "%s ($n = %s$)" % (nz(fx(e["value"], 2)), di(e["denominator"]))
        s2.row(lay, sp("mac"), sp("rep"))
    for pos in ("first", "second"):
        M.where("tab_s2", pos)

        def sq(s, pos=pos):
            e = M.entry("spearman_abs_e_idle_duet_pos_%s_%s" % (pos, s), tag_of(s))
            return "n/a" if e is None else "%s ($n = %s$)" % (nz(fx(e["value"], 2)), di(e["denominator"]))
        s2.row("DUET, side started %s" % pos, sq("mac"), sq("rep"))
    s3 = Table("tab_s3", "tab:s3", "Online appendix S3. Exploratory: bias of SEQ and RMIT on the injected comparisons, per workload (mean error in ln units, 95\\% $t$ interval). DUET is in the per-workload table of the paper.",
               "@{}" + P("3.0cm") + "r" + P("4.4cm") + P("4.4cm") + "@{}", ("Workload", "$n_{\\mathrm{inj}}$", "SEQ bias", "RMIT bias"), M)
    for ser, name in (("mac", "Main series"), ("rep", "Replication")):
        tag = tag_of(ser)
        s3.section(name)
        for w in WORKLOADS:
            M.where("tab_s3", "%s %s" % (name, w))
            b = M.entry("bias_inj_seq_%s_%s" % (w, ser), tag)
            nb = None if b is None else b.get("denominator")
            cells = []
            for lay in ("seq", "rmit"):
                cells.append(cell(fx(M.v("bias_inj_%s_%s_%s" % (lay, w, ser), tag), 4), interval(M.v("bias_inj_t95_lo_%s_%s_%s" % (lay, w, ser), tag), M.v("bias_inj_t95_hi_%s_%s_%s" % (lay, w, ser), tag), 4)))
            s3.row(WORKLOAD_TEX[w], "n/a" if nb is None else "%d" % nb, *cells)
    s4 = Table("tab_s4", "tab:s4", "Online appendix S4. Data description, computed after the results were seen: local start and end of every session, valid A/A comparisons and those labelled user present, calendar span.",
               "@{}" + P("1.5cm") + P("3.2cm") + P("3.2cm") + "rr@{}", ("Session", "Start (local)\\textsuperscript{a}", "End (local)", "Valid A/A", "User present"), M)
    s4.note("Local time of the measuring Mac, UTC+7. The end is the last checkpoint written by the session.")
    for ser, name in (("mac", "Main series"), ("rep", "Replication")):
        s4.section(name)
        ks = range(1, 7) if ser == "mac" else range(101, 119)
        for k in ks:
            key = ("%02d" % k) if ser == "mac" else ("%d" % k)
            M.where("tab_s4", "%s %d" % (name, k))
            st, en = M.v("x1_start_local_session_%s_%s" % (key, ser), TAG_POST), M.v("x1_end_local_session_%s_%s" % (key, ser), TAG_POST)
            e = M.entry("x1_aa_user_present_session_%s_%s" % (key, ser), TAG_POST)
            fmt = lambda x: "n/a" if x is None else x.replace("T", " ")[:16]
            s4.row("%d" % k, fmt(st), fmt(en), "n/a" if e is None else di(e["denominator"]), "n/a" if e is None else di(e["value"]))
        M.where("tab_s4", name + " span")
        sp = M.v("x2_calendar_span_hours_%s" % ser, TAG_POST)
        s4.text_row("Calendar span of the %s, first start to last end: %s h" % (name.lower(), "n/a" if sp is None else fx(sp, 1)))
    return [s1, s2, s3, s4, app_x34(M)] + app_x5(M)


def app_x34(M):
    """Online appendix S5: X3 and X4, every value, both series, all workloads together and each workload."""
    t = Table("tab_s5", "tab:s5", "Online appendix S5. Exploratory, computed after the results were seen: diagnostics of the DUET layout, every value, both series (main, replication).",
              "@{}" + P("2.6cm") + "rrrrrr@{}", ("Workload", "X3 main", "X3 repl.", "X4a main", "X4a repl.", "X4b main", "X4b repl."), M)
    mkn = t.note("")
    mk3 = t.note("X3: percent by which a run takes longer inside a DUET pair than when it runs alone (valid A/A comparisons; both sides; the ten used pairs against the twenty solo runs of SEQ and RMIT).")
    mk4a = t.note("X4a: bias of DUET in ln units when only the first 20 sub-blocks of both sides are used (valid injected comparisons; the true value is 0 because the work is equal).")
    mk4b = t.note("X4b: percent by which the 21st sub-block of side B runs faster than its first 20 sub-blocks inside a DUET pair (valid injected comparisons).")
    t.head_raw = [r"\textbf{Workload}" + mkn + r" & \multicolumn{2}{c}{\textbf{X3 (\%%)}%s} & \multicolumn{2}{c}{\textbf{X4a (ln)}%s} & \multicolumn{2}{c}{\textbf{X4b (\%%)}%s}\\" % (mk3, mk4a, mk4b),
                  r"& \textbf{main} & \textbf{repl.} & \textbf{main} & \textbf{repl.} & \textbf{main} & \textbf{repl.}\\"]
    nA, nI = {}, {}
    for name in ["all"] + list(WORKLOADS):
        M.where("tab_s5", "x3x4 " + name)
        cells = []
        for base, nd in (("x3_duet_run_slower_than_solo_pct", 2), ("x4a_duet_bias_first20_blocks", 5), ("x4b_block21_faster_pct", 2)):
            for ser in ("mac", "rep"):
                e = M.entry("%s_%s_%s" % (base, name, ser), TAG_POST)
                cells.append("n/a" if e is None else nz(fx(e["value"], nd)))
                if e is not None:
                    (nA if base.startswith("x3") else nI)[(name, ser)] = e.get("n")
        t.row(("All workloads" if name == "all" else WORKLOAD_TEX[name]), *cells)
    t.notes[0] = ("Comparisons behind the cells (main series, replication): X3 %s and %s all workloads, %s and %s per workload; X4 %s and %s all workloads, %s and %s per workload." % (
        di(nA.get(("all", "mac"))), di(nA.get(("all", "rep"))), di(nA.get((WORKLOADS[0], "mac"))), di(nA.get((WORKLOADS[0], "rep"))),
        di(nI.get(("all", "mac"))), di(nI.get(("all", "rep"))), di(nI.get((WORKLOADS[0], "mac"))), di(nI.get((WORKLOADS[0], "rep")))))
    return t


def app_x5(M):
    """Online appendix S6 (ratios of two medians) and S7 (medians of |e|): X5 and X5b, every value, both series, all scopes the protocol locked for rho."""
    M.where("tab_s6", "label")
    lab5 = M.entry("x5_n_all_mac", TAG_POST)
    date_label = nz(None if lab5 is None else lab5.get("label"))
    SERN = {"mac": "main series", "rep": "replication"}
    cols = "@{}" + P("5.2cm") + P("2.9cm") + "r" + P("2.9cm") + "r@{}"
    hdr = ("Quantity", "Main series", "$n$", "Replication", "$n$")
    t = Table("tab_s6", "tab:s6", "Online appendix S6. %s: ratios of two medians of $|e|$ of the valid A/A comparisons (analysis S6 also uses the injected ones), with the ratio of means $\\rho$ below each for comparison." % (esc(date_label).replace("\\_", "_")[:1].upper() + esc(date_label).replace("\\_", "_")[1:]),
              cols, hdr, M)
    # notes in reading order: a definition and controls, b intervals that contain 1, c ratios below 1
    mka = t.note("")
    mkb = t.note("")
    mkc = t.note("")
    t.section("Ratio of two medians (first row of each pair) and the ratio of means $\\rho$ (second row)%s%s%s" % (mka, mkb, mkc))

    def n_of(scope, ser):
        return M.v("x5_n_%s_%s" % (scope, ser), TAG_POST)

    def med_pair(base, scope, ser):
        """(cell, n text) of a ratio of medians"""
        n = n_of(scope, ser)
        if n is None:
            return "n/a", "n/a"
        if scope.startswith("usage_") and n < L.CLASS_MIN_AA:
            return "not computed", "%d" % n
        r = M.entry("%s_%s_%s" % (base, scope, ser), TAG_POST)
        if r is None:
            return "n/a", "%d" % n
        return cell(fx(r["value"], 2), interval(M.v("%s_%s_%s_lo" % (base, scope, ser), TAG_POST), M.v("%s_%s_%s_hi" % (base, scope, ser), TAG_POST), 2)), "%d" % n

    ratio_items, missing_items = [], []

    def collect(lab, base, scope, ser):
        n = M.entries[TAG_POST].get("x5_n_%s_%s" % (scope, ser), {}).get("value")
        if n is None or (scope.startswith("usage_") and n < L.CLASS_MIN_AA):
            return
        g = lambda suf: M.entries[TAG_POST].get("%s_%s_%s%s" % (base, scope, ser, suf), {}).get("value")
        v, lo, hi = g(""), g("_lo"), g("_hi")
        if None in (v, lo, hi):
            missing_items.append("%s (%s)" % (lab, SERN[ser]))
        else:
            ratio_items.append((lab, ser, v, lo, hi))

    def pair_rows(label, base, scope, rho_cells, rho_label="\\quad $\\rho$, ratio of means"):
        M.where("tab_s6", label)
        (a, an), (b, bn) = med_pair(base, scope, "mac"), med_pair(base, scope, "rep")
        t.row(label, a, an, b, bn)
        t.row(rho_label, rho_cells[0], "", rho_cells[1], "")

    na = ("not applicable", "")
    for lab, base, rho in (("SEQ/DUET, all A/A comparisons", "x5_ratio_seq_duet", "rho_seq_duet"), ("RMIT/DUET, all A/A comparisons", "x5_ratio_rmit_duet", "rho_rmit_duet"),
                           ("SEQ/RMIT, all A/A comparisons", "x5_ratio_seq_rmit", "rho_seq_rmit")):
        pair_rows(lab, base, "all", (rho_cell(M, "mac", rho), rho_cell(M, "rep", rho)))
        for ser in ("mac", "rep"):
            collect(lab, base, "all", ser)
    for u in ("CÓ NGƯỜI", "NỀN BẬN", "YÊN"):
        scope = "usage_" + uid(u)
        ucells = [usage_cell(M, ser, u) for ser in ("mac", "rep")]
        ns = [n_of(scope, ser) for ser in ("mac", "rep")]
        if u == "YÊN" and all(n is not None and n < L.CLASS_MIN_AA for n in ns):
            M.where("tab_s6", u)                          # a state that is not estimated in either series: one row, ratio of medians and rho both not computed
            t.row("SEQ/DUET and $\\rho$, %s" % USAGE_EN[u], "not computed", "%d" % ns[0], "not computed", "%d" % ns[1])
            continue
        pair_rows("SEQ/DUET, %s" % USAGE_EN[u], "x5_ratio_seq_duet", scope, [c.split(", n = ")[0] if ", n = " in c else c for c in ucells])
        for ser in ("mac", "rep"):
            collect("SEQ/DUET, %s" % USAGE_EN[u], "x5_ratio_seq_duet", scope, ser)
    for b in (1, 2, 3):
        M.where("tab_s6", "block%d" % b)
        lo97, hi97, rb = (M.v("rep_block_%d_rho_adv_lo" % b, TAG_REP), M.v("rep_block_%d_rho_adv_hi" % b, TAG_REP), M.v("rep_block_%d_rho" % b, TAG_REP))
        cb, nb = med_pair("x5_ratio_seq_duet", "block%d" % b, "rep")
        t.row("SEQ/DUET, block %d (%d--%d)" % (b, 95 + 6 * b, 100 + 6 * b), "not applicable", "", cb, nb)
        t.row("\\quad $\\rho$ (97.5\\% interval)", "not applicable", "", cell(fx(rb, 2), interval(lo97, hi97, 2)), "")
        collect("SEQ/DUET, block %d" % b, "x5_ratio_seq_duet", "block%d" % b, "rep")
    pair_rows("SEQ/DUET, analysis S6", "x5_ratio_seq_duet", "s6", (rho_cell(M, "mac", "s6_rho_seq_duet"), rho_cell(M, "rep", "s6_rho_seq_duet")))
    for ser in ("mac", "rep"):
        collect("SEQ/DUET, analysis S6", "x5_ratio_seq_duet", "s6", ser)
    s4 = {}
    for ser in ("mac", "rep"):
        rows = []
        for k in (range(1, 7) if ser == "mac" else range(101, 119)):
            key = ("%02d" % k) if ser == "mac" else ("%d" % k)
            sc = "s4_omit_%s" % key
            rows.append((k, M.v("x5_ratio_seq_duet_%s_%s" % (sc, ser), TAG_POST, summary=True), M.v("x5_ratio_seq_duet_%s_%s_lo" % (sc, ser), TAG_POST, summary=True), M.v("x5_ratio_seq_duet_%s_%s_hi" % (sc, ser), TAG_POST, summary=True)))
        s4[ser] = rows

    def s4_ids(ser, k, parts):
        key = ("%02d" % k) if ser == "mac" else ("%d" % k)
        for suf in parts:
            M.summary_printed.add(("x5_ratio_seq_duet_s4_omit_%s_%s%s" % (key, ser, suf), TAG_POST))

    def s4_cell(ser, kind):
        rows = s4[ser]
        if any(None in r for r in rows):
            return "n/a"
        if kind == "ratio":
            r = min(rows, key=lambda x: x[1])
            s4_ids(ser, r[0], ("", "_lo", "_hi"))
            return "%s %s (session %d)" % (fx(r[1], 2), interval(r[2], r[3], 2), r[0])
        if kind == "lo":
            r = min(rows, key=lambda x: x[2])
            s4_ids(ser, r[0], ("", "_lo"))
            return "%s (session %d)" % (fx(r[2], 2), r[0])
        return "%d of %d" % (sum(1 for r in rows if r[2] <= 1.0 <= r[3]), len(rows))
    M.where("tab_s6", "S4")
    t.row("S4, smallest ratio of medians", s4_cell("mac", "ratio"), "", s4_cell("rep", "ratio"), "")
    t.row("S4, smallest lower bound", s4_cell("mac", "lo"), "", s4_cell("rep", "lo"), "")
    t.row("S4, runs whose interval contains 1", s4_cell("mac", "one"), "", s4_cell("rep", "one"), "")
    rhos = {}
    for ser in ("mac", "rep"):
        v = s4_pieces(M, ser)
        rhos[ser] = "n/a" if any(x[1] is None for x in v) else "%s (session %d)" % (fx(min(v, key=lambda x: x[1])[1], 2), min(v, key=lambda x: x[1])[0])
    t.row("\\quad $\\rho$, smallest", rhos["mac"], "", rhos["rep"], "")
    for ser in ("mac", "rep"):
        ids = [str(r[0]) for r in s4[ser] if None not in r and r[2] <= 1.0 <= r[3]]
        if ids:
            ratio_items.append(("SEQ/DUET, analysis S4 omitting sessions " + ", ".join(ids), ser, None, None, None))
        for r in s4[ser]:
            if None in r:
                missing_items.append("S4 omit %s (%s)" % (r[0], SERN[ser]))
    s6_ratio_items, s6_missing = ratio_items, missing_items     # the notes of S6 are written after S7 (note c points to S7)
    t.par_end = True

    # ---- S7: medians
    cols7 = "@{}" + P("3.25cm") + P("3.9cm") + "r" + P("3.9cm") + "r@{}"
    t7 = Table("tab_s7", "tab:s7", "Online appendix S7. %s: medians of the absolute error $|e|$ (ln units), SEQ / RMIT / DUET, with the number $n$ of comparisons, and the comparison of the two series by medians." % (esc(date_label).replace("\\_", "_")[:1].upper() + esc(date_label).replace("\\_", "_")[1:]),
               cols7, ("Scope", "Main series", "$n$", "Replication", "$n$"), M)
    t7.span_width = "9.5cm"
    mkd = t7.note("")
    mke = t7.note("")
    t7.section("Median of $|e|$ for SEQ / RMIT / DUET%s%s" % (mkd, mke))
    flags_rev, missing7 = [], []
    med_rows = [("all", "All valid A/A~comparisons"), ("usage_CÓ_NGƯỜI", "User present"), ("usage_NỀN_BẬN", "Background busy")] + [("block%d" % b, "Repl. block %d" % b) for b in (1, 2, 3)] + [("s6", "Analysis S6 (A/A and injected~together)")] + [(w, WORKLOAD_TEX[w]) for w in WORKLOADS]
    for scope, lab in med_rows:
        M.where("tab_s7", scope)
        cells = []
        for ser in ("mac", "rep"):
            if scope.startswith("block") and ser == "mac":
                cells += ["not applicable", ""]
                continue
            n = n_of(scope, ser)
            if n is None:
                cells += ["n/a", "n/a"]
                continue
            if scope.startswith("usage_") and n < L.CLASS_MIN_AA:
                cells += ["not computed", "%d" % n]
                continue
            m3 = [M.v("x5_median_abs_e_%s_%s_%s" % (lay, scope, ser), TAG_POST) for lay in ("seq", "rmit", "duet")]
            if None in m3:
                missing7.append("%s (%s)" % (re.sub(r"\\texttt\{(.*?)\}", r"\1", lab).replace("\\_\\allowbreak ", "\\_"), SERN[ser]))
            cells += ["n/a" if None in m3 else "%s / %s / %s" % (fx(m3[0], 5), fx(m3[1], 5), fx(m3[2], 5)), "%d" % n]
            if None not in m3 and m3[2] >= m3[0]:
                flags_rev.append("%s (%s)" % (re.sub(r"\\texttt\{(.*?)\}", r"\1", lab).replace("\\_\\allowbreak ", "\\_"), SERN[ser]))
        t7.row(lab, *cells)
    miss7 = (" Entries missing and therefore not listed: %s." % "; ".join(missing7)) if missing7 else ""
    t7.notes[0] = "Scopes where the median of DUET is not below the median of SEQ: %s.%s" % ("; ".join(flags_rev) if flags_rev else "none", miss7)
    nw = [M.v("x5_n_%s_%s" % (WORKLOADS[0], ser), TAG_POST) for ser in ("mac", "rep")]
    ss = [M.v("n_sessions_started_%s" % ser, tag_of(ser)) for ser in ("mac", "rep")]
    n_up = M.v("x5_n_usage_CÓ_NGƯỜI_mac", TAG_POST)
    up_sessions = per_session(M, "mac", "aa_user_present")
    if None in nw or None in ss or any(a % b for a, b in zip(nw, ss)) or n_up is None or None in up_sessions:
        t7.notes[1] = "No interval is given per workload."
    else:
        per = [a // b for a, b in zip(nw, ss)]
        kept = n_up - sum(1 for x in up_sessions if x)
        t7.notes[1] = ("No interval is given per workload, in either series (the definition of this analysis). In the main series a workload has %d A/A comparisons in each session, so every bootstrap replicate keeps %d of them "
                       "($n_h-1$ per session), too few for a median. In the replication a replicate keeps %d, about as many as the %d kept for the user-present group of the main series, which does have an interval: "
                       "there the omission follows the definition, not a count." % (per[0], ss[0] * (per[0] - 1), ss[1] * (per[1] - 1), kept))
    # the comparison of the two series by medians (X5c)
    mkdd = t7.note("")
    t7.section("Comparison of the two series by medians: $D = \\ln R_{\\mathrm{rep}} - \\ln R_{\\mathrm{main}}$, $R$ the ratio of the two medians SEQ/DUET of all A/A comparisons of a series%s" % mkdd)
    M.where("tab_s7", "D by medians")
    dm = M.v("x5_D_median_seq_duet", TAG_POST)
    lv = {tg: (M.v("x5_D_median_seq_duet_%s_lo" % tg, TAG_POST), M.v("x5_D_median_seq_duet_%s_hi" % tg, TAG_POST)) for tg in ("d975", "d95", "d94")}
    LV = (("d975", "97.5\\%"), ("d95", "95\\%"), ("d94", "94\\%"))
    t7.row_span("$D$ by medians", "; ".join([nz(fx(dm, 2))] + ["%s interval %s" % (lab, nz(interval(lv[tg][0], lv[tg][1], 2))) for tg, lab in LV]))
    dl = M.v("rep_D", TAG_REP)
    ll = {tg: (M.v("rep_D_%s_lo" % tg, TAG_REP), M.v("rep_D_%s_hi" % tg, TAG_REP)) for tg in ("d975", "d94")}
    t7.row_span("$D$ by $\\rho$ (locked)", "; ".join([nz(fx(dl, 3))] + ["%s~interval~%s" % (lab, nz(interval(ll[tg][0], ll[tg][1], 3)).replace(", ", ",~")) for tg, lab in (LV[0], LV[2])]))
    zero = [lab for tg, lab in LV if None not in lv[tg] and lv[tg][0] <= 0.0 <= lv[tg][1]]
    nonzero = [lab for tg, lab in LV if None not in lv[tg] and not (lv[tg][0] <= 0.0 <= lv[tg][1])]
    t7.notes[2] = ("Exploratory, chosen and computed after the results were seen; intervals from the same draws as the locked $D$ (10000 replicates per series, seeds 20261224 and 20261226, replicate $i$ with replicate $i$). "
                   "Intervals that contain 0: %s; that do not: %s. This comparison does not decide whether the two series differ; the outcome fixed in advance, computed on $\\rho$, is unchanged." % (
                       ", ".join(zero) if zero else "none", ", ".join(nonzero) if nonzero else "none"))
    t7.par_end = True
    def by_series(items):
        """'main series: a; b. Replication: c; d' (the series stay separate in the list)"""
        parts = []
        for ser, title in (("mac", "main series"), ("rep", "replication")):
            xs = [x for sr, x in items if sr == ser]
            if xs:
                parts.append("%s: %s" % (title if not parts else title.capitalize(), "; ".join(xs)))
        return ". ".join(parts) if parts else "none"
    one_txt = by_series([(ser, lab) for lab, ser, v, lo, hi in s6_ratio_items if v is None or (lo <= 1.0 <= hi)])
    below_txt = by_series([(ser, "%s (%s)" % (lab, fx(v, 2))) for lab, ser, v, lo, hi in s6_ratio_items if v is not None and v < 1.0])
    miss = (" Entries missing and therefore not listed: %s." % "; ".join(s6_missing)) if s6_missing else ""
    n_one = sum(1 for r in s4["rep"] if None not in r and r[2] <= 1.0 <= r[3])
    rlo = M.v("x5_ratio_rmit_duet_all_rep_lo", TAG_POST)
    t.notes[0] = ("A ratio of two medians, not a median of ratios; 95\\%% nominal interval: per session $n_h-1$ comparisons drawn with replacement (the same for all layouts), 10000 times, seed 20261224, as for $\\rho$. "
                  "Control: for all A/A comparisons, blocks, analysis S6 and the omit-one runs (S4, the omitted session in brackets) the same draws give the locked interval of $\\rho$ for the ratio of the sums (the script requires it); for the machine states the bounds are stored, not compared. "
                  "A machine state with fewer than %d comparisons is not estimated. The $\\rho$ intervals under the blocks are the locked 97.5\\%% ones, all others 95\\%%. "
                  "The two series are compared by medians in Table~\\ref{tab:s7} (D, exploratory); that comparison does not decide whether the series differ, and the outcome fixed in advance, computed on $\\rho$, is untouched." % L.CLASS_MIN_AA)
    t.notes[1] = ("Intervals of a ratio of medians that contain 1: %s.%s Two of these lie close to the edge and depend on the bootstrap seed, so no conclusion should rest on them: the omit-one runs of the replication whose interval contains 1 (%d of %d) "
                  "and the replication's RMIT/DUET interval (lower bound %s)." % (one_txt, miss, n_one, len(s4["rep"]), nz(fx(rlo, 4))))
    t.notes[2] = ("Ratios of medians below 1: %s. Table~\\ref{tab:s7}, note a, lists the scopes where the median of DUET is not below that of SEQ, including workloads, which have no row here: %s." % (
        below_txt, "; ".join(flags_rev) if flags_rev else "none"))
    return [t, t7]


def build(M, facts, ledger_rep):
    body = [("tab_01_design_machine", tab_design(M, facts)), ("tab_02_sessions_triples", tab_sessions(M, ledger_rep)), ("tab_03_results", tab_results(M)),
            ("tab_04_replication", tab_replication(M)), ("tab_05_per_workload", tab_workload(M))]
    return body, app_tables(M)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics", default=os.path.join(DERIVED, "metrics.json"))
    ap.add_argument("--metrics-rep", default=os.path.join(DERIVED, "metrics_replication.json"))
    ap.add_argument("--metrics-posthoc", default=os.path.join(DERIVED, "metrics_posthoc.json"))
    ap.add_argument("--raw-state", default=None)
    ap.add_argument("--ledger-rep", default=os.path.join(TOPIC, "02_experiments", "replication", "run_logs", "ledger_final.jsonl"))
    ap.add_argument("--out", default=HERE)
    args = ap.parse_args(argv)
    raw_state = args.raw_state
    if raw_state is None:
        raw = os.path.join(TOPIC, "02_experiments", "raw")
        cands = sorted(n for n in os.listdir(raw) if n.startswith("state_mac_"))
        if len(cands) != 1:
            print("TABLES REFUSED: expected exactly one raw/state_mac_* folder, found %d" % len(cands))
            return 2
        raw_state = os.path.join(raw, cands[0])
    M = Metrics({TAG_MAIN: args.metrics, TAG_REP: args.metrics_rep, TAG_POST: args.metrics_posthoc})
    facts = machine_facts(raw_state)
    ledger_rep = refused_reasons(args.ledger_rep)
    try:
        body, app = build(M, facts, ledger_rep)
    except (TypeError, ValueError, KeyError, AttributeError) as e:
        if M.missing:                                  # the real cause is the missing id; say which
            body = app = None
        else:
            print("TABLES REFUSED: %s: %s" % (type(e).__name__, e))
            return 2
    if M.missing:
        print("TABLES REFUSED: %d distinct id(s) are not in the result files:" % len({(i, tg) for _t, _c, i, tg in M.missing}))
        seen = set()
        for tb, c, i, tag in M.missing:
            if (i, tag) not in seen:
                seen.add((i, tag))
                print("  %s | %s | %s | %s" % (tb, c, i, tag))
        return 2
    ids = {(u["id"], u["file"]) for u in M.used}
    # every entry of metrics_posthoc.json enters a table, except three kinds that are checks or counts of nothing; checked BEFORE anything is written
    read = {i for i, f in ids if f == TAG_POST}
    unread = [i for i in M.entries[TAG_POST] if i not in read]
    allowed = lambda i: i.startswith("x5_control_") or (i.startswith("x5_n_") and (M.entries[TAG_POST][i]["value"] == 0 or "_s4_omit_" in i))
    odd = [i for i in unread if not allowed(i)]
    if odd:
        print("TABLES REFUSED: %d entries of metrics_posthoc.json enter no table and are not a control bound, an empty group or an omit-one count: %s" % (len(odd), ", ".join(odd[:8])))
        return 2
    only_summary = {i for i, f in M.summary_reads - M.summary_printed if f == TAG_POST} - {u["id"] for u in M.used if u["file"] == TAG_POST and (u["id"], u["file"]) not in M.summary_reads}
    os.makedirs(args.out, exist_ok=True)
    tmp = []
    for name, tbl in body:
        tmp.append((os.path.join(args.out, name + ".tex"), tbl.tex()))
    tmp.append((os.path.join(args.out, "appendix_online_tables.tex"), "\n".join(x.tex() for x in app)))
    src = {"_note": "every table cell that came from a result file: the table, the cell group, the id and the file", "sources": M.used}
    tmp.append((os.path.join(args.out, "tables_sources.json"), json.dumps(src, ensure_ascii=False, indent=1) + "\n"))
    for path, text in tmp:
        L.write_text_lf(path, text)
    n_post = len(M.entries[TAG_POST])
    print("metrics_posthoc.json: %d of %d entries enter a table (%d printed as such, %d read only to print a smallest value or a count over the omit-one runs of analysis S4); the %d others are control bounds (equal to the locked intervals by construction), numbers of comparisons of the omit-one runs and empty groups" % (
        n_post - len(unread), n_post, n_post - len(unread) - len(only_summary), len(only_summary), len(unread)))
    print("TABLES OK: %d body tables and %d appendix tables, %d reads of %d distinct ids, none missing" % (len(body), len(app), len(M.used), len(ids)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
