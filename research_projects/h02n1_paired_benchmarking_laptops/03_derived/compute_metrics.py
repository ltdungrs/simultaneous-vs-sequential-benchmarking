"""compute_metrics.py - every number of protocol_lock.md P1, from the raw folders (written BEFORE any data exist).

Reads 02_experiments/raw/ (counted sessions only; instrument-check and state folders are never used for a result) and writes
03_derived/metrics.json: a list of entries, each with id, value, formula, numerator, denominator, source_file, ddof (and the
interval bounds as entries of their own). Choices the protocol leaves open are fixed in ANALYSIS_CHOICES.md before data.

It REFUSES to run (exit 2, writes nothing) unless
  - the seven measurement scripts match SCRIPTS_SHA256.txt,
  - every folder under raw/ verifies (manifest hashes, the file set, 0 CR bytes, schema, ledger copy),
  - every machine that has sessions has met the stop rule (6 COMPLETE, or 8 STARTED, or 21 days, or the technical stop, or
    the machine's own ledger says so), and the Mac either has sessions or is excluded (3 counted IC runs, none passed),
  - metrics.json does not already exist with different content (the analysis is run once; a rerun must give the same bytes).
It computes nothing from the data of an instrument check. It has no randomness other than the fixed bootstrap seed.

Run:  python3 research_projects/h02n1_paired_benchmarking_laptops/03_derived/compute_metrics.py
Test-only flags: --raw DIR, --out FILE, --now-epoch-ns N, --boot-b N (the protocol value is 10000).
"""
import sys

sys.dont_write_bytecode = True

import argparse
import json
import math
import os
import re
import statistics
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "02_experiments", "scripts"))
import h02n1_lib as L  # noqa: E402

SESS_RE = re.compile(r"sess_([a-z0-9]+)_(\d+)_(\d{8}T\d{6}Z)")
TRUTH_INJ = math.log(L.INJECT_NUM / L.INJECT_DEN)           # ln(1.05)
USAGE_LABELS = ("YÊN", "CÓ NGƯỜI", "NỀN BẬN", "KHÔNG RÕ")
SPEC_CODES = ("V1", "V2", "V3", "V4", "V5", "V7")
DAY_NS = 86400 * L.SEC


class Refused(Exception):
    pass


# ------------------------------------------------------------------------------------------------ small statistics
def quartiles(values):
    s = sorted(values)
    return L.pct(s, 0.25), L.pct(s, 0.5), L.pct(s, 0.75)


