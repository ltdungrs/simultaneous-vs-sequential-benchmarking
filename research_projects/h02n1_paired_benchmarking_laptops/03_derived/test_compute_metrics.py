"""test_compute_metrics.py - tests of compute_metrics.py on SYNTHETIC PLACEHOLDER data only (nothing measured, no instrument-check data).

The raw folders are built in a temporary directory by a small generator that sets every error theta_hat - truth to a chosen
value, so that each expected number is known by construction (and, where a bootstrap is involved, is recomputed from the
construction with the reviewed functions of h02n1_lib.py). The tests also check the refusals.
Run:  python3 research_projects/h02n1_paired_benchmarking_laptops/03_derived/test_compute_metrics.py     (about one to two minutes)
"""
import sys

sys.dont_write_bytecode = True

import json
import math
import os
import shutil
import statistics
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compute_metrics as cm  # noqa: E402

L = cm.L
FAILS = []
N = [0]
W0 = 10**12
JIT = [-0.01, 0.01] * 5
T0 = 1_900_000_000 * 10**9
DAY = 86400 * 10**9


def check(name, cond, detail=""):
    N[0] += 1
    if not cond:
        FAILS.append(name)
        print("FAIL  %s %s" % (name, detail))


def close(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


# ------------------------------------------------------------------------------------------------ generator
def make_trials(idx, spec, seq0):
    """Trial lines of one triple. spec: kind, workload, e {layout: error}, jitter, skew_ok list (per DUET attempt), layouts present."""
    truth = 0.0 if spec["kind"] == "aa" else cm.TRUTH_INJ
    out = []
    jit = JIT if spec.get("jitter", True) else [0.0] * 10
    t = [seq0]

    def line(layout, side, rep, wall, launch, extra=None):
        t[0] += 1
        d = {"seq": t[0], "workload": spec["workload"], "n": 2000, "triple": idx, "layout": layout, "side": side, "rep": rep,
             "status": "ok", "wall_ns": int(round(wall)), "cpu_ns": int(round(wall * (0.5 + 0.001 * idx))), "counted": True,
             "parent_launch_ns": T0 + launch, "parent_done_ns": T0 + launch + 2_500_000_000,
             "parent_go_ns": T0 + launch + 100_000_000 + (0 if side == "A" else 1000)}
        if extra:
            d.update(extra)
        out.append(d)
    for lay in spec.get("layouts", ("SEQ", "RMIT", "DUET")):
        e = spec["e"][lay]
        if lay in ("SEQ", "RMIT"):
            n_per = spec.get("n_trials", {}).get(lay, 20)
            for i in range(min(n_per, 20)):
                side, r = ("A", i) if i < 10 else ("B", i - 10)
                if lay == "RMIT":
                    side, r = ("A" if i % 2 == 0 else "B"), i // 2
                wall = W0 * math.exp(jit[r % 10] + (truth + e if side == "B" else 0.0))
                line(lay, side, r, wall, i * 3_000_000_000)
        else:
            skew = spec.get("skew_ok", [True] * 13)
            for j in range(spec.get("attempts", 10)):
                a = jit[j % 10]
                b = jit[(j + 1) % 10]
                ok = skew[j]
                for side in ("A", "B"):
                    wall = W0 * math.exp(a if side == "A" else truth + e + b)
                    line("DUET", side, j, wall, j * 3_000_000_000, {"pair_attempt": j, "skew_ns": 1000 if ok else 90_000_000, "skew_ok": ok})
    return out


def usage_reads(idx, kind_usage):
    idle, cpu = kind_usage
    return [{"triple": idx, "read": i, "idle_s": idle[i], "other_cpu_pct_sum": cpu[i], "power": "AC"} for i in range(4)]


def make_session(raw, machine, k, specs, status="COMPLETE", reason="", state_changed=0, start_ns=T0, cut_triples=False,
                 trials_for_unfinished=None, refused=(), state_class="DEFAULT", n_started_in_copy=None):
    name = "sess_%s_%02d_%s" % (machine, k, "20990%d01T000000Z" % min(k, 9))
    d = os.path.join(raw, name)
    os.makedirs(d)
    trials, triples, diag = [], [], []
    seq = 0
    for idx, sp in enumerate(specs):
        tr = make_trials(idx, sp, seq)
        seq += len(tr)
        trials += tr
        diag += usage_reads(idx, sp.get("usage", ([500] * 4, [10] * 4)))
        triples.append({"triple": idx, "workload": sp["workload"], "kind": sp["kind"], "layout_order": ["SEQ", "RMIT", "DUET"],
                        "valid": sp.get("valid", True), "reasons": sp.get("reasons", []), "v4_diff_ns": 0, "power_reads": ["AC"] * 4,
                        "duet_attempts": sp.get("attempts", 10), "duet_skewed_pairs": sum(1 for x in sp.get("skew_ok", [True] * 10)[:sp.get("attempts", 10)] if not x),
                        "start_epoch_ns": start_ns + idx * 10**9, "end_epoch_ns": start_ns + idx * 10**9 + 5 * 10**8, "end_utc": "x"})
    if trials_for_unfinished:
        trials += make_trials(len(specs), trials_for_unfinished, seq)
    L.write_text_lf(os.path.join(d, "trials.jsonl"), "")
    for r in trials:
        L.append_jsonl(os.path.join(d, "trials.jsonl"), r, sync=False)
    L.write_text_lf(os.path.join(d, "triples.jsonl"), "")
    for r in triples:
        L.append_jsonl(os.path.join(d, "triples.jsonl"), r, sync=False)
    if cut_triples:
        with open(os.path.join(d, "triples.jsonl"), "ab") as f:
            f.write(b'{"triple": 99, "val')
    L.write_text_lf(os.path.join(d, "diag.jsonl"), "")
    for r in diag:
        L.append_jsonl(os.path.join(d, "diag.jsonl"), r, sync=False)
    valid = sum(1 for t in triples if t["valid"]) if status != "INTEGRITY-VOID" else 0
    aa = sum(1 for t in triples if t["valid"] and t["kind"] == "aa") if status != "INTEGRITY-VOID" else 0
    sj = {"machine": machine, "k": k, "seed": k, "fingerprint": {}, "state_changed": state_changed, "scripts_sha256": {}, "python_version": "x",
          "git_commit": "x", "start_utc": "x", "start_local": "x", "status": status, "reason": reason, "truncated_lines": 1 if cut_triples else 0,
          "started_by": "test", "hostname_sha256": L.hostname_sha256(), "valid_triples": valid, "valid_aa_triples": aa, "start_epoch_ns": start_ns,
          "end_epoch_ns": start_ns + 2400 * 10**9, "state_class": state_class}
    L.write_json(os.path.join(d, "session.json"), sj)
    L.write_json(os.path.join(d, "schedule.json"), {})
    L.write_text_lf(os.path.join(d, "ledger.jsonl"), "")
    # the ledger copy is the machine's ledger up to this session: a STARTED and a STATUS line for every session number up to k
    for kk in range(1, (n_started_in_copy or k) + 1):
        L.append_jsonl(os.path.join(d, "ledger.jsonl"), {"event": "STARTED", "k": kk, "machine": machine, "start_epoch_ns": start_ns})
        L.append_jsonl(os.path.join(d, "ledger.jsonl"), {"event": "STATUS", "k": kk, "machine": machine, "status": status if kk == k else "COMPLETE",
                                                          "valid_triples": valid if kk == k else 15})
    for i, r in enumerate(refused):
        L.append_jsonl(os.path.join(d, "ledger.jsonl"), {"event": "REFUSED", "seq": 1000 * k + i, "type": r, "machine": machine, "reason": "x"})
    L.pack_folder(d)
    problems, _ = L.verify_folder(d)
    assert problems == [], problems
    return d


def clean_specs(sess_i, flag_usage=True):
    """15 triples: for each of the 5 workloads two A/A and one injected; errors by construction."""
    specs, j = [], 0
    for w in L.WORKLOADS:
        for kind in ("aa", "aa", "inj"):
            idx = len(specs)
            if kind == "aa":
                sgn = 1 if j % 2 == 0 else -1
                e = {"SEQ": 0.06 * sgn, "RMIT": 0.03 * sgn, "DUET": 0.04 if j % 2 == 0 else 0.0}
                j += 1
            else:
                e = {"SEQ": 0.001, "RMIT": 0.001, "DUET": 0.001}
            usage = ([10, 500, 500, 500], [10] * 4) if (flag_usage and idx < 3) else ([500] * 4, [10] * 4)
            specs.append({"kind": kind, "workload": w, "e": e, "usage": usage})
    return specs


def entries(path):
    with open(path, "rb") as f:
        doc = json.loads(f.read().decode("utf-8"))
    return {e["id"]: e for e in doc["metrics"]}, doc


def run(raw, out, now, extra=(), staging=None):
    old = L.staging_root
    L.staging_root = lambda: staging or os.path.join(os.path.dirname(raw), "no_ledger_here")
    try:
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cm.run(["--raw", raw, "--out", out, "--now-epoch-ns", str(now), "--boot-b", "300"] + list(extra))
        return rc, buf.getvalue()
    finally:
        L.staging_root = old


# ------------------------------------------------------------------------------------------------ pure functions
def test_pure():
    check("ranks with ties", cm.ranks([10, 20, 20, 30]) == [1.0, 2.5, 2.5, 4.0])
    check("spearman monotone", close(cm.spearman([1, 2, 3, 4], [1, 3, 2, 4]), 0.8))
    r = cm.ranks([1, 1, 2, 3, 3])
    check("spearman equals Pearson on average ranks", close(cm.spearman([1, 1, 2, 3, 3], [5, 3, 4, 1, 2]), statistics.correlation(r, cm.ranks([5, 3, 4, 1, 2]))))
    check("spearman: fewer than 3 observations, or a constant column, is None", cm.spearman([1, 2], [1, 2]) is None and cm.spearman([1, 2, 3], [1, 1, 1]) is None)
    check("quartile rule is the linear-interpolation one", cm.quartiles([1, 2, 3, 4, 5]) == (2.0, 3.0, 4.0) and cm.quartiles([1, 2, 3, 4]) == (1.75, 2.5, 3.25))
    groups = [[(1.0, 2.0, 1.0)] * 4, [(3.0, 1.0, 1.0)] * 3, [(2.0, 2.0, 1.0)]]
    reps = cm.boot_columns(groups, 50, L.BOOT_SEED)
    check("boot_columns: every replicate draws 3 + 2 triples and keeps the 1-triple session whole (6 rows)", len(reps) == 50 and all(s[2] == 6.0 for s in reps))
    lib = L.bootstrap_ln_rho([[(x, y) for x, y, _c in g] for g in groups], B=50)
    mine = cm.ln_ratio_sorted(reps, 0, 1)
    check("boot_columns reproduces h02n1_lib.bootstrap_ln_rho exactly (same draws)", lib == mine)


# ------------------------------------------------------------------------------------------------ the clean machine
def test_clean_machine():
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "raw")
        os.makedirs(raw)
        sessions = []
        for k in range(1, 7):
            make_session(raw, "mac", k, clean_specs(k), state_changed=1 if k == 3 else 0, start_ns=T0 + (k - 1) * DAY)
        out = os.path.join(td, "metrics.json")
        rc, text = run(raw, out, T0 + 10 * DAY)
        check("clean machine: exit 0 and a COMPUTE OK line", rc == 0 and "COMPUTE OK" in text, text)
        m, doc = entries(out)
        check("every entry has id, value, formula, numerator, denominator, source_file, ddof",
              all(set(("id", "value", "formula", "numerator", "denominator", "source_file", "ddof")) <= set(e) for e in doc["metrics"]))
        check("metric ids are unique", len(m) == len(doc["metrics"]))
        v = lambda i: m[i]["value"]  # noqa: E731
        check("counts: 6 COMPLETE sessions, 90 triples, 90 valid, 60 A/A, 30 injected",
              (v("n_sessions_complete_mac"), v("n_triples_run_mac"), v("n_triples_valid_mac"), v("n_aa_valid_mac"), v("n_inj_valid_mac")) == (6, 90, 90, 60, 30))
        check("MAE by construction (0.06, 0.03, 0.02)", close(v("mae_seq_mac"), 0.06) and close(v("mae_rmit_mac"), 0.03) and close(v("mae_duet_mac"), 0.02))
        check("RMSE by construction", close(v("rmse_seq_mac"), 0.06) and close(v("rmse_duet_mac"), math.sqrt(0.0016 / 2)) and m["mae_seq_mac"]["denominator"] == 60)
        check("rho = MAE_SEQ / MAE_DUET = 3 exactly", close(v("rho_seq_duet_mac"), 3.0))
        # bootstrap bounds recomputed from the construction with the reviewed library
        groups = []
        for k in range(1, 7):
            g, j = [], 0
            for w in L.WORKLOADS:
                for kind in ("aa", "aa", "inj"):
                    if kind == "aa":
                        g.append((0.06, 0.04 if j % 2 == 0 else 0.0))
                        j += 1
            groups.append(g)
        ri = L.rho_intervals(L.bootstrap_ln_rho(groups, B=300))
        check("97.5% and 94% bounds equal the library's bootstrap of the construction",
              close(v("rho_seq_duet_adv_lo_mac"), ri["adv"][0]) and close(v("rho_seq_duet_adv_hi_mac"), ri["adv"][1]) and
              close(v("rho_seq_duet_eq_lo_mac"), ri["eq"][0]) and close(v("rho_seq_duet_eq_hi_mac"), ri["eq"][1]))
        check("label by the library's rule and outcome", v("label_mac") == L.label_machine(60, ri["adv"], ri["eq"]) and v("outcome_study") == L.outcome_of_label(v("label_mac")), v("label_mac"))
        check("label is ADV here (lower 97.5% end above 1, not inside 1/1.5..1.5)", v("label_mac") == "ADV" and v("outcome_study") == "R-A")
        check("other ratios: RMIT/DUET 1.5, SEQ/RMIT 2", close(v("rho_rmit_duet_mac"), 1.5) and close(v("rho_seq_rmit_mac"), 2.0))
        check("S1 (RMIT paired in block) equals the unpaired value here", close(v("s1_rho_rmitpaired_duet_mac"), 1.5) and close(v("s1_rho_seq_rmitpaired_mac"), 2.0))
        check("S5 RMSE ratio", close(v("s5_rho_rmse_seq_duet_mac"), 0.06 / math.sqrt(0.0008), 1e-9))
        check("kappa DUET = 2 (pair differences carry twice the one-sided variance); RMIT blocks = 0",
              close(v("kappa_duet_mac"), 2.0, 1e-9) and close(v("kappa_rmit_mac"), 0.0, 1e-12))
        check("kappa labels: DUET 'giành nhau', RMIT 'triệt'", v("kappa_duet_label_mac") == "giành nhau" and v("kappa_rmit_label_mac") == "triệt", str((v("kappa_duet_label_mac"), v("kappa_rmit_label_mac"))))
        check("false-alarm rate by construction: SEQ 60/60, RMIT 60/60, DUET 30/60",
              (m["fpr_seq_mac"]["numerator"], m["fpr_rmit_mac"]["numerator"], m["fpr_duet_mac"]["numerator"], m["fpr_duet_mac"]["denominator"]) == (60, 60, 30, 60))
        check("coverage by construction: SEQ 30/90, RMIT 30/90, DUET 60/90",
              (m["coverage_seq_mac"]["numerator"], m["coverage_rmit_mac"]["numerator"], m["coverage_duet_mac"]["numerator"], m["coverage_duet_mac"]["denominator"]) == (30, 30, 60, 90))
        check("detection of the injected 5%: 30/30 in every layout", all(m["detect_%s_mac" % l]["numerator"] == 30 and m["detect_%s_mac" % l]["denominator"] == 30 for l in ("seq", "rmit", "duet")))
        lo, hi = L.wilson(30, 60)
        check("Wilson bounds recomputed", close(v("fpr_duet_mac_wilson_lo"), lo) and close(v("fpr_duet_mac_wilson_hi"), hi))
        se_seq = math.sqrt(2 * statistics.variance(JIT) / 10)
        se_duet = statistics.stdev([0.02, -0.02] * 5) / math.sqrt(10)
        check("smallest slowdown seen, SEQ and DUET (t from the protocol's quantile table)",
              abs(v("mds_seq_mac_median") - (math.exp(2.1009 * se_seq) - 1)) < 2e-5 and abs(v("mds_duet_mac_median") - (math.exp(2.2622 * se_duet) - 1)) < 2e-5,
              str((v("mds_seq_mac_median"), math.exp(2.1009 * se_seq) - 1)))
        check("bias of the injected pair: mean error 0.001, interval of zero width, per workload too", close(v("bias_inj_seq_mac"), 0.001) and close(v("bias_inj_t95_lo_seq_mac"), 0.001, 1e-12)
              and close(v("bias_inj_duet_sha256_chain_mac"), 0.001) and m["bias_inj_seq_mac"]["ddof"] == 1)
        check("wall time of a comparison (SEQ 59.5 s, DUET 29.5 s) as median and quartiles", close(v("walltime_seq_mac_median"), 59.5) and close(v("walltime_duet_mac_median"), 29.5) and close(v("walltime_seq_mac_q1"), 59.5))
        check("usage counts: 6 sessions x (3 triples CÓ NGƯỜI, 12 YÊN); 12 A/A with CÓ NGƯỜI",
              v("n_triples_usage_CÓ_NGƯỜI_mac") == 18 and v("n_triples_usage_YÊN_mac") == 72 and v("n_aa_usage_CÓ_NGƯỜI_mac") == 12 and v("n_aa_usage_NỀN_BẬN_mac") == 0)
        check("rho by label: reported for the group with 12 A/A triples (value 3), count only for the group with none",
              close(v("rho_usage_CÓ_NGƯỜI_mac"), 3.0) and v("rho_usage_NỀN_BẬN_mac") is None and m["rho_usage_NỀN_BẬN_mac"]["n"] == 0)
        check("rho by workload present, value 3 (each workload has the same error pattern within sessions)", all(m.get("rho_workload_%s_mac" % w, {}).get("value") is not None for w in L.WORKLOADS))
        check("S2 uses all 60 A/A and equals the primary point value", v("s2_n_aa_mac") == 60 and close(v("s2_rho_seq_duet_mac"), v("rho_seq_duet_mac")) and v("s2_n_v3_voided_mac") == 0)
        check("S3 drops the flagged session 3: 50 A/A", v("s3_n_aa_mac") == 50 and v("state_n_changed_sessions_mac") == 1 and "s3_label_mac" in m)
        check("S4 has one entry per session", all(("s4_rho_without_session_%02d_mac" % k) in m for k in range(1, 7)) and m["s4_label_without_session_03_mac"]["numerator"] == 50)
        check("S6 pools A/A and injected: value from the construction", close(v("s6_rho_seq_duet_mac"), (60 * 0.06 + 30 * 0.001) / (60 * 0.02 + 30 * 0.001)))
        g6 = []
        for k in range(1, 7):
            specs = clean_specs(k)
            ordered6 = [sp for sp in specs if sp["kind"] == "aa"] + [sp for sp in specs if sp["kind"] == "inj"]
            g6.append([(abs(sp["e"]["SEQ"]), abs(sp["e"]["DUET"])) for sp in ordered6])
        ri6 = L.rho_intervals(L.bootstrap_ln_rho(g6, B=300))
        check("choice 1: S6 draws the A/A triples of a session first and then its injected triples, each in the order of triples.jsonl, as ANALYSIS_CHOICES.md says",
              close(v("s6_rho_seq_duet_d95_lo_mac"), ri6["d95"][0]) and close(v("s6_rho_seq_duet_d95_hi_mac"), ri6["d95"][1]),
              str((v("s6_rho_seq_duet_d95_lo_mac"), ri6["d95"][0])))
        check("hours: 6 sessions of 2400 s = 4 h", close(v("hours_sessions_mac"), 4.0, 1e-9))
        check("Spearman entries exist (value or None) for every layout and both DUET positions",
              all(i in m for i in ("spearman_abs_e_idle_seq_mac", "spearman_abs_e_idle_rmit_mac", "spearman_abs_e_idle_duet_mac", "spearman_abs_e_idle_duet_pos_first_mac", "spearman_abs_e_idle_duet_pos_second_mac")))
        check("no exploratory flag on the Mac, outcome refers to the Mac label", "exploratory" not in m["mae_seq_mac"] and m["outcome_study"]["mac_label"] == v("label_mac"))
        # the same data twice give the same bytes
        before = open(out, "rb").read()
        rc2, text2 = run(raw, out, T0 + 10 * DAY)
        check("a second run writes nothing and finds identical content", rc2 == 0 and "identical" in text2 and open(out, "rb").read() == before)
        out2 = os.path.join(td, "metrics2.json")
        rc3, _ = run(raw, out2, T0 + 50 * DAY)
        check("the output does not depend on the clock (same bytes at another 'now' that is also past the stop)", rc3 == 0 and open(out2, "rb").read() == before)
        # refusals
        with open(out, "ab") as f:
            f.write(b"x")
        rc4, text4 = run(raw, out, T0 + 10 * DAY)
        check("refuses to overwrite a metrics.json with other content", rc4 == 2 and "never overwritten" in text4)
        os.remove(out)
        trials_p = os.path.join(raw, "sess_mac_02_20990201T000000Z", "trials.jsonl")
        data = open(trials_p, "rb").read()
        open(trials_p, "wb").write(data[:-5] + b"X" + data[-4:])
        rc5, text5 = run(raw, out, T0 + 10 * DAY)
        check("D4 a changed byte in one session folder, 5 COMPLETE left and 10 days: not stopped, refused for that reason", rc5 == 2 and "has not met the stop rule" in text5 and not os.path.exists(out), text5)
        rc5, text5 = run(raw, out, T0 + 30 * DAY)
        m5, _ = entries(out) if rc5 == 0 else ({}, None)
        check("D4 the same, after the 21 days: the other 5 sessions are analysed, the damaged one is INTEGRITY-VOID and named with its reason",
              rc5 == 0 and m5["n_sessions_integrity_void_mac"]["value"] == 1 and m5["n_aa_valid_mac"]["value"] == 50 and m5["n_sessions_started_mac"]["value"] == 6
              and "sess_mac_02_" in m5["n_sessions_integrity_void_mac"]["sessions"][0] and "hash mismatch" in m5["n_sessions_integrity_void_mac"]["sessions"][0], text5)
        check("D4 the damaged folder still counts as started, not as COMPLETE", m5["n_sessions_complete_mac"]["value"] == 5)
        if os.path.exists(out):
            os.remove(out)
        open(trials_p, "wb").write(data)
        bad_ic = os.path.join(raw, "ic_mac_20990101T000000Z")
        os.makedirs(bad_ic)
        L.write_json(os.path.join(bad_ic, "ic_result.json"), {"machine": "mac"})
        L.write_text_lf(os.path.join(bad_ic, "SHA256SUMS.txt"), "0" * 64 + "  ic_result.json\n")
        rc5, text5 = run(raw, out, T0 + 30 * DAY)
        check("D4 a damaged instrument-check folder (the protocol is silent): the run is refused", rc5 == 2 and "ic_mac_20990101" in text5, text5)
        shutil.rmtree(bad_ic)
        # y545 with sessions: exploratory entries, outside the outcome
        for k in (1, 2):
            make_session(raw, "y545", k, clean_specs(k, False)[:6], start_ns=T0 + (k - 1) * DAY)
        rc6, text6 = run(raw, out, T0 + 40 * DAY)
        m6, _ = entries(out) if rc6 == 0 else ({}, None)
        check("Y545 sessions give exploratory _y545 entries; the outcome still comes from the Mac", rc6 == 0 and m6.get("mae_seq_y545", {}).get("exploratory") is True
              and m6["outcome_study"]["value"] == "R-A", text6)
        check("Y545 with only 12 A/A triples gets the label KHÔNG ĐỦ DỮ LIỆU", m6.get("label_y545", {}).get("value") == "KHÔNG ĐỦ DỮ LIỆU")
        os.remove(out)
        # not stopped: a machine with sessions that has not met the rule is refused
        shutil.rmtree(os.path.join(raw, "sess_mac_05_20990501T000000Z"))
        shutil.rmtree(os.path.join(raw, "sess_mac_06_20990601T000000Z"))
        rc7, text7 = run(raw, out, T0 + 7 * DAY)
        check("4 COMPLETE sessions, 7 days: the stop rule is not met, refused", rc7 == 2 and "has not met the stop rule" in text7 and not os.path.exists(out), text7)
        rc8, text8 = run(raw, out, T0 + 30 * DAY)
        check("the same data 30 days after the first session: the 21-day rule stops it", rc8 == 0, text8)


