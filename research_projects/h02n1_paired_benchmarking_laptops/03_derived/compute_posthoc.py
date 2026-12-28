"""compute_posthoc.py - four sets of numbers that the manuscript needs and that the locked analysis does not hold (FLOAT_PLAN section 3,
review_reporting_code_round1.md section 6). Written and committed BEFORE its first run. X1 and X2 (descriptions of the data) were fixed before any value was seen. X3 and X4 were fixed before this code ran, but after the evidence review had already printed numbers of the same kind (its TD8 and TD6). X5, X5b and X5c were chosen and defined after the results were seen (by reviewers who knew the numbers, and who said so) and committed before their first run.

Reads raw/ and raw_rep/ only, through the approved loader of compute_metrics.py (load_session, build_triples, _used_pairs). Writes ONE result file,
03_derived/metrics_posthoc.json; metrics.json and metrics_replication.json are never written, and read only for the X5 control (see X5). Every entry has id, value,
formula, numerator, denominator, source_file, ddof, n, label and computed (a fixed date, so a rerun gives the same bytes). It prints every entry.
Refuses (exit 2, writes nothing) when a raw folder does not verify against its SHA256SUMS.txt, or a session folder is not complete. It never replaces a
file that has other content, with one exception: when the existing entries are, in the same order and unchanged in every field, the first entries of the new
result (the file grows by entries appended at the end), it writes the longer file and says so. Both series are always separate entries (suffix _mac for the main series, _rep for the replication).

Labels
  X1, X2: "data description, computed afterwards (2026-12-26)"
  X3, X4: "exploratory, computed after the results were seen (2026-12-26)"

X1  per session (all 24 sessions): the number of valid A/A comparisons whose machine-state label is "user present" (CÓ NGƯỜI) and the number of valid A/A
    comparisons of the session; the local start and end time of the session (start_local of session.json; end = end_epoch_ns of session.json shown in
    the UTC offset of start_local).
X2  per series: calendar span in hours = (last end_epoch_ns - first start_epoch_ns) / 3.6e12 over the sessions of the series (end_epoch_ns as in X1).
X3  per series, overall and per workload, valid A/A comparisons only: how much slower a run is when it runs in a DUET pair than when it runs alone.
    For comparison c and side s in {A, B}: m_duet(c,s) = mean of ln wall_ns over the used DUET trials of side s (the first 10 pairs that started within the
    skew limit); m_solo(c,s) = mean of ln wall_ns over the 20 solo trials of side s (10 of SEQ and 10 of RMIT). d(c) = mean over s of (m_duet - m_solo).
    Value = 100 * (exp(mean over c of d(c)) - 1), in percent; numerator = sum of d(c), denominator = number of comparisons.
X4  per series, overall and per workload, valid injected comparisons only (side B has 21 sub-blocks, side A has 20; subblocks_ns of each trial):
    X4a  bias of DUET using only the first 20 sub-blocks of both sides (true value 0 for equal work): for each used pair
         ln(sum of B's first 20 sub-blocks) - ln(sum of A's 20 sub-blocks); the mean over the 10 pairs is the comparison's estimate; value = mean over comparisons
         (ln units, the same unit as bias_inj_duet_*), numerator = sum, denominator = number of comparisons.
    X4b  how much faster B's 21st sub-block runs than its first 20 in the pair: for each used pair r = sub-block 21 of B / mean of B's sub-blocks 1 to 20;
         the mean of ln r over the 10 pairs is the comparison's value; value = 100 * (1 - exp(mean over comparisons of that)), in percent.

X5  (added in reporting-code round 3; the definition is the reviewer's, review_reporting_code_round2.md section 4, fixed before this code ran). Medians of the absolute error
    |e| of the valid A/A comparisons, three layouts, the same |e| that enter the MAE. Everything else as for rho: ratios of TWO MEDIANS (not medians of ratios),
    the median by h02n1_lib.pct at level 0.5, two series never pooled.
    Scopes (all three splits the protocol locked for rho, printed in full): all valid A/A comparisons; each machine state with at least 12 valid A/A comparisons
    (the others: n only); each workload (three medians and n, no interval).
    Ratios: SEQ/DUET, RMIT/DUET, SEQ/RMIT for all A/A comparisons; SEQ/DUET for each machine state of 12 or more.
    95% nominal interval of a ratio: 10000 replicates, seed 20261224 (h02n1_lib.SplitMix64), inside each session (sessions in order, comparisons in the order of
    triples.jsonl) draw n_h - 1 comparisons with replacement (a session with a single comparison keeps it, drawing nothing), the SAME comparisons for the three
    layouts; the replicate's ratio is the ratio of the three resampled medians; 2.5 and 97.5 percentiles of the ratios (h02n1_lib.pct), taken on the ratios themselves.
    Control, printed and required: from the same draws the ratio of the sums of |e| (SEQ/DUET) must give the locked 95% interval of rho for the scope 'all' (read from
    metrics.json for this check only, nothing from it is stored): equal to four decimals, else the script stops (exit 2) and writes nothing.
    Label: "exploratory, chosen and computed after the results were seen (2026-12-26)".

X5b (added in reporting-code round 4, definition by review_reporting_code_round3.md section 3.2, fixed before this code ran): the same X5 quantities for the three further
    scopes the protocol locked for rho. Same medians, same ratio of two medians (SEQ/DUET), same draws (n_h - 1 per session, 10000, seed 20261224, 2.5 and 97.5 percentiles,
    fresh generator per scope), same label.
    - the three replication blocks (sessions 101-106, 107-112, 113-118; valid A/A comparisons): n, the three medians, ratio and 95% interval;
    - analysis S6 (valid A/A and valid injected comparisons together; |e| is the error against each comparison's own true value, 0 or ln 1.05): n, the three medians,
      ratio and 95% interval, both series;
    - analysis S4 (omit one session at a time; valid A/A comparisons): ratio and 95% interval for each omitted session, both series (6 and 18 runs).
    Controls, required and printed: from the same draws the ratio of the sums of |e| must give the locked interval of rho of the scope: block N: rep_block_N_rho_adv_lo/hi
    (97.5%); S6: s6_rho_seq_duet_d95_lo/hi (95%); S4: s4_rho_without_session_<k>_adv_lo/hi (97.5%); equal within 1e-6 relative, else the script stops (exit 2) and writes nothing.
    These are read from metrics.json and metrics_replication.json for the check only. Nothing else of X5 is changed: the first 212 entries stay as they are.

X5c (added in manuscript round 2, definition by review_manuscript_round1.md, point B1, and review_x5_medians_round2.md, point N34, fixed before this code ran): the comparison of the
    two series by medians. D_med = ln(R_rep) - ln(R_main), R = ratio of two medians of |e|, SEQ/DUET, over all valid A/A comparisons of a series (the same R as x5_ratio_seq_duet_all_*).
    Intervals as for the locked D (protocol_addendum_replication.md section 3): 10000 replicates per series with the n_h - 1 rule, seed 20261224 for the main series and 20261226 for
    the replication, D* = ln(R*_rep,i) - ln(R*_main,i) pairing replicate i with replicate i; percentiles 1.25 and 98.75 (97.5% level), 3 and 97 (94% level, the second level of the addendum)
    and, because the reviewer printed it, 2.5 and 97.5 (95% level), all by h02n1_lib.pct on the D* themselves. Control, required and printed: the same draws with the ratio of the sums of |e|
    must give the locked D intervals rep_D_d975_lo/hi and rep_D_d94_lo/hi (read from metrics_replication.json for the check only), equal within 1e-6 relative, else the script stops (exit 2).
    This quantity is exploratory and does not decide whether the series differ; the locked outcome (rep_outcome, computed on rho) is not touched. Label as X5.

Run (from the repository root; plain Python 3, standard library):
    python3 research_projects/h02n1_paired_benchmarking_laptops/03_derived/compute_posthoc.py
Test-only flags: --raw DIR, --raw-rep DIR, --out FILE.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import datetime
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import compute_metrics as CM  # noqa: E402

L = CM.L
COMPUTED = "2026-12-26"
LAB_DESC = "data description, computed afterwards (%s)" % COMPUTED
LAB_EXPL = "exploratory, computed after the results were seen (%s)" % COMPUTED
LAB_X5 = "exploratory, chosen and computed after the results were seen (%s)" % COMPUTED
B_REPS = 10000
SEED = 20261224
SEED_REP = 20261226
USER_PRESENT = "CÓ NGƯỜI"
SERIES = (("mac", "raw", "raw/sess_mac_*"), ("rep", "raw_rep", "raw_rep/sess_mac_*"))


class Refused(Exception):
    pass


def mean(v):
    return math.fsum(v) / len(v)


def verify(raw_dir, names):
    """Every file of the folder's SHA256SUMS.txt must exist with the listed hash (the full folder check is 04_verify_raw.py, run before the analysis)."""
    for n in names:
        folder = os.path.join(raw_dir, n)
        with open(os.path.join(folder, "SHA256SUMS.txt"), "rb") as f:
            lines = [x for x in f.read().decode("utf-8").split("\n") if x.strip()]
        if not lines:
            raise Refused("%s has an empty manifest" % n)
        for ln in lines:
            m = re.match(r"^([0-9a-f]{64})\s+\*?(.+)$", ln)
            if not m or not os.path.exists(os.path.join(folder, m.group(2).strip())) or L.sha256_file(os.path.join(folder, m.group(2).strip())) != m.group(1):
                raise Refused("%s: manifest line does not match its file: %s" % (n, ln[:90]))