def ranks(values):
    """Average ranks (ties share the mean of their positions)."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    r = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for q in range(i, j + 1):
            r[order[q]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return r


def spearman(x, y):
    """Spearman rank correlation (Pearson on average ranks); None when fewer than 3 observations or a constant column."""
    n = len(x)
    if n < 3:
        return None
    rx, ry = ranks(x), ranks(y)
    mx, my = L.mean(rx), L.mean(ry)
    sxy = math.fsum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = math.fsum((a - mx) ** 2 for a in rx)
    syy = math.fsum((b - my) ** 2 for b in ry)
    if sxx == 0 or syy == 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def boot_columns(groups, B, seed):
    """Bootstrap replicates of the column sums. groups: one list per session of equal-length tuples (one per triple). The draws
    are those of h02n1_lib.boot_replicate (n_h - 1 draws with replacement in a session of n_h >= 2 triples, the session kept
    whole when n_h < 2; the same triple for every column), from the same SplitMix64 stream, so that column 0 and column 2 of the
    primary pass reproduce h02n1_lib.bootstrap_ln_rho exactly."""
    rng = L.SplitMix64(seed)
    ncol = next((len(g[0]) for g in groups if g), 0)
    out = []
    for _ in range(B):
        sums = [0.0] * ncol
        for g in groups:
            n = len(g)
            if n < 2:
                for row in g:
                    for c in range(ncol):
                        sums[c] += row[c]
            else:
                for _i in range(n - 1):
                    row = g[rng.randbelow(n)]
                    for c in range(ncol):
                        sums[c] += row[c]
        out.append(sums)
    return out


def ln_ratio_sorted(reps, num_col, den_col, power=1.0):
    v = []
    for s in reps:
        a, b = s[num_col], s[den_col]
        if a > 0.0 and b > 0.0:
            v.append(power * math.log(a / b))
    v.sort()
    return v


def ratio_sorted(reps, num_col, den_col):
    """Replicates of a ratio on its own scale (kappa may be 0): a / b for every replicate with b > 0, ascending."""
    v = [s[num_col] / s[den_col] for s in reps if s[den_col] > 0.0]
    v.sort()
    return v


def interval_exp(sorted_ln, lo_p, hi_p):
    if not sorted_ln:
        return None, None
    return math.exp(L.pct(sorted_ln, lo_p)), math.exp(L.pct(sorted_ln, hi_p))


# ------------------------------------------------------------------------------------------------ reading the raw folders
def read_json(path):
    with open(path, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def load_session(folder):
    name = os.path.basename(folder)
    m = SESS_RE.fullmatch(name)
    sj = read_json(os.path.join(folder, "session.json"))
    triples, _ = L.read_jsonl(os.path.join(folder, "triples.jsonl"))
    trials, _ = L.read_jsonl(os.path.join(folder, "trials.jsonl"))
    diag, _ = L.read_jsonl(os.path.join(folder, "diag.jsonl"))
    ledger, _ = L.read_jsonl(os.path.join(folder, "ledger.jsonl"))
    by_triple = {}
    for t in trials:
        by_triple.setdefault(t.get("triple"), []).append(t)
    reads = {}
    for d in diag:
        reads.setdefault(d.get("triple"), {})[d.get("read")] = d
    return {"name": name, "machine": m.group(1), "k": int(m.group(2)), "sj": sj, "triples": triples, "trials": by_triple,
            "reads": reads, "ledger": ledger, "path": folder}


def na(v):
    return None if v in ("NA", None) else v


def usage_of(reads_of_triple):
    rows = reads_of_triple or {}
    idle = [na(rows.get(i, {}).get("idle_s")) for i in range(L.N_READS)]
    cpu = [na(rows.get(i, {}).get("other_cpu_pct_sum")) for i in range(L.N_READS)]
    return L.label_usage(idle, cpu)


def ln_walls(recs):
    return [math.log(r["wall_ns"]) for r in recs]


def comparisons_of(trials):
    """The three layouts' samples of one triple from its trial records (ok trials only).
    Returns dict with SEQ/RMIT lists of ln durations, RMIT pairs by block, DUET pairs by attempt, or None for a missing layout."""
    ok = [t for t in trials if t.get("status") == "ok" and t.get("wall_ns")]
    out = {"SEQ": None, "RMIT": None, "DUET_pairs": None}
    for lay in ("SEQ", "RMIT"):
        a = sorted((t for t in ok if t["layout"] == lay and t["side"] == "A"), key=lambda t: t["rep"])
        b = sorted((t for t in ok if t["layout"] == lay and t["side"] == "B"), key=lambda t: t["rep"])
        if len(a) == L.R_TRIALS and len(b) == L.R_TRIALS:
            out[lay] = {"A": a, "B": b}
    pairs = {}
    for t in ok:
        if t["layout"] == "DUET":
            pairs.setdefault(t["pair_attempt"], {})[t["side"]] = t
    out["DUET_pairs"] = [pairs[k] for k in sorted(pairs) if "A" in pairs[k] and "B" in pairs[k]]
    return out


def estimates_of(comp, kind):
    """Per-layout estimate dicts (theta, se, df, lo, hi) plus the S1 and S2 variants; each None when it cannot be formed."""
    est = {"SEQ": None, "RMIT": None, "DUET": None, "RMIT_PAIRED": None, "DUET_S2": None, "duet_skew_replaced": None}
    if comp["SEQ"]:
        est["SEQ"] = L.estimate_layout("SEQ", [t["wall_ns"] for t in comp["SEQ"]["A"]], [t["wall_ns"] for t in comp["SEQ"]["B"]])
    if comp["RMIT"]:
        a, b = [t["wall_ns"] for t in comp["RMIT"]["A"]], [t["wall_ns"] for t in comp["RMIT"]["B"]]
        est["RMIT"] = L.estimate_layout("RMIT", a, b)
        est["RMIT_PAIRED"] = L.estimate_layout("DUET", a, b)                      # S1: the paired estimator on the blocks
    pairs = comp["DUET_pairs"]
    good = [p for p in pairs if p["A"].get("skew_ok") and p["B"].get("skew_ok")][:L.R_TRIALS]
    if len(good) == L.R_TRIALS:
        est["DUET"] = L.estimate_layout("DUET", [p["A"]["wall_ns"] for p in good], [p["B"]["wall_ns"] for p in good])
    first10 = [p for p in pairs if p["A"]["pair_attempt"] < L.R_TRIALS]
    if len(first10) == L.R_TRIALS:                                                # S2: the first 10 attempts, whatever their skew
        est["DUET_S2"] = L.estimate_layout("DUET", [p["A"]["wall_ns"] for p in first10], [p["B"]["wall_ns"] for p in first10])
        est["duet_skew_replaced"] = sum(1 for p in first10 if not (p["A"].get("skew_ok") and p["B"].get("skew_ok")))
    return est


def cpu_frac_of(recs):
    v = [r["cpu_ns"] / r["wall_ns"] for r in recs if r.get("cpu_ns") is not None and r.get("wall_ns")]
    return L.mean(v) if v else None


def build_triples(sess):
    """One dict per line of triples.jsonl with everything the analyses need."""
    out = []
    for t in sess["triples"]:
        idx = t.get("triple")
        trials = sess["trials"].get(idx, [])
        comp = comparisons_of(trials)
        truth = 0.0 if t.get("kind") == "aa" else TRUTH_INJ
        est = estimates_of(comp, t.get("kind"))
        reasons = t.get("reasons") or []
        only_v3 = bool(reasons) and all(r.startswith("V3") for r in reasons)
        d = {"session": sess["k"], "index": idx, "kind": t.get("kind"), "workload": t.get("workload"), "valid": bool(t.get("valid")),
             "reasons": reasons, "only_v3": only_v3, "truth": truth, "est": est, "comp": comp,
             "usage": usage_of(sess["reads"].get(idx)), "skewed_pairs": t.get("duet_skewed_pairs", 0),
             "line": t}
        if d["valid"]:
            for lay in ("SEQ", "RMIT", "DUET"):
                if est[lay] is None:
                    raise Refused("session %d triple %s is marked valid but its %s data are incomplete in trials.jsonl" % (sess["k"], idx, lay))
            d["e"] = {lay: est[lay]["theta"] - truth for lay in ("SEQ", "RMIT", "DUET")}
            d["e_rmit_paired"] = est["RMIT_PAIRED"]["theta"] - truth
        d["late_pairs"] = sum(1 for p in comp["DUET_pairs"] if not (p["A"].get("skew_ok") and p["B"].get("skew_ok")))
        d["wall"] = {}
        for lay, key in (("SEQ", "SEQ"), ("RMIT", "RMIT")):
            if comp[key]:
                recs = comp[key]["A"] + comp[key]["B"]
                d["wall"][lay] = L.ns_to_s(max(r["parent_done_ns"] for r in recs) - min(r["parent_launch_ns"] for r in recs)) if all(
                    r.get("parent_done_ns") and r.get("parent_launch_ns") for r in recs) else None
        if comp["DUET_pairs"]:
            recs = [r for p in comp["DUET_pairs"] for r in (p["A"], p["B"])]
            d["wall"]["DUET"] = L.ns_to_s(max(r["parent_done_ns"] for r in recs) - min(r["parent_launch_ns"] for r in recs)) if all(
                r.get("parent_done_ns") and r.get("parent_launch_ns") for r in recs) else None
        out.append(d)
    return out


# ------------------------------------------------------------------------------------------------ stop rule and gates
def machine_stop(machine, sessions, ic_dirs, now_ns, started_ks):
    """(stopped, reason). The only ways a machine is stopped for the analysis are those of P:599-600 (6 COMPLETE sessions, 8 STARTED lines,
    21 days after the first counted session) and the NO-GO of P:575-577 (3 counted instrument checks, none passed, no session). A technical
    stop (P:604-605) is NOT a stop here: the one allowed fix and the measuring that follows it are still open, and P:454 allows no analysis
    in between. The reason text depends only on the data, never on the day of the run (the same raw data give the same bytes)."""
    if not sessions:
        n_fail = sum(1 for d in ic_dirs if not d["pass"])
        if len(ic_dirs) >= L.MAX_IC_COUNTED and n_fail == len(ic_dirs):
            return True, "excluded: %d counted instrument checks, none passed, no sessions" % len(ic_dirs)
        return False, "no sessions and not excluded"
    n_complete = sum(1 for s in sessions if s["sj"].get("status") == "COMPLETE")
    firsts = [s["sj"].get("start_epoch_ns") for s in sessions if s["sj"].get("start_epoch_ns")]
    first = min(firsts) if firsts else 0
    if n_complete >= L.TARGET_COMPLETE:
        return True, "%d COMPLETE sessions" % n_complete
    if len(started_ks) >= L.MAX_SESSIONS:
        return True, "%d sessions started" % len(started_ks)
    if first and now_ns - first > L.MAX_DAYS * DAY_NS:
        return True, "more than %d days since the first counted session" % L.MAX_DAYS
    return False, "%d COMPLETE of %d, %d started, fewer than %d days: the stop rule is not met (a technical stop is not a stop)" % (
        n_complete, L.TARGET_COMPLETE, len(started_ks), L.MAX_DAYS)


def void_session(raw, name, problems):
    """A folder that does not verify is an INTEGRITY-VOID session (P:450, P:585): none of its triples is read, its name and the first
    reasons are reported, and it still counts as a STARTED session. Only the folder name and what can still be read are used."""
    m = SESS_RE.fullmatch(name)
    if not m:
        raise Refused("folder %s: its name does not say machine and session number, so it cannot be attributed: %s" % (name, "; ".join(problems[:3])))
    sj_try = None
    try:
        sj_try = read_json(os.path.join(raw, name, "session.json"))
    except (OSError, ValueError, UnicodeDecodeError):
        pass
    ledger, _ = L.read_jsonl(os.path.join(raw, name, "ledger.jsonl"))
    sj = {"status": "INTEGRITY-VOID", "reason": "folder does not verify: " + "; ".join(problems[:3]), "valid_triples": 0,
          "start_epoch_ns": (sj_try or {}).get("start_epoch_ns") if isinstance(sj_try, dict) else None,
          "state_changed": (sj_try or {}).get("state_changed") if isinstance(sj_try, dict) else None, "truncated_lines": 0}
    return {"name": name, "machine": m.group(1), "k": int(m.group(2)), "sj": sj, "triples": [], "trials": {}, "reads": {}, "ledger": ledger,
            "path": os.path.join(raw, name)}


def gather_started(machine, sessions, raw):
    """Every session number the machine started, from the folders under raw/, the ledger copies inside them, the machine's own ledger and
    its staging folder: the program must see all of them (P:587-590 counts an interrupted session; P:154-155 forbids analysis while one runs)."""
    ks = {s["k"] for s in sessions}
    for s in sessions:
        ks |= {r.get("k") for r in s["ledger"] if r.get("event") == "STARTED" and r.get("k") is not None}
    rows = [r for r in L.ledger_read(machine) if r.get("event") == "STARTED" and r.get("k") is not None]
    ks |= {r["k"] for r in rows}
    root = L.staging_root()
    if os.path.isdir(root):
        for n in os.listdir(root):
            mm = SESS_RE.fullmatch(n)
            if mm and mm.group(1) == machine and os.path.isdir(os.path.join(root, n)):
                ks.add(int(mm.group(2)))
    return ks


def refused_rows(machine, sessions):
    """REFUSED lines found in the ledger copies inside the machine's session folders, each once (the copies are cumulative). Only data under
    raw/ is used, so the numbers do not depend on the host's own ledger. A refusal after the last session is in no copy and is not counted."""
    seen, out = set(), []
    pool = [r for s in sessions for r in s["ledger"]]
    for r in pool:
        if r.get("event") == "REFUSED":
            key = L.jdumps(r)
            if key not in seen:
                seen.add(key)
                out.append(r)
    return out