# ------------------------------------------------------------------------------------------------ holes and voids
def test_machine_with_holes():
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "raw")
        os.makedirs(raw)
        s1 = clean_specs(1)
        s1[3]["valid"], s1[3]["reasons"], s1[3]["layouts"], s1[3]["n_trials"] = False, ["V2: exit code 1"], ("SEQ",), {"SEQ": 7}
        s1[4]["valid"], s1[4]["reasons"], s1[4]["skew_ok"], s1[4]["attempts"] = False, ["V3: more than 3 pairs started more than 40 ms apart"], [False] * 13, 10
        s1[6]["valid"], s1[6]["reasons"], s1[6]["layouts"] = False, ["V1: power reading BATT"], ()
        s1[7]["valid"], s1[7]["reasons"], s1[7]["skew_ok"], s1[7]["attempts"] = False, ["V3: more than 3 pairs started more than 40 ms apart"], [False] * 13, 10
        s1[7]["layouts"], s1[7]["usage"] = ("SEQ", "DUET"), ([10, 500, 500, 500], [10] * 4)
        make_session(raw, "mac", 1, s1, start_ns=T0, refused=("method", "precondition", "method"))
        make_session(raw, "mac", 2, clean_specs(2)[:4], status="PARTIAL", reason="POWER", start_ns=T0 + DAY,
                     trials_for_unfinished={"kind": "aa", "workload": "py_nbody", "e": {"SEQ": 0.5, "RMIT": 0.5, "DUET": 0.5}, "layouts": ("SEQ",)})
        make_session(raw, "mac", 3, clean_specs(3), status="INTEGRITY-VOID", reason="V6", start_ns=T0 + 2 * DAY)
        make_session(raw, "mac", 4, clean_specs(4)[:4], status="PARTIAL", reason="INTERRUPTED", cut_triples=True, start_ns=T0 + 3 * DAY)
        out = os.path.join(td, "metrics.json")
        rc, text = run(raw, out, T0 + 30 * DAY)
        check("machine with holes: runs (stopped by the 21-day rule)", rc == 0, text)
        m, doc = entries(out)
        v = lambda i: m[i]["value"]  # noqa: E731
        check("sessions: 1 COMPLETE, 2 PARTIAL, 1 INTEGRITY-VOID", (v("n_sessions_complete_mac"), v("n_sessions_partial_mac"), v("n_sessions_integrity_void_mac")) == (1, 2, 1))
        check("triples run: the void session is not read (15 + 4 + 4 = 23)", v("n_triples_run_mac") == 23, str(v("n_triples_run_mac")))
        exp_valid = 11 + 4 + 4
        check("valid triples: 12 + 4 + 4 = 20 (the half-run fifth triple of session 2 has no triple line and is not used)", v("n_triples_valid_mac") == exp_valid, str(v("n_triples_valid_mac")))
        check("void reasons counted: V1 once, V2 once, V3 twice", (v("n_void_v1_mac"), v("n_void_v2_mac"), v("n_void_v3_mac")) == (1, 1, 2))
        check("D3 skewed pairs: 20 on disk (two V3-voided triples of 10 pairs), all four labels add up to the machine total, none are lost to the voided triples",
              v("n_duet_skewed_pairs_mac") == 20 and sum(v("n_duet_skewed_pairs_usage_%s_mac" % lab.replace(" ", "_")) for lab in cm.USAGE_LABELS) == 20
              and v("n_duet_skewed_pairs_usage_CÓ_NGƯỜI_mac") == 10 and v("n_duet_skewed_pairs_usage_YÊN_mac") == 10, str([(e, m[e]["value"]) for e in m if "skewed" in e]))
        check("D3 REFUSED lines (a state of its own, no folder) are counted by type from the ledger copies under raw/", v("n_refused_method_mac") == 2 and v("n_refused_precondition_mac") == 1)
        check("D4 the INTEGRITY-VOID session is named with its reason", len(m["n_sessions_integrity_void_mac"]["sessions"]) == 1 and "sess_mac_03_" in m["n_sessions_integrity_void_mac"]["sessions"][0])
        check("one cut last line is counted", v("n_truncated_lines_mac") == 1)
        aa_valid = sum(1 for k, sp in ((1, s1), (2, clean_specs(2)[:4]), (4, clean_specs(4)[:4])) for i, t in enumerate(sp) if t["kind"] == "aa" and t.get("valid", True))
        check("A/A valid count, and the label is KHÔNG ĐỦ DỮ LIỆU (fewer than 48)", v("n_aa_valid_mac") == aa_valid and v("label_mac") == "KHÔNG ĐỦ DỮ LIỆU" and v("outcome_study") == "R-D", str((v("n_aa_valid_mac"), aa_valid)))
        check("the unfinished triple's error (0.5) did not reach the MAE", v("mae_seq_mac") is not None and v("mae_seq_mac") < 0.07)
        check("choice 8: S2 takes the V3-voided A/A triple with all three layouts in (one more than the valid count); the V3 triple without RMIT, and the V2 and V1 voids, stay out",
              v("s2_n_aa_mac") == aa_valid + 1 and v("s2_n_v3_voided_mac") == 1, str((v("s2_n_aa_mac"), aa_valid)))
        check("the V3 triple's skewed first 10 attempts show as replaced pairs only for valid triples (0 here)", v("n_duet_replaced_pairs_mac") == 0)
        check("the groups below 12 A/A triples give counts only", v("rho_usage_NỀN_BẬN_mac") is None)
        # the sample is exactly the construction's: MAE by hand
        es = []
        for sp in (s1, clean_specs(2)[:4], clean_specs(4)[:4]):
            j = 0
            for t in sp:
                if t["kind"] == "aa":
                    if t.get("valid", True):
                        es.append(abs(t["e"]["SEQ"]))
                    j += 1
        check("MAE_SEQ equals the hand computation over the valid A/A triples", close(v("mae_seq_mac"), sum(es) / len(es)))