def load_series(raw_dir):
    names = sorted((n for n in os.listdir(raw_dir) if CM.SESS_RE.fullmatch(n)), key=lambda n: int(CM.SESS_RE.fullmatch(n).group(2)))
    verify(raw_dir, names)
    sessions = []
    for n in names:
        s = CM.load_session(os.path.join(raw_dir, n))
        if s["sj"].get("status") != "COMPLETE":
            raise Refused("%s is not a COMPLETE session (status %r)" % (n, s["sj"].get("status")))
        s["triples_built"] = CM.build_triples(s)
        sessions.append(s)
    return names, sessions


def local_time(epoch_ns, start_local):
    """epoch_ns shown in the UTC offset written in start_local (for example +0700)."""
    m = re.search(r"([+-])(\d\d)(\d\d)$", start_local)
    off = datetime.timezone(datetime.timedelta(hours=int(m.group(2)), minutes=int(m.group(3))) * (1 if m.group(1) == "+" else -1))
    return datetime.datetime.fromtimestamp(epoch_ns / 1e9, tz=off).strftime("%Y-%m-%dT%H:%M:%S%z")


class Out:
    def __init__(self):
        self.entries = []

    def add(self, i, value, formula, numerator, denominator, source, label, n=None, ddof=None):
        self.entries.append({"id": i, "value": value, "formula": formula, "numerator": numerator, "denominator": denominator, "source_file": source,
                             "ddof": ddof, "n": n, "label": label, "computed": COMPUTED})