# ------------------------------------------------------------------------------------------------ the entries
class Out:
    def __init__(self):
        self.entries = []
        self.ids = set()

    def add(self, id_, value, formula, numerator=None, denominator=None, source_file="", ddof=None, **extra):
        if id_ in self.ids:
            raise Refused("duplicate metric id " + id_)
        self.ids.add(id_)
        e = {"id": id_, "value": value, "formula": formula, "numerator": numerator, "denominator": denominator,
             "source_file": source_file, "ddof": ddof}
        e.update(extra)
        self.entries.append(e)


def wilson_entries(out, base, k, n, formula, src, **extra):
    out.add(base, (k / n) if n else None, formula, k, n, src, None, **extra)
    if n:
        lo, hi = L.wilson(k, n)
        out.add(base + "_wilson_lo", lo, "Wilson 95%% lower bound of %s" % base, k, n, src, None, **extra)
        out.add(base + "_wilson_hi", hi, "Wilson 95%% upper bound of %s" % base, k, n, src, None, **extra)


def stats_entries(out, base, values, unit_formula, src, **extra):
    if values:
        q1, med, q3 = quartiles(values)
        out.add(base + "_median", med, "median (linear-interpolation quartile rule) of " + unit_formula, len(values), None, src, None, **extra)
        out.add(base + "_q1", q1, "first quartile of " + unit_formula, len(values), None, src, None, **extra)
        out.add(base + "_q3", q3, "third quartile of " + unit_formula, len(values), None, src, None, **extra)
    else:
        out.add(base + "_median", None, "no observations: " + unit_formula, 0, None, src, None, **extra)


def groups_of(triples, per_session_key, columns):
    """Bootstrap groups: one list per session (ascending k), triples in the order of triples.jsonl."""
    by = {}
    for t in triples:
        by.setdefault(t["session"], []).append(tuple(c(t) for c in columns))
    return [by[k] for k in sorted(by)]