# ------------------------------------------------------------------------------------------------ gates: D1, D2, D5
def write_ledger(staging, machine, ks, refused=0):
    os.makedirs(staging, exist_ok=True)
    seq = 0
    with open(os.path.join(staging, "ledger.jsonl"), "wb") as f:
        for k in ks:
            seq += 1
            f.write((L.jdumps({"seq": seq, "machine": machine, "event": "STARTED", "k": k, "start_epoch_ns": T0, "dir": "x"}) + "\n").encode())
            seq += 1
            f.write((L.jdumps({"seq": seq, "machine": machine, "event": "STATUS", "k": k, "status": "COMPLETE", "valid_triples": 15}) + "\n").encode())
        for i in range(refused):
            seq += 1
            f.write((L.jdumps({"seq": seq, "machine": machine, "event": "REFUSED", "type": "method", "reason": "x"}) + "\n").encode())


def test_gates():
    import subprocess
    # D1: a technical stop is not a stop; the reason text does not depend on the day
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "raw")
        os.makedirs(raw)
        for k in range(1, 5):
            make_session(raw, "mac", k, clean_specs(k), start_ns=T0 + (k - 1) * DAY)
        for k in (5, 6):
            make_session(raw, "mac", k, clean_specs(k)[:4], status="PARTIAL", reason="YIELD", start_ns=T0 + (k - 1) * DAY)
        out = os.path.join(td, "metrics.json")
        rc, text = run(raw, out, T0 + 3 * DAY)
        check("D1 six sessions started, the last two with fewer than 8 valid triples, day 3: still open, no analysis (old code printed a label on 49 A/A)",
              rc == 2 and "has not met the stop rule" in text and not os.path.exists(out), text)
        rc, text = run(raw, out, T0 + 30 * DAY)
        first = open(out, "rb").read() if rc == 0 else b""
        check("D1 the same data after the 21 days: analysed, and the stop is the 21-day rule", rc == 0 and json.loads(first)["stop"]["mac"] == "more than 21 days since the first counted session", text)
        rc2, text2 = run(raw, out, T0 + 70 * DAY)
        check("D1 the same raw data a month later give the same bytes (old code: different content, refused)", rc2 == 0 and "identical" in text2 and open(out, "rb").read() == first, text2)
        os.remove(out)
        # three REFUSED (method) in the machine's own ledger do not make a stop either
        st = os.path.join(td, "stage")
        write_ledger(st, "mac", [1, 2, 3, 4, 5, 6], refused=3)
        rc3, text3 = run(raw, out, T0 + 3 * DAY, staging=st)
        check("D1 three REFUSED (method) in the ledger on day 3 do not open the analysis", rc3 == 2 and not os.path.exists(out), text3)
    # D2: sessions the program cannot see
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "raw")
        os.makedirs(raw)
        for k in range(1, 9):
            make_session(raw, "mac", k, clean_specs(k)[:6], start_ns=T0 + (k - 1) * DAY)
        out = os.path.join(td, "metrics.json")
        st = os.path.join(td, "stage")
        write_ledger(st, "mac", range(1, 9))
        rc, text = run(raw, out, T0 + 30 * DAY, staging=st)
        check("D2 baseline: eight session folders and a ledger that agrees: analysed, 8 started", rc == 0 and entries(out)[0]["n_sessions_started_mac"]["value"] == 8, text)
        os.remove(out)
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            with open(os.path.join(st, "lock"), "w") as f:
                json.dump({"pid": sleeper.pid, "kind": "session"}, f)
            rc, text = run(raw, out, T0 + 30 * DAY, staging=st)
            check("D2 a live process holds the lock (a session is running): refused (old code: analysed)", rc == 2 and "a measurement is running" in text and not os.path.exists(out), text)
        finally:
            sleeper.kill()
            sleeper.wait()
        rc, text = run(raw, out, T0 + 30 * DAY, staging=st)
        check("D2 the lock of a dead process does not block", rc == 0, text)
        os.remove(out)
        shutil.rmtree(os.path.join(raw, "sess_mac_08_20990801T000000Z"))
        rc, text = run(raw, out, T0 + 30 * DAY, staging=st)
        check("D2 session 8 has a STARTED line in the machine's ledger and no folder (running or killed, not packaged): refused and named (old code: analysed 7)",
              rc == 2 and "session(s) 8" in text and not os.path.exists(out), text)
        write_ledger(st, "mac", range(1, 8))
        os.makedirs(os.path.join(st, "sess_mac_08_20990801T000000Z"))
        rc, text = run(raw, out, T0 + 30 * DAY, staging=st)
        check("D2 the same with the ledger lost but the staging folder of session 8 left behind: refused", rc == 2 and "session(s) 8" in text, text)
        shutil.rmtree(os.path.join(st, "sess_mac_08_20990801T000000Z"))
        os.remove(os.path.join(st, "ledger.jsonl"))
        shutil.rmtree(os.path.join(raw, "sess_mac_04_20990401T000000Z"))
        rc, text = run(raw, out, T0 + 30 * DAY, staging=st)
        check("D2 the folder of session 4 is missing, later ledger copies under raw/ list it: refused and named (old code: analysed 7, outcome changes)",
              rc == 2 and "session(s) 4" in text, text)
    # D5: two Y545 state classes with the same first 40 characters
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "raw")
        os.makedirs(raw)
        one = "MODIFIED (DPS stopped or disabled, wuauserv disabled)"
        two = one[:-1] + ", updates paused)"
        for k in range(1, 7):
            make_session(raw, "mac", k, clean_specs(k)[:6], start_ns=T0 + (k - 1) * DAY)
            make_session(raw, "y545", k, clean_specs(k)[:6], start_ns=T0 + (k - 1) * DAY, state_class=one if k <= 3 else two)
        out = os.path.join(td, "metrics.json")
        rc, text = run(raw, out, T0 + 30 * DAY)
        m, _ = entries(out) if rc == 0 else ({}, None)
        cls = {e["state_class"]: e["value"] for e in m.values() if e["id"].startswith("state_class_") and e["id"].endswith("_y545")}
        check("D5 the Y545 state changes between sessions (names share their first 40 characters): analysed, two entries, 3 sessions each (old code: duplicate id, refused)",
              rc == 0 and cls == {one: 3, two: 3}, text + str(cls))
        check("D5 the Mac's results are there too", m.get("outcome_study", {}).get("value") is not None)