def x1_x2(out, ser, sessions, src):
    starts, ends = [], []
    for s in sessions:
        k = s["k"]
        key = "%02d" % k if ser == "mac" else "%d" % k
        aa = [t for t in s["triples_built"] if t["kind"] == "aa" and t["valid"]]
        up = sum(1 for t in aa if t["usage"] == USER_PRESENT)
        sj = s["sj"]
        out.add("x1_aa_user_present_session_%s_%s" % (key, ser), up, "valid A/A comparisons of the session labelled user present", up, len(aa), src, LAB_DESC, n=len(aa))
        out.add("x1_start_local_session_%s_%s" % (key, ser), sj["start_local"], "start_local of session.json", None, None, src, LAB_DESC)
        out.add("x1_end_local_session_%s_%s" % (key, ser), local_time(sj["end_epoch_ns"], sj["start_local"]), "end_epoch_ns of session.json in the UTC offset of start_local", None, None, src, LAB_DESC)
        starts.append(sj["start_epoch_ns"])
        ends.append(sj["end_epoch_ns"])
    span = (max(ends) - min(starts)) / 3.6e12
    out.add("x2_calendar_span_hours_%s" % ser, span, "(last end_epoch_ns - first start_epoch_ns) / 3.6e12 over the sessions of the series", max(ends) - min(starts), 3.6e12, src, LAB_DESC, n=len(sessions))