def rho_block(out, mname, tag, num_label, den_label, groups, src, B, num_col, den_col, mac_primary=False, power=1.0, eq_bounds=False,
              exploratory=False, count_label=None):
    """Point value and bootstrap bounds of a ratio of two column sums; returns the sorted ln replicates (or None)."""
    n = sum(len(g) for g in groups)
    sa = sum(r[num_col] for g in groups for r in g)
    sb = sum(r[den_col] for g in groups for r in g)
    ex = {"exploratory": True} if exploratory else {}
    point = (sa / sb) ** power if n and sb > 0 and sa > 0 else None
    out.add("%s_%s" % (tag, mname), point, "ratio of %s to %s (sums over n valid A/A triples; the 1/n cancels)" % (num_label, den_label), sa, sb, src, None, n=n, **ex)
    if not n or sb <= 0 or sa <= 0:
        return None
    reps = boot_columns(groups, B, L.BOOT_SEED)
    lnv = ln_ratio_sorted(reps, num_col, den_col, power)
    if mac_primary or eq_bounds:
        ri = L.rho_intervals(lnv)
        out.add("%s_adv_lo_%s" % (tag, mname), ri["adv"][0], "lower end of the 97.5%% interval (percentile 1.25) of rho, n_h-1 bootstrap, B=%d, seed %d" % (B, L.BOOT_SEED), None, None, src, None, **ex)
        out.add("%s_adv_hi_%s" % (tag, mname), ri["adv"][1], "upper end of the 97.5% interval (percentile 98.75)", None, None, src, None, **ex)
        out.add("%s_eq_lo_%s" % (tag, mname), ri["eq"][0], "lower end of the 94% interval (percentile 3)", None, None, src, None, **ex)
        out.add("%s_eq_hi_%s" % (tag, mname), ri["eq"][1], "upper end of the 94% interval (percentile 97)", None, None, src, None, **ex)
    lo, hi = interval_exp(lnv, 0.025, 0.975)
    out.add("%s_d95_lo_%s" % (tag, mname), lo, "descriptive nominal 95% bootstrap interval, lower (percentile 2.5; coverage not simulated)", None, None, src, None, **ex)
    out.add("%s_d95_hi_%s" % (tag, mname), hi, "descriptive nominal 95% bootstrap interval, upper (percentile 97.5)", None, None, src, None, **ex)
    return lnv


