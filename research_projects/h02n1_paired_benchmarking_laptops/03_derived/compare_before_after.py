"""compare_before_after.py - proves that the rebuild of the tables and figures (reporting-code round 2) kept every old number and every locked output.

Reads the OLD versions of the tables and figures from git (default commit 015b58437, the version the reviewer approved in round 3; --old add27d758 and --old b73e2ab43 also work) and the NEW files in the
working tree, and checks:
  1. metrics.json and metrics_replication.json are byte-identical to the old commit and to the hashes locked in the evidence review;
  2. every (id, file) that an old table read is still read by a new table, except ids that are listed as dropped below with the reason; for every dropped
     id the check shows the value and the id whose cell now holds the same number;
  3. every number that was printed in an old table cell is still printed in a new table or in the appendix, or is listed as not printed any more;
  5. the entries of metrics_posthoc.json at the old commit are, in the same order, the first entries of the new file, unchanged.
  4. the locked outputs of protocol_lock.md P2 (tab_01 .. tab_03 as .tex, fig_01 .. fig_03 as .png) exist, and the three figures exist as PDF too.
Prints everything; exit 0 only when nothing is lost without an explanation. Nothing is written.

Run (repository root):  python3 h02_cross_hardware_latency/h02n1_paired_benchmarking_laptops/03_derived/compare_before_after.py [--old COMMIT]
The files are compared as bytes: on Windows run it in a checkout made with core.autocrlf=false.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import hashlib
import json
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TOPIC))
REL = os.path.relpath(HERE, ROOT).replace(os.sep, "/")
REL_BEFORE_MOVE = "research_projects/h02n1_paired_benchmarking_laptops/03_derived"      # where the folder was up to commit 7df74514e (2026-12-27)
LOCKED = {"metrics.json": "e61526f81b7ba431846890546d23fd945567aaf93650e9d564f20e8cb1de72a9",
          "metrics_replication.json": "3541193e202f484239096fe72e16fa0fe8c09f2d2c33aa7820303ed20995f27c"}
OLD_TABLES = ("tab_01_design_machine", "tab_02_sessions_triples", "tab_03_results", "tab_04_replication", "tab_05_per_workload", "tab_06_operating", "appendix_online_tables")   # a name that did not exist at the old commit is skipped
NEW_TABLES = ("tab_01_design_machine", "tab_02_sessions_triples", "tab_03_results", "tab_04_replication", "tab_05_per_workload", "appendix_online_tables")
# ids an old table read that a new table does not read, with the id whose value is shown instead
DROPPED = {("rep_n_aa_rep_usage_YÊN", "metrics_replication.json"): "n_aa_usage_YÊN_rep",
           ("rep_n_aa_rep_usage_CÓ_NGƯỜI", "metrics_replication.json"): "n_aa_usage_CÓ_NGƯỜI_rep",
           ("rep_n_aa_rep_usage_NỀN_BẬN", "metrics_replication.json"): "n_aa_usage_NỀN_BẬN_rep",
           ("rep_n_aa_rep_usage_KHÔNG_RÕ", "metrics_replication.json"): "n_aa_usage_KHÔNG_RÕ_rep"}      # moved in round 2; only relevant when --old is the round-1 commit
NUM = re.compile(r"(?<![\w.])\d+\.\d+(?![\w.])|(?<![\w.])\d{2,}(?![\w.])")


def git_show(commit, rel, required=True):
    """the file at the old commit (under its old folder if the commit is older than the move of the topic); with required=False a file that did not exist then gives None"""
    p = subprocess.run(["git", "show", "%s:%s" % (commit, rel)], cwd=ROOT, capture_output=True)
    if p.returncode != 0 and rel.startswith(REL + "/"):
        p = subprocess.run(["git", "show", "%s:%s%s" % (commit, REL_BEFORE_MOVE, rel[len(REL):])], cwd=ROOT, capture_output=True)
    if p.returncode != 0:
        if not required:
            return None
        raise SystemExit("cannot read %s at %s: %s" % (rel, commit, p.stderr.decode()[:200]))
    return p.stdout


def numbers_of(tex):
    """numbers printed in a table: the text of the tabular body without the preamble lines, labels and widths"""
    body = re.sub(r"\\label\{[^}]*\}|p\{[^}]*\}|\\setlength\{[^}]*\}\{[^}]*\}|\\ref\{[^}]*\}", "", tex)
    return set(NUM.findall(body))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", default="015b58437")
    ap.add_argument("--allow-changed", default="", help="comma-separated names that are allowed to differ from the old version: a table file name without .tex, appendix:<n> for the n-th table of the appendix file, or a figure file name")

    args = ap.parse_args(argv)
    bad = 0
    print("old version: commit %s; new version: working tree" % args.old)
    # 1
    for f, h in LOCKED.items():
        new = open(os.path.join(HERE, f), "rb").read()
        old = git_show(args.old, "%s/%s" % (REL, f))
        ok = hashlib.sha256(new).hexdigest() == h and new == old
        bad += 0 if ok else 1
        print("1. %-28s sha256 %s  equals the locked hash: %s; equals the old commit: %s" % (f, hashlib.sha256(new).hexdigest()[:16], hashlib.sha256(new).hexdigest() == h, new == old))
    # 2
    old_src = json.loads(git_show(args.old, "%s/tables/tables_sources.json" % REL).decode("utf-8"))["sources"]
    new_src = json.loads(open(os.path.join(HERE, "tables", "tables_sources.json"), "rb").read().decode("utf-8"))["sources"]
    old_ids = {(u["id"], u["file"]) for u in old_src}
    new_ids = {(u["id"], u["file"]) for u in new_src}
    lost = sorted(old_ids - new_ids)
    print("2. ids read by the old tables: %d; by the new tables: %d (of which new: %d); not read any more: %d" % (len(old_ids), len(new_ids), len(new_ids - old_ids), len(lost)))
    metrics = {}
    for f in LOCKED:
        metrics[f] = {e["id"]: e["value"] for e in json.loads(open(os.path.join(HERE, f), "rb").read().decode("utf-8"))["metrics"]}
    for i, f in lost:
        sub = DROPPED.get((i, f))
        if sub is None:
            bad += 1
            print("   LOST without explanation: %s (%s)" % (i, f))
            continue
        same = metrics[f].get(i) == metrics["metrics_replication.json" if sub.endswith("_rep") else "metrics.json"].get(sub) and (i, f) in DROPPED
        bad += 0 if same and (sub, f) in new_ids else 1
        print("   dropped %s = %s; the same number is in %s = %s, read by a new table: %s" % (i, metrics[f].get(i), sub, metrics[f].get(sub), (sub, f) in new_ids))
    # 2b: the figures
    of = json.loads(git_show(args.old, "%s/figures/figures_manifest.json" % REL).decode("utf-8"))
    nf = json.loads(open(os.path.join(HERE, "figures", "figures_manifest.json"), "rb").read().decode("utf-8"))
    oid = {(u["figure"], u["id"], u["file"]) for u in of["ids_read"]}
    nid = {(u["figure"], u["id"], u["file"]) for u in nf["ids_read"]}
    same_raw = of["raw_folders_main"] == nf["raw_folders_main"] and of["raw_folders_replication"] == nf["raw_folders_replication"]
    bad += 0 if (oid == nid and same_raw) else 1
    print("2b. figures: ids read old %d, new %d, identical sets: %s; raw folders and their manifests identical: %s" % (len(oid), len(nid), oid == nid, same_raw))
    # 3
    old_nums, new_nums = set(), set()
    for n in OLD_TABLES:
        b = git_show(args.old, "%s/tables/%s.tex" % (REL, n), required=False)
        if b is not None:
            old_nums |= numbers_of(b.decode("utf-8"))
    for n in NEW_TABLES:
        new_nums |= numbers_of(open(os.path.join(HERE, "tables", n + ".tex"), "rb").read().decode("utf-8"))
    gone = sorted(old_nums - new_nums)
    print("3. distinct numbers printed in the old tables: %d; in the new tables and appendix: %d; old numbers no longer printed: %d" % (len(old_nums), len(new_nums), len(gone)))
    for g in gone:
        print("   no longer printed: %s" % g)
    bad += len(gone)
    # 4
    for n in ("tab_01_design_machine", "tab_02_sessions_triples", "tab_03_results"):
        ok = os.path.exists(os.path.join(HERE, "tables", n + ".tex"))
        bad += 0 if ok else 1
        print("4. locked output %-28s %s" % (n + ".tex", "present" if ok else "MISSING"))
    for n in ("fig_01_errors_by_layout_state", "fig_02_rho_intervals", "fig_03_duet_pair_relation"):
        for e in ("png", "pdf"):
            ok = os.path.exists(os.path.join(HERE, "figures", "%s.%s" % (n, e)))
            bad += 0 if ok else 1
            print("4. locked output %-28s %s" % (n + "." + e, "present" if ok else "MISSING"))
    # 5
    ob = git_show(args.old, "%s/metrics_posthoc.json" % REL, required=False)
    if ob is None:
        print("5. metrics_posthoc.json did not exist at the old commit; nothing to compare")
    else:
        op = json.loads(ob.decode("utf-8"))["metrics"]
        np_ = json.loads(open(os.path.join(HERE, "metrics_posthoc.json"), "rb").read().decode("utf-8"))["metrics"]
        same = np_[:len(op)] == op
        bad += 0 if same else 1
        print("5. metrics_posthoc.json: old entries %d, new entries %d; the old entries are the first %d new ones, unchanged: %s" % (len(op), len(np_), len(op), same))
    # 6: byte comparison of the approved tables and figures; a change is an error unless it is named with --allow-changed
    allowed = {x.strip() for x in args.allow_changed.split(",") if x.strip()}
    changed_ok = []
    def verdict(name, same):
        nonlocal bad
        if same:
            return "byte-identical to the old one"
        if name in allowed:
            changed_ok.append(name)
            return "CHANGED (allowed on the command line)"
        bad += 1
        return "CHANGED, NOT ALLOWED"
    for n in ("tab_01_design_machine", "tab_02_sessions_triples", "tab_03_results", "tab_04_replication", "tab_05_per_workload"):
        ob = git_show(args.old, "%s/tables/%s.tex" % (REL, n), required=False)
        nb = open(os.path.join(HERE, "tables", n + ".tex"), "rb").read()
        print("6. %-28s %s" % (n + ".tex", "no such file at the old commit" if ob is None else verdict(n, ob == nb)))
    oa = git_show(args.old, "%s/tables/appendix_online_tables.tex" % REL, required=False)
    if oa is not None:
        sp = lambda b: b.decode("utf-8").split("\\begin{table*}[t]\n")[1:]
        o_t, n_t = sp(oa), sp(open(os.path.join(HERE, "tables", "appendix_online_tables.tex"), "rb").read())
        for i, o in enumerate(o_t, 1):
            print("6. appendix table %d of the old file: %s" % (i, verdict("appendix:%d" % i, i <= len(n_t) and n_t[i - 1] == o)))
        print("6. appendix tables now: %d (old: %d)" % (len(n_t), len(o_t)))
    for n in ("fig_01_errors_by_layout_state", "fig_02_rho_intervals", "fig_03_duet_pair_relation"):
        for e in ("pdf", "png"):
            ob = git_show(args.old, "%s/figures/%s.%s" % (REL, n, e), required=False)
            nb = open(os.path.join(HERE, "figures", "%s.%s" % (n, e)), "rb").read()
            print("6. %-34s %s" % ("%s.%s" % (n, e), "no such file at the old commit" if ob is None else verdict("%s.%s" % (n, e), ob == nb)))
    print("COMPARE %s" % ("OK: nothing is lost without an explanation" if not bad else "FAILED: %d problem(s)" % bad))
    return 0 if not bad else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