def x3(out, ser, sessions, src):
    per = {w: [] for w in L.WORKLOADS}
    for s in sessions:
        for t in s["triples_built"]:
            if t["kind"] != "aa" or not t["valid"]:
                continue
            comp = t["comp"]
            pairs = CM._used_pairs(t)
            d = []
            for side in ("A", "B"):
                duet = mean([math.log(p[side]["wall_ns"]) for p in pairs])
                solo = mean([math.log(r["wall_ns"]) for lay in ("SEQ", "RMIT") for r in comp[lay][side]])
                d.append(duet - solo)
            per[t["workload"]].append(mean(d))
    groups = [("all", [x for w in L.WORKLOADS for x in per[w]])] + [(w, per[w]) for w in L.WORKLOADS]
    for name, ds in groups:
        out.add("x3_duet_run_slower_than_solo_pct_%s_%s" % (name, ser), 100.0 * (math.exp(mean(ds)) - 1.0),
                "100 * (exp(mean over valid A/A comparisons of d) - 1), d = mean over sides of (mean ln wall in DUET pairs - mean ln wall of the 20 solo runs)",
                math.fsum(ds), len(ds), src, LAB_EXPL, n=len(ds))


def x4(out, ser, sessions, src):
    a_bias = {w: [] for w in L.WORKLOADS}
    b_fast = {w: [] for w in L.WORKLOADS}
    for s in sessions:
        for t in s["triples_built"]:
            if t["kind"] != "inj" or not t["valid"]:
                continue
            pairs = CM._used_pairs(t)
            est, fast = [], []
            for p in pairs:
                sa, sb = p["A"]["subblocks_ns"], p["B"]["subblocks_ns"]
                if len(sa) != 20 or len(sb) != 21:
                    raise Refused("session %s triple %s: sub-block counts %d and %d, expected 20 and 21" % (s["k"], t["index"], len(sa), len(sb)))
                est.append(math.log(sum(sb[:20])) - math.log(sum(sa)))
                fast.append(math.log(sb[20] / mean(sb[:20])))
            a_bias[t["workload"]].append(mean(est))
            b_fast[t["workload"]].append(mean(fast))
    for name, ws in [("all", L.WORKLOADS)] + [(w, (w,)) for w in L.WORKLOADS]:
        a = [x for w in ws for x in a_bias[w]]
        b = [x for w in ws for x in b_fast[w]]
        out.add("x4a_duet_bias_first20_blocks_%s_%s" % (name, ser), mean(a), "mean over valid injected comparisons of the mean over pairs of ln(sum of B's first 20 sub-blocks) - ln(sum of A's 20 sub-blocks); true value 0",
                math.fsum(a), len(a), src, LAB_EXPL, n=len(a))
        out.add("x4b_block21_faster_pct_%s_%s" % (name, ser), 100.0 * (1.0 - math.exp(mean(b))),
                "100 * (1 - exp(mean over valid injected comparisons of the mean over pairs of ln(sub-block 21 of B / mean of B's sub-blocks 1 to 20)))",
                math.fsum(b), len(b), src, LAB_EXPL, n=len(b))


def med(v):
    return L.pct(sorted(v), 0.5)


def x5_scopes(sessions, kinds=("aa",)):
    """valid comparisons of the given kinds as (session, workload, usage label, (|e| SEQ, |e| RMIT, |e| DUET)), sessions in order, triples in file order"""
    out = []
    for s in sessions:
        for kind in kinds:                          # as in the locked analysis S6 (compute_metrics.py, choice 1): A/A comparisons first, then injected, each in file order
            for t in s["triples_built"]:
                if t["kind"] == kind and t["valid"]:
                    out.append((s["k"], t["workload"], t["usage"], tuple(abs(t["e"][lay]) for lay in ("SEQ", "RMIT", "DUET"))))
    return out