# ------------------------------------------------------------------------------------------------ Mac without sessions
def test_mac_missing_or_excluded():
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "raw")
        os.makedirs(raw)
        out = os.path.join(td, "metrics.json")
        rc, text = run(raw, out, T0)
        check("no Mac sessions and no exclusion: refused", rc == 2 and "has not met the stop rule" in text, text)
        for i in range(3):
            d = os.path.join(raw, "ic_mac_2099010%dT000000Z" % (i + 1))
            os.makedirs(d)
            L.write_json(os.path.join(d, "calibration.json"), {"workloads": {}})
            L.write_json(os.path.join(d, "ic_result.json"), {"machine": "mac", "items": {}, "passed": 12, "pass": False, "data_counted": False,
                                                              "scripts_combined": "x", "hostname_sha256": L.hostname_sha256(),
                                                              "calibration_sha256": L.sha256_file(os.path.join(d, "calibration.json"))})
            L.write_text_lf(os.path.join(d, "trials.jsonl"), "")
            L.pack_folder(d)
        rc, text = run(raw, out, T0)
        m, _ = entries(out) if rc == 0 else ({}, None)
        check("Mac excluded after 3 failed instrument checks: outcome R-D, label KHÔNG ĐỦ DỮ LIỆU, no number invented",
              rc == 0 and m["outcome_study"]["value"] == "R-D" and m["label_mac"]["value"] == "KHÔNG ĐỦ DỮ LIỆU" and m["rho_seq_duet_mac"]["value"] is None and m["n_aa_valid_mac"]["value"] == 0, text)
        check("instrument-check data are never read into a result (no entry mentions ic_)", not any("ic_" in str(e.get("source_file")) for e in m.values()))


def main():
    for fn in (test_pure, test_clean_machine, test_machine_with_holes, test_gates, test_mac_missing_or_excluded):
        fn()
    if FAILS:
        print("COMPUTE TEST FAILED (%d of %d checks): %s" % (len(FAILS), N[0], ", ".join(FAILS)))
        return 1
    print("checks run: %d" % N[0])
    print("COMPUTE TEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
