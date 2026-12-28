"""compute_replication.py - compares the replication series (raw_rep/) with the main series (raw/) (protocol_addendum_replication.md, section 3).

It loads 03_derived/compute_metrics.py as a library and reuses its functions and h02n1_lib.py; it types no number of the main series: every
number of the main series is recomputed from raw/ and checked against 03_derived/metrics.json, which must exist (the main analysis comes first).
Writes 03_derived/metrics_replication.json (never overwrites a file with other content). Refuses (exit 2, writes nothing) when
  - the lock file of a measurement is held by a living process,
  - 03_derived/metrics.json does not exist, or does not agree with raw/,
  - the main series, or the replication series, has not stopped,
  - a session number has a STARTED line (or a staging folder) but no folder under raw/ or raw_rep/,
  - an instrument-check or state folder of raw/ does not verify,
  - the seven measurement scripts do not match SCRIPTS_SHA256.txt.
A session folder that does not verify is an INTEGRITY-VOID session (named, not used), as in compute_metrics.py. It stops with exit code 3 after
15 minutes and leaves no result file. Test-only flags: --raw, --raw-rep, --metrics, --out, --now-epoch-ns, --boot-b.

Main comparison, one only: D = ln(rho_rep) - ln(rho_main), rho = MAE_SEQ / MAE_DUET over the valid A/A triples of a series; B = 10000
bootstrap replicates per series with the n_h - 1 rule, seed 20261224 for the main series and 20261226 for the replication; D* is the difference
of the two replicates with the same index; the percentiles are those of h02n1_lib.pct. The labels EQ / ADV / REV / INC of both series come from
h02n1_lib.label_machine with seed 20261224 (the seed 20261226 is used for D only). Outcome, in this order: KHÔNG ĐỦ ĐỂ SO, LỆCH, KHỚP trong phạm vi 2 lần, CHƯA RÕ.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import json
import math
import os
import signal
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
DERIVED = os.path.join(os.path.dirname(EXP), "03_derived")
sys.path.insert(0, DERIVED)
sys.path.insert(0, HERE)
import compute_metrics as cm  # noqa: E402
import rep_session as R  # noqa: E402

L = cm.L
SEED_MAIN = L.BOOT_SEED
SEED_REP = 20261226
LIMIT_S = 15 * 60
QUIET_FRACTION = 0.80
TWO = math.log(2.0)
BLOCKS = ((101, 106), (107, 112), (113, 118))
INSUFFICIENT = "KHÔNG ĐỦ ĐỂ SO"
OFF, MATCH, UNSURE = "LỆCH", "KHỚP trong phạm vi 2 lần", "CHƯA RÕ"

SENTENCES = {
    "match_same": "Đo lại trên cùng máy, lúc máy không có người dùng, cho tỉ số khớp trong phạm vi 2 lần và cùng kết luận [%s].",
    "match_diff": "Đo lại trên cùng máy cho tỉ số khớp trong phạm vi 2 lần, nhưng không ra cùng kết luận: loạt chính [%s], loạt lặp lại [%s]. "
                  "Hai nhãn khác nhau chưa chứng minh hai tỉ số khác nhau.",
    "off_same": "Đo lại trên cùng máy ra cùng kết luận [%s], nhưng độ lớn khác nhau; con số rho của loạt chính chỉ đúng cho tình trạng dùng hằng ngày của những "
                "ngày đã đo; ba khác biệt: người và agent dùng máy, khoảng nghỉ, ngày đo (không chọn một làm nguyên nhân).",
    "off_diff": "Tỉ số đổi theo tình trạng hoặc thời điểm đo: loạt chính [%s], loạt lặp lại [%s]; kết luận chính chỉ đúng cho tình trạng dùng hằng ngày của những "
                "ngày đã đo; ba khác biệt: người và agent dùng máy, khoảng nghỉ, ngày đo (không chọn một làm nguyên nhân).",
    "unsure": "Loạt đo lại không đủ chắc để nói khớp hay lệch (loạt chính [%s], loạt lặp lại [%s]).",
}


class Timeout(Exception):
    pass


def _on_alarm(signum, frame):
    raise Timeout()


def ln_list(reps, num, den):
    """Per replicate ln(sum_num / sum_den), or None when a sum is not positive; the index is the replicate number."""
    return [math.log(s[num] / s[den]) if (s[num] > 0.0 and s[den] > 0.0) else None for s in reps]


def d_values(lr, lm):
    """D* = rep - main of the two replicates with the same index; a replicate that is undefined on either side is dropped from both."""
    return sorted(a - b for a, b in zip(lr, lm) if a is not None and b is not None)


def d_intervals(d_sorted):
    return {"d975": (L.pct(d_sorted, 0.0125), L.pct(d_sorted, 0.9875)), "d94": (L.pct(d_sorted, 0.03), L.pct(d_sorted, 0.97))}


def classify(n_main, n_rep, label_main, label_rep, iv):
    """The outcome table of section 3, in its order."""
    if n_main < L.MIN_AA_FOR_LABEL or n_rep < L.MIN_AA_FOR_LABEL:
        return INSUFFICIENT
    lo, hi = iv["d975"]
    if lo > 0 or hi < 0 or {label_main, label_rep} == {"ADV", "REV"}:
        return OFF
    e_lo, e_hi = iv["d94"]
    if e_lo > -TWO and e_hi < TWO:
        return MATCH
    return UNSURE


def sentence(outcome, label_main, label_rep):
    """Exactly one sentence of the table of section 4, chosen by the outcome and by whether the two labels are the same."""
    same = label_main == label_rep
    shown_rep = "chưa rõ" if label_rep == "INC" else label_rep
    if outcome == MATCH:
        return SENTENCES["match_same"] % label_main if same else SENTENCES["match_diff"] % (label_main, shown_rep)
    if outcome == OFF:
        return SENTENCES["off_same"] % label_main if same else SENTENCES["off_diff"] % (label_main, shown_rep)
    return SENTENCES["unsure"] % (label_main, shown_rep)


def load_set(raw, kinds):
    """Verified session folders as sessions, INTEGRITY-VOID for a folder that does not verify; other kinds must verify. Returns (sessions, ic_dirs, names)."""
    names = sorted(n for n in os.listdir(raw) if os.path.isdir(os.path.join(raw, n)) and L.folder_kind(n)) if os.path.isdir(raw) else []
    sessions, ic_dirs = [], []
    for n in names:
        pr, _info = L.verify_folder(os.path.join(raw, n))
        if n.startswith("sess_"):
            sessions.append(cm.void_session(raw, n, pr) if pr else cm.load_session(os.path.join(raw, n)))
        elif pr:
            raise cm.Refused("%s does not verify (not a session folder; the run is refused): %s" % (n, "; ".join(pr[:3])))
        elif n.startswith("ic_"):
            ir = cm.read_json(os.path.join(raw, n, "ic_result.json"))
            ic_dirs.append({"name": n, "machine": ir.get("machine"), "pass": bool(ir.get("pass"))})
    return sessions, ic_dirs, names


def aa_groups(sessions, columns):
    """The valid A/A triples of a series as bootstrap groups (one list per session), and the triples themselves."""
    triples = []
    for s in sorted(sessions, key=lambda x: x["k"]):
        if s["sj"].get("status") != "INTEGRITY-VOID":
            triples += cm.build_triples(s)
    aa = [t for t in triples if t["valid"] and t["kind"] == "aa"]
    return aa, cm.groups_of(aa, "session", columns)


def abs_col(lay):
    return lambda t: abs(t["e"][lay])


def label_of(n, groups, B):
    if not n:
        return "KHÔNG ĐỦ DỮ LIỆU", None
    lnv = L.bootstrap_ln_rho([[(r[0], r[2]) for r in g] for g in groups], B=B)
    iv = L.rho_intervals(lnv)
    return L.label_machine(n, iv["adv"], iv["eq"]), iv


def rho_of(groups):
    a = sum(r[0] for g in groups for r in g)
    b = sum(r[2] for g in groups for r in g)
    return (a / b) if b > 0 else None


def run(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=None)
    ap.add_argument("--raw-rep", default=None)
    ap.add_argument("--metrics", default=os.path.join(DERIVED, "metrics.json"))
    ap.add_argument("--out", default=os.path.join(DERIVED, "metrics_replication.json"))
    ap.add_argument("--now-epoch-ns", type=int, default=None)
    ap.add_argument("--boot-b", type=int, default=L.BOOT_B)
    args = ap.parse_args(argv)
    raw = args.raw or L.raw_dir()
    raw_rep = args.raw_rep or R.raw_rep()
    now_ns = args.now_epoch_ns if args.now_epoch_ns is not None else time.time_ns()
    B = args.boot_b
    old_handler = signal.signal(signal.SIGALRM, _on_alarm)
    signal.alarm(LIMIT_S)
    try:
        ok, total, problems = L.scripts_lock_report()
        if ok != total or problems:
            raise cm.Refused("the seven measurement scripts do not match SCRIPTS_SHA256.txt: " + "; ".join(problems))
        try:
            with open(R.main_lock(), "rb") as f:
                cur = json.loads(f.read().decode("utf-8"))
        except (OSError, ValueError):
            cur = None
        if cur and L.pid_alive(cur.get("pid")) and cur.get("pid") != os.getpid():
            raise cm.Refused("a measurement is running (pid %s, %s): no analysis during a session" % (cur.get("pid"), cur.get("kind")))
        if not os.path.exists(args.metrics):
            raise cm.Refused("%s does not exist: the main analysis (compute_metrics.py) comes first" % args.metrics)
        with open(args.metrics, "rb") as f:
            mdoc = json.loads(f.read().decode("utf-8"))
        main_metrics = {e["id"]: e for e in mdoc["metrics"]}
        main_s, main_ic, _main_names = load_set(raw, "main")
        rep_s, _rep_ic, rep_names = load_set(raw_rep, "rep")
        main_s = [s for s in main_s if s["machine"] == "mac"]
        rep_s = [s for s in rep_s if s["machine"] == "mac"]
        # every session that was started must have a folder
        started_main = cm.gather_started("mac", main_s, raw)
        miss = sorted(started_main - {s["k"] for s in main_s})
        if miss:
            raise cm.Refused("main series: session(s) %s have a STARTED line or a staging folder but no folder under raw/" % ", ".join(map(str, miss)))
        with R.rep_context():
            started_rep = cm.gather_started("mac", rep_s, raw_rep)
            rep_ledger_missing = sorted(started_rep - {s["k"] for s in rep_s})
            rep_over = L.stop_reason("mac", now_ns)
        if rep_ledger_missing:
            raise cm.Refused("replication series: session(s) %s have a STARTED line or a staging folder but no folder under raw_rep/" % ", ".join(map(str, rep_ledger_missing)))
        stopped, why_main = cm.machine_stop("mac", main_s, [d for d in main_ic if d["machine"] == "mac"], now_ns, started_main)
        if not stopped:
            raise cm.Refused("the main series has not stopped: %s" % why_main)
        if not rep_over:
            raise cm.Refused("the replication series has not stopped (18 sessions started, or the time window over, or two sessions in a row under 8 valid triples)")
        cols = [abs_col("SEQ"), abs_col("RMIT"), abs_col("DUET")]
        aa_main, g_main = aa_groups(main_s, cols)
        aa_rep, g_rep = aa_groups(rep_s, cols)
        n_main, n_rep = len(aa_main), len(aa_rep)
        label_main, iv_main = label_of(n_main, g_main, B)
        label_rep, iv_rep = label_of(n_rep, g_rep, B)
        rho_main, rho_rep = rho_of(g_main), rho_of(g_rep)
        # the main series is read back from metrics.json, never typed: it must agree with raw/
        def mval(i):
            return main_metrics[i]["value"] if i in main_metrics else None
        if n_main and (mval("n_aa_valid_mac") != n_main or abs((mval("rho_seq_duet_mac") or 0) - rho_main) > 1e-9 * max(1.0, rho_main) or mval("label_mac") != label_main):
            raise cm.Refused("03_derived/metrics.json does not agree with raw/ (n_aa_valid, rho_seq_duet or label_mac differ): run compute_metrics.py again")
        out = cm.Out()
        src = "raw/sess_mac_* and raw_rep/sess_mac_*"
        out.add("rep_n_aa_main", n_main, "valid A/A triples of the main series", None, None, src, None)
        out.add("rep_n_aa_rep", n_rep, "valid A/A triples of the replication series", None, None, src, None)
        out.add("rep_n_sessions_rep_started", len(started_rep), "sessions of the replication series that were started", None, None, "raw_rep/", None)
        out.add("rep_rho_main", rho_main, "rho = MAE_SEQ / MAE_DUET of the main series, recomputed from raw/ (equals metrics.json)", None, None, src, None)
        out.add("rep_rho_rep", rho_rep, "rho = MAE_SEQ / MAE_DUET of the replication series", None, None, src, None)
        out.add("rep_label_main", label_main, "label of the main series (h02n1_lib.label_machine, seed 20261224)", n_main, L.MIN_AA_FOR_LABEL, src, None)
        out.add("rep_label_rep", label_rep, "label of the replication series (h02n1_lib.label_machine, seed 20261224)", n_rep, L.MIN_AA_FOR_LABEL, src, None)
        iv = None
        d_point = None
        if n_main >= L.MIN_AA_FOR_LABEL and n_rep >= L.MIN_AA_FOR_LABEL and rho_main and rho_rep:
            reps_main = cm.boot_columns(g_main, B, SEED_MAIN)
            reps_rep = cm.boot_columns(g_rep, B, SEED_REP)
            dv = d_values(ln_list(reps_rep, 0, 2), ln_list(reps_main, 0, 2))
            iv = d_intervals(dv)
            d_point = math.log(rho_rep) - math.log(rho_main)
            out.add("rep_D", d_point, "D = ln(rho_rep) - ln(rho_main)", None, None, src, None)
            out.add("rep_D_d975_lo", iv["d975"][0], "97.5%% interval of D, lower (percentile 1.25; D* = replicate i of the replication minus replicate i of the main series; B=%d, seeds %d and %d)" % (B, SEED_REP, SEED_MAIN), None, None, src, None)
            out.add("rep_D_d975_hi", iv["d975"][1], "97.5% interval of D, upper (percentile 98.75)", None, None, src, None)
            out.add("rep_D_d94_lo", iv["d94"][0], "94% interval of D, lower (percentile 3)", None, None, src, None)
            out.add("rep_D_d94_hi", iv["d94"][1], "94% interval of D, upper (percentile 97)", None, None, src, None)
            for lay, col in (("seq", 0), ("rmit", 1), ("duet", 2)):
                lrat = sorted(a - b for a, b in zip(ln_list_mae(reps_rep, col, g_rep), ln_list_mae(reps_main, col, g_main)) if a is not None and b is not None)
                out.add("rep_mae_ratio_%s" % lay, math.exp(math.log(sum(r[col] for g in g_rep for r in g) / n_rep) - math.log(sum(r[col] for g in g_main for r in g) / n_main)),
                        "MAE_rep / MAE_main of the layout", None, None, src, 0)
                out.add("rep_mae_ratio_%s_d95_lo" % lay, math.exp(L.pct(lrat, 0.025)), "nominal 95% bootstrap interval of the ratio, lower", None, None, src, None)
                out.add("rep_mae_ratio_%s_d95_hi" % lay, math.exp(L.pct(lrat, 0.975)), "nominal 95% bootstrap interval of the ratio, upper", None, None, src, None)
        else:
            out.add("rep_D", None, "fewer than 48 valid A/A triples in one of the series: D is not computed", None, None, src, None)
        outcome = classify(n_main, n_rep, label_main, label_rep, iv) if iv else INSUFFICIENT
        out.add("rep_outcome", outcome, "outcome of the comparison, in the order of section 3", None, None, src, None)
        out.add("rep_same_label", label_main == label_rep, "the two series have the same label (an INC replication counts as a different label)", None, None, src, None)
        out.add("rep_sentence", sentence(outcome, label_main, label_rep), "the one sentence of the table of section 4 that fits this outcome and these labels", None, None, src, None)
        # blocks of six sessions, in the order the sessions started
        same_blocks = 0
        for i, (lo_k, hi_k) in enumerate(BLOCKS, start=1):
            bs = [s for s in rep_s if lo_k <= s["k"] <= hi_k]
            b_aa, b_g = aa_groups(bs, cols)
            b_label, b_iv = label_of(len(b_aa), b_g, B)
            out.add("rep_block_%d_n_aa" % i, len(b_aa), "valid A/A triples of block %d (sessions %d to %d)" % (i, lo_k, hi_k), None, None, "raw_rep/", None)
            out.add("rep_block_%d_rho" % i, rho_of(b_g) if b_g else None, "rho of block %d" % i, None, None, "raw_rep/", None)
            out.add("rep_block_%d_label" % i, b_label, "label of block %d (seed 20261224)" % i, len(b_aa), L.MIN_AA_FOR_LABEL, "raw_rep/", None)
            # the two intervals of rho of this block (section 3, line 77): the 97.5% one (ADV / REV) and the 94% one (EQ), from the same function and
            # the same seed as the whole series; empty for a block that has no valid A/A triple
            for key, nm, pl, ph in (("adv", "adv", "1.25", "98.75"), ("eq", "eq", "3", "97")):
                out.add("rep_block_%d_rho_%s_lo" % (i, nm), b_iv[key][0] if b_iv else None, "%s interval of rho of block %d, lower (percentile %s; seed 20261224)" % ("97.5%" if nm == "adv" else "94%", i, pl), None, None, "raw_rep/", None)
                out.add("rep_block_%d_rho_%s_hi" % (i, nm), b_iv[key][1] if b_iv else None, "same interval, upper (percentile %s)" % ph, None, None, "raw_rep/", None)
            same_blocks += 1 if b_label == label_main else 0
        out.add("rep_blocks_same_label_as_main", same_blocks, "blocks with the same label as the main series", None, len(BLOCKS), "raw_rep/", None)
        # quiet or not (80% of the valid A/A triples labelled YÊN)
        yen_rep = sum(1 for t in aa_rep if t["usage"] == "YÊN")
        frac = (yen_rep / n_rep) if n_rep else None
        out.add("rep_quiet_fraction", frac, "share of the valid A/A triples of the replication series labelled YÊN", yen_rep, n_rep, "raw_rep/", None)
        out.add("rep_quiet_label", ("máy yên" if (frac is not None and frac >= QUIET_FRACTION) else "máy không có người dùng"),
                "'máy yên' only if at least 80% of the valid A/A triples are YÊN, else 'máy không có người dùng'", None, None, "raw_rep/", None)
        for lab in cm.USAGE_LABELS:
            out.add("rep_n_aa_rep_usage_%s" % lab.replace(" ", "_"), sum(1 for t in aa_rep if t["usage"] == lab), "valid A/A triples of the replication series with label " + lab, None, n_rep, "raw_rep/", None)
        # D on the YÊN triples of both series, when each side has at least 12
        ym = [t for t in aa_main if t["usage"] == "YÊN"]
        yr = [t for t in aa_rep if t["usage"] == "YÊN"]
        if len(ym) >= L.CLASS_MIN_AA and len(yr) >= L.CLASS_MIN_AA:
            gm = cm.groups_of(ym, "session", cols)
            gr = cm.groups_of(yr, "session", cols)
            dy = d_values(ln_list(cm.boot_columns(gr, B, SEED_REP), 0, 2), ln_list(cm.boot_columns(gm, B, SEED_MAIN), 0, 2))
            ivy = d_intervals(dy)
            out.add("rep_D_yen", math.log(rho_of(gr)) - math.log(rho_of(gm)), "D on the YÊN valid A/A triples of both series", None, None, src, None, n_main=len(ym), n_rep=len(yr))
            out.add("rep_D_yen_d975_lo", ivy["d975"][0], "97.5% interval, lower", None, None, src, None)
            out.add("rep_D_yen_d975_hi", ivy["d975"][1], "97.5% interval, upper", None, None, src, None)
            out.add("rep_D_yen_d94_lo", ivy["d94"][0], "94% interval, lower", None, None, src, None)
            out.add("rep_D_yen_d94_hi", ivy["d94"][1], "94% interval, upper", None, None, src, None)
        else:
            out.add("rep_D_yen", None, "fewer than 12 YÊN valid A/A triples on one side: not computed (main %d, replication %d)" % (len(ym), len(yr)), None, None, src, None)
        # the whole descriptive set of compute_metrics.py for the replication series, suffix _rep, and the main series values beside it
        sub = cm.Out()
        cm.analyse_machine(sub, "rep", rep_s, now_ns, B, False)
        for e in sub.entries:
            e["source_file"] = str(e.get("source_file", "")).replace("raw/sess_rep_*", "raw_rep/sess_mac_*")
            out.entries.append(e)
            out.ids.add(e["id"])
        for e in sub.entries:
            main_id = e["id"][:-4] + "_mac" if e["id"].endswith("_rep") else None
            if main_id and main_id in main_metrics and isinstance(e["value"], (int, float, str)) and e["id"].split("_")[0] in ("kappa", "fpr", "coverage", "bias", "mae", "rmse", "rho", "label", "detect", "n"):
                out.add("compare_" + e["id"][:-4], {"main": main_metrics[main_id]["value"], "rep": e["value"]},
                        "the same entry of metrics.json (main, read from the file) and of the replication series, side by side", None, None, "03_derived/metrics.json", None)
        doc = {"script": "02_experiments/replication/compute_replication.py", "bootstrap": {"B": B, "seed_main": SEED_MAIN, "seed_rep": SEED_REP,
                                                                                        "rule": "n_h - 1 draws with replacement per session; D* pairs replicate i with replicate i"},
               "stop": {"main": why_main, "replication": rep_over},
               "raw_folders_rep": [{"name": n, "sha256sums_sha256": (L.sha256_file(os.path.join(raw_rep, n, "SHA256SUMS.txt")) if os.path.exists(os.path.join(raw_rep, n, "SHA256SUMS.txt")) else None)} for n in rep_names],
               "metrics": out.entries}
        text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
        signal.alarm(0)
        if os.path.exists(args.out):
            with open(args.out, "rb") as f:
                if f.read() != text.encode("utf-8"):
                    raise cm.Refused("%s exists with different content; never overwritten" % args.out)
            print("metrics_replication.json already present with identical content; nothing written")
            return 0
        L.write_text_lf(args.out, text)
        print("REPLICATION OK: %d metrics written to %s; outcome %s" % (len(out.entries), args.out, outcome))
        return 0
    except cm.Refused as r:
        print("REPLICATION REFUSED: %s" % r)
        return 2
    except Timeout:
        print("REPLICATION STOPPED: more than 15 minutes; no result file was written")
        return 3
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)


def ln_list_mae(reps, col, groups):
    """Per replicate ln(MAE) of a layout column: the sum of the replicate divided by the number of triples drawn (constant over replicates)."""
    drawn = sum((len(g) - 1) if len(g) >= 2 else len(g) for g in groups)
    return [math.log(s[col] / drawn) if (s[col] > 0.0 and drawn) else None for s in reps]


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