def x5_boot(rows, seed=None):
    """B_REPS replicates -> list of (SEQ/DUET, RMIT/DUET, SEQ/RMIT, ratio of sums SEQ/DUET); one fresh SplitMix64 per call"""
    ks = sorted({r[0] for r in rows})
    groups = [[r[3] for r in rows if r[0] == k] for k in ks]
    rng = L.SplitMix64(SEED if seed is None else seed)
    out = []
    for _ in range(B_REPS):
        x = [e for g in groups for e in (g if len(g) < 2 else [g[rng.randbelow(len(g))] for _i in range(len(g) - 1)])]
        s_, r_, d_ = (med([e[i] for e in x]) for i in range(3))
        out.append((s_ / d_, r_ / d_, s_ / r_, math.fsum(e[0] for e in x) / math.fsum(e[2] for e in x)))
    return out


def x5(out, ser, sessions, src, locked):
    rows_all = x5_scopes(sessions)
    scopes = [("all", rows_all)]
    for u in ("CÓ NGƯỜI", "NỀN BẬN", "YÊN", "KHÔNG RÕ"):
        scopes.append(("usage_" + u.replace(" ", "_"), [r for r in rows_all if r[2] == u]))
    for w in L.WORKLOADS:
        scopes.append((w, [r for r in rows_all if r[1] == w]))
    for name, rows in scopes:
        n = len(rows)
        out.add("x5_n_%s_%s" % (name, ser), n, "number of valid A/A comparisons in the scope", n, None, src, LAB_X5, n=n)
        if n < (1 if name in L.WORKLOADS or name == "all" else L.CLASS_MIN_AA):
            continue                                        # a machine state under 12 comparisons: n only
        m = [med([r[3][i] for r in rows]) for i in range(3)]
        for i, lay in enumerate(("seq", "rmit", "duet")):
            out.add("x5_median_abs_e_%s_%s_%s" % (lay, name, ser), m[i], "median of |e| of the valid A/A comparisons of the scope, %s (h02n1_lib.pct, level 0.5)" % lay.upper(), None, n, src, LAB_X5, n=n)
        if name in L.WORKLOADS:
            continue                                        # per workload: medians and n only
        boot = x5_boot(rows)
        which = [("seq_duet", 0, m[0] / m[2])] + ([("rmit_duet", 1, m[1] / m[2]), ("seq_rmit", 2, m[0] / m[1])] if name == "all" else [])
        for key, idx, val in which:
            vs = sorted(b[idx] for b in boot)
            lo, hi = L.pct(vs, 0.025), L.pct(vs, 0.975)
            out.add("x5_ratio_%s_%s_%s" % (key, name, ser), val, "ratio of two medians of |e|: " + key.replace("_", "/").upper(), None, n, src, LAB_X5, n=n)
            out.add("x5_ratio_%s_%s_%s_lo" % (key, name, ser), lo, "2.5 percentile of the %d replicate ratios (n_h - 1 draws per session, seed %d)" % (B_REPS, SEED), None, B_REPS, src, LAB_X5, n=n)
            out.add("x5_ratio_%s_%s_%s_hi" % (key, name, ser), hi, "97.5 percentile of the %d replicate ratios" % B_REPS, None, B_REPS, src, LAB_X5, n=n)
        cs = sorted(b[3] for b in boot)
        clo, chi = L.pct(cs, 0.025), L.pct(cs, 0.975)
        out.add("x5_control_ratio_of_sums_seq_duet_%s_%s_lo" % (name, ser), clo, "control: 2.5 percentile of the replicate ratios of the sums of |e|, SEQ/DUET, same draws", None, B_REPS, src, LAB_X5, n=n)
        out.add("x5_control_ratio_of_sums_seq_duet_%s_%s_hi" % (name, ser), chi, "control: 97.5 percentile of the same", None, B_REPS, src, LAB_X5, n=n)
        if name == "all":
            want = locked[ser]
            ok = round(clo, 4) == round(want[0], 4) and round(chi, 4) == round(want[1], 4)
            print("X5 control, %s, all A/A comparisons: ratio of sums, same draws [%.4f; %.4f]; locked 95%% interval of rho [%.4f; %.4f]: %s" % (ser, clo, chi, want[0], want[1], "EQUAL" if ok else "DIFFERENT"))
            if not ok:
                raise Refused("X5 control failed for the %s series: the same draws do not give the locked 95%% interval of rho" % ser)