def analyse_machine(out, m, sessions, now_ns, B, exploratory):
    """All entries of one machine. Sessions are those of this machine, packaged folders only."""
    ex = {"exploratory": True} if exploratory else {}
    sessions = sorted(sessions, key=lambda s: s["k"])
    src_s = "raw/sess_%s_*/session.json" % m
    src_t = "raw/sess_%s_*/{triples,trials,diag}.jsonl" % m
    # ---- counts of sessions
    counted = [s for s in sessions if s["sj"].get("status") != "INTEGRITY-VOID"]
    for st in ("COMPLETE", "PARTIAL", "INTEGRITY-VOID"):
        named = {"sessions": ["%s: %s" % (s["name"], s["sj"].get("reason", "")) for s in sessions if s["sj"].get("status") == st]} if st == "INTEGRITY-VOID" else {}
        out.add("n_sessions_%s_%s" % (st.lower().replace("-", "_"), m), sum(1 for s in sessions if s["sj"].get("status") == st),
                "number of session folders with status " + st + (" (names and reasons in the field 'sessions'; none of their triples is used)" if named else ""),
                None, len(sessions), src_s, None, **named, **ex)
    out.add("n_sessions_started_%s" % m, len(sessions), "number of session folders (STARTED lines that reached raw/)", None, None, src_s, None, **ex)
    for reason in sorted({s["sj"].get("reason") for s in sessions if s["sj"].get("status") == "PARTIAL"}):
        out.add("n_sessions_partial_%s_%s" % (reason.lower(), m), sum(1 for s in sessions if s["sj"].get("status") == "PARTIAL" and s["sj"].get("reason") == reason),
                "number of PARTIAL sessions with reason " + reason, None, None, src_s, None, **ex)
    out.add("n_truncated_lines_%s" % m, sum(int(s["sj"].get("truncated_lines", 0) or 0) for s in sessions), "number of cut last lines counted in session.json", None, None, src_s, None, **ex)
    triples = []
    for s in counted:
        triples += build_triples(s)
    out.add("n_triples_run_%s" % m, len(triples), "lines of triples.jsonl of the sessions that are not INTEGRITY-VOID", None, None, src_t, None, **ex)
    valid = [t for t in triples if t["valid"]]
    aa = [t for t in valid if t["kind"] == "aa"]
    inj = [t for t in valid if t["kind"] == "inj"]
    out.add("n_triples_valid_%s" % m, len(valid), "triples with valid = true", len(valid), len(triples), src_t, None, **ex)
    out.add("n_aa_valid_%s" % m, len(aa), "valid A/A triples (the analysis sample)", None, None, src_t, None, **ex)
    out.add("n_inj_valid_%s" % m, len(inj), "valid injected-5% triples", None, None, src_t, None, **ex)
    for code in SPEC_CODES:
        out.add("n_void_%s_%s" % (code.lower(), m), sum(1 for t in triples if (not t["valid"]) and any(r.startswith(code) for r in t["reasons"])),
                "triples not valid whose reasons include " + code, None, len(triples), src_t, None, **ex)
    out.add("n_duet_skewed_pairs_%s" % m, sum(t["late_pairs"] for t in triples), "DUET pair attempts (both trials finished) that started more than 40 ms apart, counted from trials.jsonl, every triple of the sessions that are not INTEGRITY-VOID, valid or not", None, None, src_t, None, **ex)
    rr = refused_rows(m, sessions)
    for kind in ("method", "precondition"):
        out.add("n_refused_%s_%s" % (kind, m), sum(1 for r in rr if r.get("type") == kind), "REFUSED lines of type %s in the ledger copies under raw/ (REFUSED is one of the four session states; it has no folder)" % kind, None, len(rr), "raw/sess_%s_*/ledger.jsonl" % m, None, **ex)
    for lab in USAGE_LABELS:
        out.add("n_duet_skewed_pairs_usage_%s_%s" % (lab.replace(" ", "_"), m), sum(t["late_pairs"] for t in triples if t["usage"] == lab), "DUET pair attempts that started more than 40 ms apart, every triple (valid or not) with usage label " + lab + "; the four labels add up to n_duet_skewed_pairs", None, None, src_t, None, **ex)
        out.add("n_triples_usage_%s_%s" % (lab.replace(" ", "_"), m), sum(1 for t in valid if t["usage"] == lab), "valid triples with usage label " + lab, None, len(valid), src_t, None, **ex)
        out.add("n_aa_usage_%s_%s" % (lab.replace(" ", "_"), m), sum(1 for t in aa if t["usage"] == lab), "valid A/A triples with usage label " + lab, None, len(aa), src_t, None, **ex)
        reps = [t["est"]["duet_skew_replaced"] for t in valid if t["usage"] == lab and t["est"]["duet_skew_replaced"] is not None]
        out.add("n_duet_replaced_pairs_usage_%s_%s" % (lab.replace(" ", "_"), m), sum(reps), "DUET pairs among the first 10 attempts that were skewed (replaced in the main analysis), valid triples with label " + lab, None, len(reps), src_t, None, **ex)
    out.add("n_duet_replaced_pairs_%s" % m, sum(t["est"]["duet_skew_replaced"] or 0 for t in valid), "DUET pairs among the first 10 attempts that were skewed, valid triples", None, None, src_t, None, **ex)
    # ---- MAE, RMSE
    n = len(aa)
    for lay in ("SEQ", "RMIT", "DUET"):
        es = [t["e"][lay] for t in aa]
        out.add("mae_%s_%s" % (lay.lower(), m), (math.fsum(abs(e) for e in es) / n) if n else None, "MAE = (1/n) sum |e|, e = theta_hat - truth (log scale), valid A/A triples", math.fsum(abs(e) for e in es), n, src_t, 0, **ex)
        out.add("rmse_%s_%s" % (lay.lower(), m), (math.sqrt(math.fsum(e * e for e in es) / n)) if n else None, "RMSE = sqrt((1/n) sum e^2), valid A/A triples", math.fsum(e * e for e in es), n, src_t, 0, **ex)
    # ---- primary rho and the other ratios from ONE bootstrap pass (same draws)
    cols = [lambda t: abs(t["e"]["SEQ"]), lambda t: abs(t["e"]["RMIT"]), lambda t: abs(t["e"]["DUET"]), lambda t: abs(t["e_rmit_paired"]),
            lambda t: t["e"]["SEQ"] ** 2, lambda t: t["e"]["DUET"] ** 2,
            lambda t: t["est"]["DUET"]["se"] ** 2 * L.R_TRIALS, lambda t: _s2xy(t, "DUET"),
            lambda t: t["est"]["RMIT_PAIRED"]["se"] ** 2 * L.R_TRIALS, lambda t: _s2xy(t, "RMIT")]
    groups = groups_of(aa, "session", cols)
    lnv = None
    label = "KHÔNG ĐỦ DỮ LIỆU"
    if aa:
        lnv_chk = L.bootstrap_ln_rho([[(r[0], r[2]) for r in g] for g in groups], B=B)
        reps = boot_columns(groups, B, L.BOOT_SEED)
        lnv = ln_ratio_sorted(reps, 0, 2)
        if lnv != lnv_chk:
            raise Refused("internal check failed: the bootstrap of compute_metrics.py differs from h02n1_lib.bootstrap_ln_rho")
        rho_pt = L.rho_of([abs(t["e"]["SEQ"]) for t in aa], [abs(t["e"]["DUET"]) for t in aa]) if sum(abs(t["e"]["DUET"]) for t in aa) > 0 else None
        out.add("rho_seq_duet_%s" % m, rho_pt, "rho = MAE_SEQ / MAE_DUET (valid A/A triples; n in both)", math.fsum(abs(t["e"]["SEQ"]) for t in aa), math.fsum(abs(t["e"]["DUET"]) for t in aa), src_t, None, n=n, **ex)
        ri = L.rho_intervals(lnv)
        for key, nm, pl, ph in (("adv", "adv", "1.25", "98.75"), ("eq", "eq", "3", "97")):
            out.add("rho_seq_duet_%s_lo_%s" % (nm, m), ri[key][0], "lower end of the %s interval of ln rho* (percentile %s), n_h-1 bootstrap, B=%d, seed %d" % ("97.5%" if nm == "adv" else "94%", pl, B, L.BOOT_SEED), None, None, src_t, None, **ex)
            out.add("rho_seq_duet_%s_hi_%s" % (nm, m), ri[key][1], "upper end (percentile %s)" % ph, None, None, src_t, None, **ex)
        out.add("rho_seq_duet_d95_lo_%s" % m, ri["d95"][0], "descriptive 95% interval, lower", None, None, src_t, None, **ex)
        out.add("rho_seq_duet_d95_hi_%s" % m, ri["d95"][1], "descriptive 95% interval, upper", None, None, src_t, None, **ex)
        label = L.label_machine(n, ri["adv"], ri["eq"])
    else:
        out.add("rho_seq_duet_%s" % m, None, "no valid A/A triple", 0, 0, src_t, None, n=0, **ex)
    out.add("label_%s" % m, label, "label of the machine: KHÔNG ĐỦ DỮ LIỆU if n < 48, else EQ, ADV, REV, INC in that order", n, L.MIN_AA_FOR_LABEL, src_t, None, outcome=L.outcome_of_label(label), **ex)
    if aa:
        for tag, nl, dl, nc, dc in (("rho_rmit_duet", "MAE_RMIT", "MAE_DUET", 1, 2), ("rho_seq_rmit", "MAE_SEQ", "MAE_RMIT", 0, 1)):
            pt = (sum(r[nc] for g in groups for r in g) / sum(r[dc] for g in groups for r in g)) if sum(r[dc] for g in groups for r in g) > 0 else None
            out.add("%s_%s" % (tag, m), pt, "ratio %s / %s" % (nl, dl), sum(r[nc] for g in groups for r in g), sum(r[dc] for g in groups for r in g), src_t, None, n=n, **ex)
            lv = ln_ratio_sorted(reps, nc, dc)
            lo, hi = interval_exp(lv, 0.025, 0.975)
            out.add("%s_d95_lo_%s" % (tag, m), lo, "descriptive nominal 95% bootstrap interval (same draws as the primary rho), lower", None, None, src_t, None, **ex)
            out.add("%s_d95_hi_%s" % (tag, m), hi, "descriptive nominal 95% bootstrap interval, upper", None, None, src_t, None, **ex)
        # S1 (RMIT estimated pairwise inside the blocks) and S5 (RMSE instead of MAE)
        for tag, nl, dl, nc, dc, pw in (("s1_rho_rmitpaired_duet", "MAE_RMIT(paired in block)", "MAE_DUET", 3, 2, 1.0), ("s1_rho_seq_rmitpaired", "MAE_SEQ", "MAE_RMIT(paired in block)", 0, 3, 1.0),
                                        ("s5_rho_rmse_seq_duet", "RMSE_SEQ", "RMSE_DUET", 4, 5, 0.5)):
            sa, sb = sum(r[nc] for g in groups for r in g), sum(r[dc] for g in groups for r in g)
            out.add("%s_%s" % (tag, m), ((sa / sb) ** pw) if sa > 0 and sb > 0 else None, "ratio %s / %s" % (nl, dl), sa, sb, src_t, 0 if pw == 0.5 else None, n=n, **ex)
            lv = ln_ratio_sorted(reps, nc, dc, pw)
            lo, hi = interval_exp(lv, 0.025, 0.975)
            out.add("%s_d95_lo_%s" % (tag, m), lo, "descriptive nominal 95% bootstrap interval, lower (same draws)", None, None, src_t, None, **ex)
            out.add("%s_d95_hi_%s" % (tag, m), hi, "descriptive nominal 95% bootstrap interval, upper", None, None, src_t, None, **ex)
        # kappa (DUET and RMIT blocks)
        for tag, c_num, c_den, what in (("kappa_duet", 6, 7, "DUET pairs"), ("kappa_rmit", 8, 9, "RMIT blocks, paired within a block")):
            sa, sb = sum(r[c_num] for g in groups for r in g), sum(r[c_den] for g in groups for r in g)
            out.add("%s_%s" % (tag, m), (sa / sb) if sb > 0 else None, "kappa = sum s2_d / sum (s2_x + s2_y) over valid A/A triples, %s, ddof = 1 in every s2" % what, sa, sb, src_t, 1, n=n, **ex)
            lv = ratio_sorted(reps, c_num, c_den)
            lo, hi = (L.pct(lv, 0.025), L.pct(lv, 0.975)) if lv else (None, None)
            out.add("%s_d95_lo_%s" % (tag, m), lo, "descriptive nominal 95% bootstrap interval of kappa, lower", None, None, src_t, None, **ex)
            out.add("%s_d95_hi_%s" % (tag, m), hi, "descriptive nominal 95% bootstrap interval of kappa, upper", None, None, src_t, None, **ex)
            if lo is not None:
                kl = "triệt" if hi < 1 else ("giành nhau" if lo > 1 else "không thấy bằng chứng triệt")
                out.add("%s_label_%s" % (tag, m), kl, "descriptive label: 'triệt' if the upper end is below 1, 'giành nhau' if the lower end is above 1, else 'không thấy bằng chứng triệt'", None, None, src_t, None, **ex)
    # ---- coverage, false alarms, detection (95% t intervals of each comparison)
    def stat_counts(selection, truth_of, mode):
        res = {}
        for lay in ("SEQ", "RMIT", "DUET"):
            k = 0
            for t in selection:
                e = t["est"][lay]
                if mode == "fa":
                    k += 1 if (e["lo"] > 0 or e["hi"] < 0) else 0
                elif mode == "cov":
                    k += 1 if (e["lo"] <= t["truth"] <= e["hi"]) else 0
                else:
                    k += 1 if e["lo"] > 0 else 0
            res[lay] = k
        return res
    fa, cov, det = stat_counts(aa, None, "fa"), stat_counts(aa + inj, None, "cov"), stat_counts(inj, None, "det")
    for lay in ("SEQ", "RMIT", "DUET"):
        wilson_entries(out, "fpr_%s_%s" % (lay.lower(), m), fa[lay], len(aa), "false-alarm rate: A/A comparisons whose 95% t interval excludes 0, over A/A comparisons", src_t, **ex)
        wilson_entries(out, "coverage_%s_%s" % (lay.lower(), m), cov[lay], len(aa) + len(inj), "coverage: comparisons (A/A and injected) whose 95% t interval contains the truth, over all comparisons", src_t, **ex)
        wilson_entries(out, "detect_%s_%s" % (lay.lower(), m), det[lay], len(inj), "detection: injected comparisons whose 95% interval has a lower end above 0, over injected comparisons", src_t, **ex)
        # smallest slowdown seen
        vals = [math.exp(L.t_quantile(0.975, t["est"][lay]["df"]) * t["est"][lay]["se"]) - 1.0 for t in valid]
        stats_entries(out, "mds_%s_%s" % (lay.lower(), m), vals, "exp(t(0.975, df) * SE) - 1 of the valid comparisons", src_t, **ex)
        stats_entries(out, "walltime_%s_%s" % (lay.lower(), m), [t["wall"][lay] for t in valid if t["wall"].get(lay) is not None], "seconds from the first launch to the last result of the comparison", src_t, **ex)
        # bias of the injected pair
        es = [t["e"][lay] for t in inj]
        if len(es) >= 2:
            mean_e, sd = L.mean(es), statistics.stdev(es)
            half = L.t_quantile(0.975, len(es) - 1) * sd / math.sqrt(len(es))
            out.add("bias_inj_%s_%s" % (lay.lower(), m), mean_e, "mean error of the injected comparisons (log scale)", math.fsum(es), len(es), src_t, 1, **ex)
            out.add("bias_inj_t95_lo_%s_%s" % (lay.lower(), m), mean_e - half, "t interval, lower, df = n - 1", None, None, src_t, 1, **ex)
            out.add("bias_inj_t95_hi_%s_%s" % (lay.lower(), m), mean_e + half, "t interval, upper", None, None, src_t, 1, **ex)
            for w in L.WORKLOADS:
                ew = [t["e"][lay] for t in inj if t["workload"] == w]
                if len(ew) >= 2:
                    me, sdw = L.mean(ew), statistics.stdev(ew)
                    hw = L.t_quantile(0.975, len(ew) - 1) * sdw / math.sqrt(len(ew))
                    out.add("bias_inj_%s_%s_%s" % (lay.lower(), w, m), me, "mean error of the injected comparisons of workload " + w, math.fsum(ew), len(ew), src_t, 1, **ex)
                    out.add("bias_inj_t95_lo_%s_%s_%s" % (lay.lower(), w, m), me - hw, "t interval, lower", None, None, src_t, 1, **ex)
                    out.add("bias_inj_t95_hi_%s_%s_%s" % (lay.lower(), w, m), me + hw, "t interval, upper", None, None, src_t, 1, **ex)
        else:
            out.add("bias_inj_%s_%s" % (lay.lower(), m), None, "fewer than 2 injected comparisons", None, len(es), src_t, 1, **ex)
        # rank correlation of |e| with 1 - cpu_frac (one number per comparison: mean cpu_frac of its trials)
        xs, ys = [], []
        for t in aa:
            recs = ([r for p in _used_pairs(t) for r in (p["A"], p["B"])] if lay == "DUET" else (t["comp"][lay]["A"] + t["comp"][lay]["B"]))
            cf = cpu_frac_of(recs)
            if cf is not None:
                xs.append(abs(t["e"][lay]))
                ys.append(1.0 - cf)
        out.add("spearman_abs_e_idle_%s_%s" % (lay.lower(), m), spearman(xs, ys), "Spearman rank correlation (average ranks) between |e| and 1 - cpu_frac, cpu_frac = mean(cpu_ns / wall_ns) over the trials of the comparison", None, len(xs), src_t, None, **ex)
    # DUET: by position of the pair (first or second GO)
    for pos in ("first", "second"):
        xs, ys = [], []
        for t in aa:
            vals = []
            for p in _used_pairs(t):
                a, b = p["A"], p["B"]
                first, second = (a, b) if (a.get("parent_go_ns") or 0) <= (b.get("parent_go_ns") or 0) else (b, a)
                r = first if pos == "first" else second
                if r.get("cpu_ns") is not None and r.get("wall_ns"):
                    vals.append(r["cpu_ns"] / r["wall_ns"])
            if vals:
                xs.append(abs(t["e"]["DUET"]))
                ys.append(1.0 - L.mean(vals))
        out.add("spearman_abs_e_idle_duet_pos_%s_%s" % (pos, m), spearman(xs, ys), "Spearman between |e_DUET| and 1 - mean cpu_frac of the side that received GO %s, over the pairs used" % pos, None, len(xs), src_t, None, **ex)
    # ---- secondary rho by usage label, by workload (counts only below 12 A/A triples for a label)
    if aa:
        for lab in USAGE_LABELS:
            sel = [t for t in aa if t["usage"] == lab]
            ids = lab.replace(" ", "_")
            if len(sel) < L.CLASS_MIN_AA:
                out.add("rho_usage_%s_%s" % (ids, m), None, "fewer than %d valid A/A triples in the group: only the count is reported" % L.CLASS_MIN_AA, None, None, src_t, None, n=len(sel), **ex)
                continue
            g = groups_of(sel, "session", [lambda t: abs(t["e"]["SEQ"]), lambda t: abs(t["e"]["DUET"])])
            rho_block(out, m, "rho_usage_" + ids, "MAE_SEQ", "MAE_DUET", g, src_t, B, 0, 1, exploratory=exploratory)
        for w in L.WORKLOADS:
            sel = [t for t in aa if t["workload"] == w]
            if sel:
                g = groups_of(sel, "session", [lambda t: abs(t["e"]["SEQ"]), lambda t: abs(t["e"]["DUET"])])
                rho_block(out, m, "rho_workload_" + w, "MAE_SEQ", "MAE_DUET", g, src_t, B, 0, 1, exploratory=exploratory)
    # ---- S2: first 10 DUET attempts whatever the skew, triples voided only by V3 included
    s2 = [t for t in triples if t["kind"] == "aa" and (t["valid"] or t["only_v3"]) and t["est"]["SEQ"] and t["est"]["RMIT"] and t["est"]["DUET_S2"]]
    out.add("s2_n_aa_%s" % m, len(s2), "A/A triples usable for S2: valid, or voided by V3 only, with SEQ and the first 10 DUET attempts complete", None, None, src_t, None, **ex)
    out.add("s2_n_v3_voided_%s" % m, sum(1 for t in s2 if not t["valid"]), "of which voided by V3", None, None, src_t, None, **ex)
    if s2:
        g = groups_of(s2, "session", [lambda t: abs(t["est"]["SEQ"]["theta"]), lambda t: abs(t["est"]["DUET_S2"]["theta"])])
        rho_block(out, m, "s2_rho_seq_duet", "MAE_SEQ", "MAE_DUET (first 10 attempts)", g, src_t, B, 0, 1, exploratory=exploratory)
    # ---- S3: drop the sessions flagged state_changed = 1
    keep = [t for t in aa if next(s for s in sessions if s["k"] == t["session"])["sj"].get("state_changed") != 1]
    out.add("s3_n_aa_%s" % m, len(keep), "valid A/A triples in sessions without state_changed = 1", None, len(aa), src_t, None, **ex)
    if keep:
        g = groups_of(keep, "session", [lambda t: abs(t["e"]["SEQ"]), lambda t: abs(t["e"]["DUET"])])
        lv3 = rho_block(out, m, "s3_rho_seq_duet", "MAE_SEQ", "MAE_DUET", g, src_t, B, 0, 1, mac_primary=True, exploratory=exploratory)
        if lv3:
            ri3 = L.rho_intervals(lv3)
            out.add("s3_label_%s" % m, L.label_machine(len(keep), ri3["adv"], ri3["eq"]), "label of the machine without the flagged sessions", len(keep), None, src_t, None, **ex)
    # ---- S4: leave one session out
    for s in sessions:
        sel = [t for t in aa if t["session"] != s["k"]]
        if sel:
            g = groups_of(sel, "session", [lambda t: abs(t["e"]["SEQ"]), lambda t: abs(t["e"]["DUET"])])
            lv = rho_block(out, m, "s4_rho_without_session_%02d" % s["k"], "MAE_SEQ", "MAE_DUET", g, src_t, B, 0, 1, mac_primary=True, exploratory=exploratory)
            if lv:
                ri = L.rho_intervals(lv)
                out.add("s4_label_without_session_%02d_%s" % (s["k"], m), L.label_machine(len(sel), ri["adv"], ri["eq"]), "label of the machine without session %d" % s["k"], len(sel), None, src_t, None, **ex)
    # ---- S6: A/A and injected pairs pooled
    allv = aa + inj                                                   # A/A triples first, then injected, each in file order (choice 1)
    if allv:
        g = groups_of(allv, "session", [lambda t: abs(t["e"]["SEQ"]), lambda t: abs(t["e"]["DUET"])])
        rho_block(out, m, "s6_rho_seq_duet", "sum |e_SEQ|", "sum |e_DUET|", g, src_t, B, 0, 1, exploratory=exploratory)
    # ---- state and hours
    out.add("state_n_changed_sessions_%s" % m, sum(1 for s in sessions if s["sj"].get("state_changed") == 1), "sessions with state_changed = 1", None, len(sessions), src_s, None, **ex)
    used_ids = {}
    for cls in sorted({str(s["sj"].get("state_class", "NA")) for s in sessions}):
        base_id = re.sub(r"[^A-Za-z0-9]+", "_", cls).strip("_")
        if base_id in used_ids:
            base_id = "%s_%s" % (base_id, L.sha256_bytes(cls.encode("utf-8"))[:8])
        used_ids[base_id] = cls
        out.add("state_class_%s_%s" % (base_id, m), sum(1 for s in sessions if str(s["sj"].get("state_class", "NA")) == cls), "sessions with state class: " + cls, None, len(sessions), src_s, None, state_class=cls, **ex)
    hours = math.fsum(max(0, (s["sj"].get("end_epoch_ns") or 0) - (s["sj"].get("start_epoch_ns") or 0)) / 3.6e12 for s in sessions)
    out.add("hours_sessions_%s" % m, hours, "machine hours of the sessions, from the STARTED line to the last checkpoint (end_epoch_ns - start_epoch_ns)", None, None, src_s, None, **ex)
    return label


