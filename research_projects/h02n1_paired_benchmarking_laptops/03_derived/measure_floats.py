"""measure_floats.py - the real height of every body table and figure in the publisher's page template (sn-jnl, class option sn-basic).

Builds a test document in a scratch folder with the Springer Nature class file that the repository keeps (submitted/feature_041_sqlancer/05_build/sn_template/),
boxes every body table (tab_01 to tab_05) at the text width with its caption and notes, boxes every figure at the text width, and reads the heights from
the TeX log. It then sets each table and figure as a float of its own page and reports every Overfull \\vbox or lost float. Writes float_heights.txt (stdout copy).

The limit of the plan (04_manuscript/FLOAT_PLAN.md section 1): a table with its caption and notes must be under 540 pt on a text block of 372 x 553 pt.
Figures: exact width of the text block, height under 5.6 in (403 pt) so that a caption fits. Needs `tectonic` on the PATH.

Run (repository root):  python3 research_projects/h02n1_paired_benchmarking_laptops/03_derived/measure_floats.py [--out FILE]
Exit 0 when every float is within the plan, 3 when one is not.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TOPIC))
TEMPLATE = os.path.join(ROOT, "submitted", "feature_041_sqlancer", "05_build", "sn_template")
TABLES = ("tab_01_design_machine", "tab_02_sessions_triples", "tab_03_results", "tab_04_replication", "tab_05_per_workload")
FIGURES = ("fig_01_errors_by_layout_state", "fig_02_rho_intervals", "fig_03_duet_pair_relation")
LIMIT_TABLE_PT = 540.0
LIMIT_FIG_IN = 5.6
PT_PER_IN = 72.27

PREAMBLE = r"""\documentclass[pdflatex,sn-basic]{sn-jnl}
\usepackage{array,booktabs,graphicx,amsmath,amssymb}
\raggedbottom
\setlength{\oddsidemargin}{\dimexpr(\paperwidth-\textwidth)/2-1in\relax}
\setlength{\evensidemargin}{\oddsidemargin}
\newsavebox{\measbox}
\makeatletter
\newcommand{\measuretable}[2]{\savebox{\measbox}{\begin{minipage}{\textwidth}\def\@captype{table}\input{#2}\end{minipage}}\typeout{HEIGHT #1 \the\dimexpr\ht\measbox+\dp\measbox\relax}}
\makeatother
\newcommand{\measurefig}[2]{\savebox{\measbox}{\includegraphics[width=\textwidth]{#2}}\typeout{HEIGHT #1 \the\dimexpr\ht\measbox+\dp\measbox\relax}}
\begin{document}
\title{T}\author*[1]{\fnm{A}\sur{B}}\affil[1]{\orgname{C}}
\abstract{x}
\maketitle
\typeout{BLOCK \the\textwidth\space x \the\textheight}
"""


def sha256_file(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def table_body(path):
    """the table float turned into a plain minipage content: the float wrapper lines are dropped, caption and label stay"""
    with open(path, "rb") as f:
        t = f.read().decode("utf-8")
    t = re.sub(r"\\begin\{table\*\}\[t\]\n", "", t)
    t = t.replace("\\end{table*}\n", "")
    return t.replace("\\label{", "\\label{m_")


def run(tex, work):
    p = subprocess.run(["tectonic", "-X", "compile", "--keep-logs", tex], cwd=work, capture_output=True)
    log = os.path.join(work, os.path.splitext(os.path.basename(tex))[0] + ".log")
    with open(log, "rb") as f:
        return p.returncode, f.read().decode("utf-8", "replace")


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "run_logs", "float_heights.txt"))
    ap.add_argument("--keep", default=None, help="folder to receive place.pdf (the placement test, for looking at the pages)")
    args = ap.parse_args(argv)
    if shutil.which("tectonic") is None:
        print("MEASURE REFUSED: tectonic is not on the PATH")
        return 2
    lines = []
    with tempfile.TemporaryDirectory() as work:
        for n in ("sn-jnl.cls", "sn-basic.bst"):
            shutil.copy(os.path.join(TEMPLATE, n), work)
        lines.append("template class sn-jnl.cls sha256 %s (copied from submitted/feature_041_sqlancer/05_build/sn_template/)" % sha256_file(os.path.join(TEMPLATE, "sn-jnl.cls")))
        bodies = []
        for name in TABLES:
            dst = os.path.join(work, name + "_body.tex")
            with open(dst, "wb") as f:
                f.write(table_body(os.path.join(HERE, "tables", name + ".tex")).encode("utf-8"))
            bodies.append(name)
        # the online appendix file holds several tables: each is boxed and measured like a body table (limit: the same 540 pt)
        with open(os.path.join(HERE, "tables", "appendix_online_tables.tex"), "rb") as f:
            parts = f.read().decode("utf-8").split("\\begin{table*}[t]\n")[1:]
        appendix = []
        for i, part in enumerate(parts, 1):
            name = "appendix_S%d" % i
            body = part.replace("\\end{table*}\n", "").replace("\\label{", "\\label{m_")
            with open(os.path.join(work, name + "_body.tex"), "wb") as f:
                f.write(body.encode("utf-8"))
            appendix.append(name)
        boxed = bodies + appendix
        for name in FIGURES:
            shutil.copy(os.path.join(HERE, "figures", name + ".pdf"), work)
        # 1. heights in boxes
        doc = PREAMBLE
        doc += "".join("\\measuretable{%s}{%s_body.tex}\n" % (n, n) for n in boxed)
        doc += "".join("\\measurefig{%s}{%s.pdf}\n" % (n, n) for n in FIGURES) + "\\end{document}\n"
        with open(os.path.join(work, "heights.tex"), "w") as f:
            f.write(doc)
        rc, log = run("heights.tex", work)
        block = re.search(r"BLOCK ([\d.]+)pt x ([\d.]+)pt", log)
        if rc != 0 or not block:
            print("MEASURE REFUSED: the height document did not compile (exit %d); last log lines:\n%s" % (rc, "\n".join(log.split("\n")[-15:])))
            return 2
        lines.append("text block %spt x %spt (TeX points)" % block.groups())
        heights = {m.group(1): float(m.group(2)) for m in re.finditer(r"HEIGHT (\S+) ([\d.]+)pt", log)}
        bad = 0
        for n in boxed:
            h = heights[n]
            ok = h < LIMIT_TABLE_PT
            bad += 0 if ok else 1
            lines.append("table  %-28s height %7.1f pt  limit %.0f  %s" % (n, h, LIMIT_TABLE_PT, "OK" if ok else "TOO TALL"))
        for n in FIGURES:
            h = heights[n]
            ok = h / PT_PER_IN < LIMIT_FIG_IN
            bad += 0 if ok else 1
            lines.append("figure %-28s height %7.1f pt = %.2f in  limit %.1f in  %s" % (n, h, h / PT_PER_IN, LIMIT_FIG_IN, "OK" if ok else "TOO TALL"))
        # 2. placement: each float on a page of its own, look for lost floats and Overfull \vbox
        doc = PREAMBLE
        doc = doc.split("\\begin{document}")[0] + "\\begin{document}\n\\title{T}\\author*[1]{\\fnm{A}\\sur{B}}\\affil[1]{\\orgname{C}}\n\\abstract{x}\n\\maketitle\n"
        for n in bodies:
            with open(os.path.join(work, n + "_float.tex"), "wb") as f:
                with open(os.path.join(HERE, "tables", n + ".tex"), "rb") as g:
                    f.write(g.read())
            doc += "\\input{%s_float.tex}\\clearpage\n" % n
        for n in FIGURES:
            doc += "\\begin{figure}[t]\\includegraphics[width=\\textwidth]{%s.pdf}\\caption{Test caption of four lines. Test caption of four lines. Test caption of four lines. Test caption of four lines. Test caption of four lines. Test caption of four lines. Test caption of four lines.}\\end{figure}\\clearpage\n" % n
        shutil.copy(os.path.join(HERE, "tables", "appendix_online_tables.tex"), os.path.join(work, "appendix_online_tables.tex"))
        doc += "\\input{appendix_online_tables.tex}\\clearpage\n\\end{document}\n"
        with open(os.path.join(work, "place.tex"), "w") as f:
            f.write(doc)
        rc, log = run("place.tex", work)
        ov = re.findall(r"Overfull \\vbox \(([\d.]+)pt too high\)", log)
        lost = re.findall(r"Float\(s\) lost|Float too large", log)
        ohb = re.findall(r"Overfull \\hbox \(([\d.]+)pt too wide\)", log)
        pages = re.search(r"Output written on .*\((\d+) page", log)
        lines.append("placement test: exit %d; Overfull \\vbox %d; lost or too-large floats %d; Overfull \\hbox %d (%s)" % (rc, len(ov), len(lost), len(ohb), ", ".join(ohb[:6])))
        for m in re.finditer(r"Overfull \\hbox \(([\d.]+)pt too wide\)[^\n]*\n([^\n]*)", log):
            lines.append("  overfull hbox %spt at: %s" % (m.group(1), m.group(2).strip()[:90]))
        if rc != 0 or ov or lost:
            bad += 1
        if args.keep:
            os.makedirs(args.keep, exist_ok=True)
            shutil.copy(os.path.join(work, "place.pdf"), os.path.join(args.keep, "place.pdf"))
            shutil.copy(os.path.join(work, "place.log"), os.path.join(args.keep, "place.log"))
    text = "\n".join(lines) + "\n"
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "wb") as f:
        f.write(text.encode("utf-8"))
    print(text, end="")
    print("MEASURE %s" % ("OK: every float is within the plan" if not bad else "FAILED: %d float(s) outside the plan" % bad))
    return 0 if not bad else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