def x5b(out, ser, sessions, src, lock):
    """X5b: blocks, analysis S6 and analysis S4 (omit one session), with the controls against the locked intervals of rho"""
    def check(label, clo, chi, lo_id, hi_id):
        want = (lock[lo_id], lock[hi_id])
        ok = all(abs(x - w) <= 1e-6 * max(1.0, abs(w)) for x, w in zip((clo, chi), want))
        print("X5b control, %s, %s: ratio of sums, same draws [%.4f; %.4f]; locked interval of rho (%s, %s) [%.4f; %.4f]: %s" % (label, ser, clo, chi, lo_id, hi_id, want[0], want[1], "EQUAL" if ok else "DIFFERENT"))
        if not ok:
            raise Refused("X5b control failed: %s, %s series" % (label, ser))

    def scope(name, rows, lo_id, hi_id, medians):
        n = len(rows)
        out.add("x5_n_%s_%s" % (name, ser), n, "number of comparisons in the scope", n, None, src, LAB_X5, n=n)
        if medians:
            m = [med([r[3][i] for r in rows]) for i in range(3)]
            for i, lay in enumerate(("seq", "rmit", "duet")):
                out.add("x5_median_abs_e_%s_%s_%s" % (lay, name, ser), m[i], "median of |e| of the comparisons of the scope, %s (h02n1_lib.pct, level 0.5)" % lay.upper(), None, n, src, LAB_X5, n=n)
        else:
            m = [med([r[3][i] for r in rows]) for i in range(3)]
        boot = x5_boot(rows)
        vs = sorted(b[0] for b in boot)
        out.add("x5_ratio_seq_duet_%s_%s" % (name, ser), m[0] / m[2], "ratio of two medians of |e|: SEQ/DUET", None, n, src, LAB_X5, n=n)
        out.add("x5_ratio_seq_duet_%s_%s_lo" % (name, ser), L.pct(vs, 0.025), "2.5 percentile of the %d replicate ratios (n_h - 1 draws per session, seed %d)" % (B_REPS, SEED), None, B_REPS, src, LAB_X5, n=n)
        out.add("x5_ratio_seq_duet_%s_%s_hi" % (name, ser), L.pct(vs, 0.975), "97.5 percentile of the %d replicate ratios" % B_REPS, None, B_REPS, src, LAB_X5, n=n)
        cs = sorted(b[3] for b in boot)
        clo, chi = L.pct(cs, 0.025 if lo_id.endswith("d95_lo_%s" % ser) else 0.0125), L.pct(cs, 0.975 if hi_id.endswith("d95_hi_%s" % ser) else 0.9875)
        out.add("x5_control_ratio_of_sums_seq_duet_%s_%s_lo" % (name, ser), clo, "control: lower percentile (level of the locked interval of rho) of the replicate ratios of the sums of |e|, SEQ/DUET, same draws", None, B_REPS, src, LAB_X5, n=n)
        out.add("x5_control_ratio_of_sums_seq_duet_%s_%s_hi" % (name, ser), chi, "control: upper percentile of the same", None, B_REPS, src, LAB_X5, n=n)
        check(name, clo, chi, lo_id, hi_id)

    aa = x5_scopes(sessions)
    if ser == "rep":
        for b, (k1, k2) in enumerate(((101, 106), (107, 112), (113, 118)), 1):
            scope("block%d" % b, [r for r in aa if k1 <= r[0] <= k2], "rep_block_%d_rho_adv_lo" % b, "rep_block_%d_rho_adv_hi" % b, True)
    scope("s6", x5_scopes(sessions, ("aa", "inj")), "s6_rho_seq_duet_d95_lo_%s" % ser, "s6_rho_seq_duet_d95_hi_%s" % ser, True)
    for k in sorted({r[0] for r in aa}):
        key = ("%02d" % k) if ser == "mac" else ("%d" % k)
        scope("s4_omit_%s" % key, [r for r in aa if r[0] != k], "s4_rho_without_session_%s_adv_lo_%s" % (key, ser), "s4_rho_without_session_%s_adv_hi_%s" % (key, ser), False)


