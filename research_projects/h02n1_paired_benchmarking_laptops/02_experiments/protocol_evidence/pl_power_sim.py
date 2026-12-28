#!/usr/bin/env python3
"""H02N1 protocol_lock evidence: outcome probabilities of the locked primary decision rule.

Standard library only, fixed seed, no measurement: every number is simulated from stated distributions.
Run from anywhere:  python3 pl_power_sim.py > pl_power_sim_stdout.txt

Locked rule that is simulated (protocol_lock.md, P1 and P6), per machine:
  e_c,L = error of the log-ratio estimate of A/A comparison c in layout L (truth = 0)
  two candidate statistics are simulated side by side, because the choice between them is made here, before any data:
    stat "mae"  : rho = MAE_SEQ / MAE_DUET,   MAE_L  = sum_c |e_c,L| / n          (locked as PRIMARY, see protocol_lock.md P1)
    stat "rmse" : rho = RMSE_SEQ / RMSE_DUET, RMSE_L = sqrt(sum_c e_c,L^2 / n)    (locked as secondary)
  for a pure change of scale both ratios equal the scale ratio, so the threshold 1.5 means the same for both
  bootstrap: triples resampled with replacement inside each session (stratified), same indices for both layouts
  EQ  : 90% percentile interval of rho lies inside (1/1.5, 1.5)            (checked first)
  ADV : not EQ, and the two-sided (1 - 0.05/M) percentile interval has lower bound > 1
  REV : not EQ, and the same interval has upper bound < 1
  INC : none of the above
M = number of machines in the primary family (2 planned; 1 if only one machine is measured).
"""
import math
import random
import sys

SEED = 20261224
SESOI = 1.5
SESSIONS = 6
SIMS = 1000
BOOT = 1000   # the analysis itself uses 10000; 1000 here keeps a pure-Python run short


def draw(dist, rng):
    if dist == "normal":
        return rng.gauss(0.0, 1.0)
    if dist == "t4":  # Student t, 4 df (variance 2, heavy tails), rescaled to unit variance
        z = rng.gauss(0.0, 1.0)
        chi2 = sum(rng.gauss(0.0, 1.0) ** 2 for _ in range(4))
        return z / math.sqrt(chi2 / 4.0) / math.sqrt(2.0)
    raise ValueError(dist)


def one_machine(rng, per_session, dist, sd_seq_by_session, sd_duet_by_session, stat):
    """Return (rho_hat, sorted bootstrap values of ln rho) for one simulated machine."""
    power = 2 if stat == "rmse" else 1
    scale = 0.5 if stat == "rmse" else 1.0
    seq2, duet2 = [], []          # per session: lists of |error|^power
    for s in range(SESSIONS):
        seq2.append([abs(sd_seq_by_session[s] * draw(dist, rng)) ** power for _ in range(per_session)])
        duet2.append([abs(sd_duet_by_session[s] * draw(dist, rng)) ** power for _ in range(per_session)])
    rho_hat = math.exp(scale * math.log(sum(map(sum, seq2)) / sum(map(sum, duet2))))
    idx = range(per_session)
    logs = []
    for _ in range(BOOT):
        a = b = 0.0
        for s in range(SESSIONS):
            pick = rng.choices(idx, k=per_session)
            qs, qd = seq2[s], duet2[s]
            for i in pick:
                a += qs[i]
                b += qd[i]
        logs.append(scale * math.log(a / b))
    logs.sort()
    return rho_hat, logs


def pct(sorted_vals, p):
    k = p * (len(sorted_vals) - 1)
    lo = int(math.floor(k))
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (k - lo) * (sorted_vals[hi] - sorted_vals[lo])


def classify(rho_hat, logs, machines):
    a = 0.05 / machines
    lo_s, hi_s = math.exp(pct(logs, a / 2)), math.exp(pct(logs, 1 - a / 2))
    lo90, hi90 = math.exp(pct(logs, 0.05)), math.exp(pct(logs, 0.95))
    if lo90 > 1.0 / SESOI and hi90 < SESOI:
        return "EQ"
    if lo_s > 1.0:
        return "ADV"
    if hi_s < 1.0:
        return "REV"
    return "INC"


def scenario(label, per_session, dist, sd_seq, sd_duet, machines=2):
    n = per_session * SESSIONS
    for stat in ("mae", "rmse"):
        rng = random.Random(SEED)   # same stream start for every scenario and statistic
        counts = {"ADV": 0, "EQ": 0, "REV": 0, "INC": 0}
        for _ in range(SIMS):
            rho_hat, logs = one_machine(rng, per_session, dist, sd_seq, sd_duet, stat)
            counts[classify(rho_hat, logs, machines)] += 1
        if stat == "rmse":
            true_rho = math.sqrt(sum(x * x for x in sd_seq) / sum(x * x for x in sd_duet))
        else:
            true_rho = sum(sd_seq) / sum(sd_duet)
        print(f"{label:<40} n={n:>3} M={machines} dist={dist:<6} stat={stat:<4} true_rho={true_rho:5.2f} | "
              + " ".join(f"{k}={counts[k] / SIMS:5.3f}" for k in ("ADV", "EQ", "REV", "INC")))
        sys.stdout.flush()


def main():
    print(f"seed={SEED} sims={SIMS} boot={BOOT} sessions={SESSIONS} SESOI={SESOI} "
          f"(Monte Carlo SE of a proportion p: sqrt(p(1-p)/{SIMS}); at p=0.8 -> {math.sqrt(0.16 / SIMS):.3f})")
    print("== A. homogeneous sessions, n = 60 A/A triples per machine (6 sessions x 10), two machines in the family ==")
    for dist in ("normal", "t4"):
        for rho in (1.0, 1.25, 1.5, 2.0, 3.0, 1 / 1.5, 0.5):
            scenario(f"A rho={rho:.3f}", 10, dist, [rho] * 6, [1.0] * 6)
    print("== B. mixed sessions: 3 IDLE (both layouts sd 1) + 3 IN-USE (DUET sd d, SEQ sd d*r), n = 60 ==")
    for dist in ("normal", "t4"):
        for d, r in ((1.0, 2.0), (1.5, 2.0), (1.5, 3.0), (2.0, 1.0)):
            scenario(f"B inuse: duet_sd={d} seq/duet={r}", 10, dist, [1, 1, 1, d * r, d * r, d * r], [1, 1, 1, d, d, d])
    print("== C. smaller and larger n (homogeneous) ==")
    for per_session, tag in ((8, "48 = floor for analysis"), (10, "60 = planned"), (13, "78 ~ 8 sessions cap")):
        for dist in ("normal", "t4"):
            for rho in (1.0, 1.5, 2.0):
                scenario(f"C {tag}; rho={rho}", per_session, dist, [rho] * 6, [1.0] * 6)
    print("== D. single-machine family (M = 1: only one machine measured), n = 60 ==")
    for dist in ("normal", "t4"):
        for rho in (1.0, 1.5, 2.0):
            scenario(f"D rho={rho}", 10, dist, [rho] * 6, [1.0] * 6, machines=1)


if __name__ == "__main__":
    main()