def _used_pairs(t):
    """The DUET pairs of the main analysis: the first 10 attempts that started within 40 ms of each other."""
    return [p for p in t["comp"]["DUET_pairs"] if p["A"].get("skew_ok") and p["B"].get("skew_ok")][:L.R_TRIALS]


def _s2xy(t, which):
    """s2_x + s2_y (ddof = 1, over the 10 trials of each side) of the comparison, for kappa."""
    comp = t["comp"]
    if which == "DUET":
        pairs = _used_pairs(t)
        x = [math.log(p["A"]["wall_ns"]) for p in pairs]
        y = [math.log(p["B"]["wall_ns"]) for p in pairs]
    else:
        x = [math.log(r["wall_ns"]) for r in comp["RMIT"]["A"]]
        y = [math.log(r["wall_ns"]) for r in comp["RMIT"]["B"]]
    return L.var1(x) + L.var1(y)


# ------------------------------------------------------------------------------------------------ main
def run(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=None)
    ap.add_argument("--out", default=os.path.join(HERE, "metrics.json"))
    ap.add_argument("--now-epoch-ns", type=int, default=None)
    ap.add_argument("--boot-b", type=int, default=L.BOOT_B)
    args = ap.parse_args(argv)
    raw = args.raw or L.raw_dir()
    now_ns = args.now_epoch_ns if args.now_epoch_ns is not None else time.time_ns()
    try:
        ok, total, problems = L.scripts_lock_report()
        if ok != total or problems:
            raise Refused("the seven measurement scripts do not match SCRIPTS_SHA256.txt: " + "; ".join(problems))
        names = sorted(n for n in os.listdir(raw) if os.path.isdir(os.path.join(raw, n)) and L.folder_kind(n)) if os.path.isdir(raw) else []
        cur = L.lock_read()
        if cur and L.pid_alive(cur.get("pid")) and cur.get("pid") != os.getpid():
            raise Refused("a measurement is running (pid %s, %s): no analysis during a session (P:154-155)" % (cur.get("pid"), cur.get("kind")))
        sess_all, ic_dirs, verifies = [], [], {}
        for n in names:
            pr, _info = L.verify_folder(os.path.join(raw, n))
            verifies[n] = not pr
            if n.startswith("sess_"):
                if pr:
                    sess_all.append(void_session(raw, n, pr))
                else:
                    sess_all.append(load_session(os.path.join(raw, n)))
            elif pr:
                raise Refused("%s does not verify (an instrument-check or state folder; the protocol does not say what to do, so the run is refused): %s" % (n, "; ".join(pr[:3])))
            elif n.startswith("ic_"):
                ir = read_json(os.path.join(raw, n, "ic_result.json"))
                ic_dirs.append({"name": n, "machine": ir.get("machine"), "pass": bool(ir.get("pass"))})
        machines = sorted({s["machine"] for s in sess_all})
        if "mac" not in machines:
            machines = ["mac"] + machines
        stop_info = {}
        for m in machines:
            ms = [s for s in sess_all if s["machine"] == m]
            icm = [d for d in ic_dirs if d["machine"] == m]
            started = gather_started(m, ms, raw)
            missing = sorted(started - {s["k"] for s in ms})
            if missing:
                raise Refused("machine %s: session(s) %s have a STARTED line or a staging folder but no folder under raw/ (an interrupted session is packaged by "
                              "04_verify_raw.py --recover; a lost folder is restored from git); the analysis needs every session" % (m, ", ".join(str(k) for k in missing)))
            stopped, why = machine_stop(m, ms, icm, now_ns, started)
            if not stopped:
                raise Refused("machine %s has not met the stop rule: %s" % (m, why))
            stop_info[m] = why
        out = Out()
        labels = {}
        for m in machines:
            ms = [s for s in sess_all if s["machine"] == m]
            labels[m] = analyse_machine(out, m, ms, now_ns, args.boot_b, exploratory=(m != "mac"))
        mac_label = labels.get("mac", "KHÔNG ĐỦ DỮ LIỆU")
        out.add("outcome_study", L.outcome_of_label(mac_label), "outcome of the study, decided by the label of the Mac alone (R-A ADV, R-B REV, R-C EQ, R-D INC or not enough data)", None, None, "label_mac", None, mac_label=mac_label)
        doc = {"script": "03_derived/compute_metrics.py", "bootstrap": {"B": args.boot_b, "seed": L.BOOT_SEED, "rule": "n_h - 1 draws with replacement per session"},
               "stop": stop_info, "raw_folders": [{"name": n, "verifies": verifies[n], "sha256sums_sha256": (L.sha256_file(os.path.join(raw, n, "SHA256SUMS.txt")) if os.path.exists(os.path.join(raw, n, "SHA256SUMS.txt")) else None)} for n in names],
               "metrics": out.entries}
        text = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=False) + "\n"
        if os.path.exists(args.out):
            with open(args.out, "rb") as f:
                if f.read() != text.encode("utf-8"):
                    raise Refused("%s exists with different content; the analysis is run once and never overwritten" % args.out)
            print("metrics.json already present with identical content; nothing written")
            return 0
        L.write_text_lf(args.out, text)
        print("COMPUTE OK: %d metrics written to %s; outcome %s (Mac label %s)" % (len(out.entries), args.out, L.outcome_of_label(mac_label), mac_label))
        return 0
    except Refused as r:
        print("COMPUTE REFUSED: %s" % r)
        return 2


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