def x5c(out, loaded, lock):
    """X5c: the comparison of the two series by medians (D of the ratio of two medians), with the control against the locked D intervals"""
    rows = {ser: x5_scopes(loaded[ser][0]) for ser in ("mac", "rep")}
    seeds = {"mac": SEED, "rep": SEED_REP}
    boots = {ser: x5_boot(rows[ser], seeds[ser]) for ser in rows}
    lr = {}
    for ser in rows:
        m = [med([r[3][i] for r in rows[ser]]) for i in range(3)]
        lr[ser] = math.log(m[0] / m[2])
    D = lr["rep"] - lr["mac"]
    dmed = sorted(math.log(b[0]) - math.log(a[0]) for a, b in zip(boots["mac"], boots["rep"]))
    dsum = sorted(math.log(b[3]) - math.log(a[3]) for a, b in zip(boots["mac"], boots["rep"]))
    src = "raw/sess_mac_* and raw_rep/sess_mac_*"
    n = len(rows["mac"]) + len(rows["rep"])
    out.add("x5_D_median_seq_duet", D, "D = ln(R_rep) - ln(R_main), R = ratio of two medians of |e|, SEQ/DUET, all valid A/A comparisons of a series; exploratory, does not decide whether the series differ", None, None, src, LAB_X5, n=n)
    for tag, (plo, phi), text in (("d975", (0.0125, 0.9875), "97.5%"), ("d95", (0.025, 0.975), "95%"), ("d94", (0.03, 0.97), "94%")):
        out.add("x5_D_median_seq_duet_%s_lo" % tag, L.pct(dmed, plo), "lower bound of the %s interval of D by medians: percentile %g of the %d D* = ln R*_rep,i - ln R*_main,i (seeds %d and %d)" % (text, plo * 100, B_REPS, SEED, SEED_REP), None, B_REPS, src, LAB_X5, n=n)
        out.add("x5_D_median_seq_duet_%s_hi" % tag, L.pct(dmed, phi), "upper bound of the %s interval of D by medians: percentile %g" % (text, phi * 100), None, B_REPS, src, LAB_X5, n=n)
    for tag, (plo, phi), lo_id, hi_id in (("d975", (0.0125, 0.9875), "rep_D_d975_lo", "rep_D_d975_hi"), ("d94", (0.03, 0.97), "rep_D_d94_lo", "rep_D_d94_hi")):
        clo, chi = L.pct(dsum, plo), L.pct(dsum, phi)
        out.add("x5_control_D_ratio_of_sums_%s_lo" % tag, clo, "control: lower bound of D by ratios of the sums of |e|, same draws", None, B_REPS, src, LAB_X5, n=n)
        out.add("x5_control_D_ratio_of_sums_%s_hi" % tag, chi, "control: upper bound of D by ratios of the sums of |e|, same draws", None, B_REPS, src, LAB_X5, n=n)
        want = (lock[lo_id], lock[hi_id])
        ok = all(abs(x - w) <= 1e-6 * max(1.0, abs(w)) for x, w in zip((clo, chi), want))
        print("X5c control, D by ratio of sums, %s level: [%.6f; %.6f]; locked D interval (%s, %s) [%.6f; %.6f]: %s" % (tag, clo, chi, lo_id, hi_id, want[0], want[1], "EQUAL" if ok else "DIFFERENT"))
        if not ok:
            raise Refused("X5c control failed at the %s level" % tag)


def locked_all(metrics_path, metrics_rep_path):
    """every id of the two locked result files, for the controls only"""
    lock = {}
    for path in (metrics_path, metrics_rep_path):
        with open(path, "rb") as f:
            lock.update({e["id"]: e["value"] for e in json.loads(f.read().decode("utf-8"))["metrics"]})
    return lock


def locked_rho_intervals(metrics_path, metrics_rep_path):
    """the locked 95% interval of rho of each series, for the X5 control only"""
    res = {}
    for ser, path in (("mac", metrics_path), ("rep", metrics_rep_path)):
        with open(path, "rb") as f:
            m = {e["id"]: e["value"] for e in json.loads(f.read().decode("utf-8"))["metrics"]}
        res[ser] = (m["rho_seq_duet_d95_lo_%s" % ser], m["rho_seq_duet_d95_hi_%s" % ser])
    return res


def rel(path):
    return os.path.relpath(path, os.path.dirname(os.path.dirname(TOPIC))).replace(os.sep, "/")


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=os.path.join(TOPIC, "02_experiments", "raw"))
    ap.add_argument("--raw-rep", default=os.path.join(TOPIC, "02_experiments", "raw_rep"))
    ap.add_argument("--out", default=os.path.join(HERE, "metrics_posthoc.json"))
    ap.add_argument("--metrics", default=os.path.join(HERE, "metrics.json"))
    ap.add_argument("--metrics-rep", default=os.path.join(HERE, "metrics_replication.json"))
    args = ap.parse_args(argv)
    try:
        out = Out()
        folders, loaded = {}, {}
        for ser, sub, src in SERIES:
            raw = args.raw if ser == "mac" else args.raw_rep
            names, sessions = load_series(raw)
            loaded[ser] = (sessions, src)
            folders[ser] = [{"name": n, "sha256sums_sha256": L.sha256_file(os.path.join(raw, n, "SHA256SUMS.txt"))} for n in names]
            x1_x2(out, ser, sessions, src)
            x3(out, ser, sessions, src)
            x4(out, ser, sessions, src)
        n_before_x5 = len(out.entries)
        locked = locked_rho_intervals(args.metrics, args.metrics_rep)
        for ser in ("mac", "rep"):
            x5(out, ser, loaded[ser][0], loaded[ser][1], locked)
        n_x5 = len(out.entries)
        lock_all = locked_all(args.metrics, args.metrics_rep)
        for ser in ("mac", "rep"):
            x5b(out, ser, loaded[ser][0], loaded[ser][1], lock_all)
        n_x5b = len(out.entries)
        x5c(out, loaded, lock_all)
        doc = {"script": "03_derived/compute_posthoc.py",
               "note": "Computed AFTER the locked results were seen. X1 and X2 describe the data; X3, X4 and X5 are exploratory (X5 chosen after the results were seen). "
                       "metrics.json and metrics_replication.json are not inputs, except that the X5 control compares with the locked 95% interval of rho and stores nothing from it.",
               "raw_folders_main": folders["mac"], "raw_folders_replication": folders["rep"], "metrics": out.entries}
        text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
        print("entries before X5: %d; before X5b: %d; before X5c: %d" % (n_before_x5, n_x5, n_x5b))
        for e in out.entries:
            print("%-60s %s" % (e["id"], e["value"] if not isinstance(e["value"], float) else repr(e["value"])))
        if os.path.exists(args.out):
            with open(args.out, "rb") as f:
                old_bytes = f.read()
            if old_bytes == text.encode("utf-8"):
                print("metrics_posthoc.json already present with identical content; nothing written")
                return 0
            old = json.loads(old_bytes.decode("utf-8"))
            k = len(old["metrics"])
            if not (old["metrics"] == out.entries[:k] and old["raw_folders_main"] == doc["raw_folders_main"] and old["raw_folders_replication"] == doc["raw_folders_replication"]):
                raise Refused("%s exists and its %d entries are not an unchanged prefix of the new entries; never overwritten" % (rel(args.out), k))
            L.write_text_lf(args.out, text)
            print("POSTHOC OK: %d entries (the %d old entries are identical, %d new) written to %s" % (len(out.entries), k, len(out.entries) - k, rel(args.out)))
            return 0
        L.write_text_lf(args.out, text)
        print("POSTHOC OK: %d entries written to %s" % (len(out.entries), rel(args.out)))
        return 0
    except Refused as r:
        print("POSTHOC REFUSED: %s" % r)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
