#!/usr/bin/env python3
"""H02N1 protocol_lock evidence (round 2): false-difference rate, false-equivalence rate and power of the
locked primary decision rule, for ONE machine (the confirmatory family has one test: the Mac).

Standard library only, fixed seeds, no measurement, reads no file. Uses several processes; the output does not
depend on how many (fixed blocks of machines, each with its own seed, summed in order).
Run:  python3 pl_size_sim.py > pl_size_sim_stdout.txt        (about 60 minutes on 10 processes)
      python3 pl_size_sim.py --quick                         (small counts, a syntax and plumbing test only)

Rule simulated (protocol_lock.md P1), per machine:
  e_c,L   error of the log-ratio estimate of A/A comparison c in layout L (truth 0); here drawn from a stated distribution
  rho_hat = sum_c |e_c,SEQ| / sum_c |e_c,DUET|                 (ratio of mean absolute errors, same n in both)
  bootstrap replicate: in every session h, draw m_h = n_h - 1 of its n_h A/A triples with replacement, the same
           triples for both layouts; rho* from the pooled draws; B replicates; percentile interval of ln rho*
           (m_h = n_h - 1 instead of n_h: with n_h draws the bootstrap variance is too small by the factor
            (n_h - 1)/n_h; the reviewer measured that shortfall in 06_reviews/checks/protocol_round1/revp1_size_sim_stdout.txt)
  EQ  : the two-sided (1 - 2 a_eq) interval lies inside (1/1.5, 1.5)              (checked first)
  ADV : not EQ and the lower end of the two-sided (1 - a_nom) interval is above 1
  REV : not EQ and the upper end of that interval is below 1
  INC : none of the above
Phase A picks a_nom and a_eq from fixed grids by a fixed rule (largest grid value whose worst rate + 2 Monte Carlo
standard errors is at most SELECT_AT); phase B re-estimates everything on fresh machines and tests against TARGET.
"""
import math
import multiprocessing
import os
import random
import sys

SESOI = 1.5
SESSIONS = 6
GRID_NOM = (0.05, 0.04, 0.03, 0.025, 0.02, 0.01)     # two-sided nominal levels tried for ADV / REV
GRID_EQ = (0.05, 0.04, 0.03, 0.025, 0.02, 0.01)      # one-sided nominal levels tried for EQ
TARGET = 0.05                                         # the error rate the protocol states
SELECT_AT = 0.045                                     # phase A selects against a stricter line: it has fewer machines and
                                                      # fewer bootstrap draws than phase B, and phase B must still hold TARGET
BLOCK = 100                                           # machines per block (one seed per block)
SEED_A = 2026122401
SEED_B = 2026122402
QUICK = "--quick" in sys.argv
PROCS = min(10, os.cpu_count() or 1)


def draw(dist, rng):
    if dist == "normal":
        return rng.gauss(0.0, 1.0)
    z = rng.gauss(0.0, 1.0)                           # Student t with 4 df, rescaled to unit variance
    chi2 = rng.gauss(0.0, 1.0) ** 2 + rng.gauss(0.0, 1.0) ** 2 + rng.gauss(0.0, 1.0) ** 2 + rng.gauss(0.0, 1.0) ** 2
    return z / math.sqrt(chi2 / 4.0) / math.sqrt(2.0)


def pct(v, p):
    k = p * (len(v) - 1)
    lo = int(k)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (k - lo) * (v[hi] - v[lo])


def one_block(args):
    """Simulate BLOCK machines of one scenario; return counts per grid value."""
    seed, per_session, dist, sd_seq, sd_duet, boot, machines = args
    rng = random.Random(seed)
    choices = rng.choices
    lnS = math.log(SESOI)
    excl_lo = [0] * len(GRID_NOM)        # lower end above 1  (interval excludes 1 on the ADV side)
    excl_hi = [0] * len(GRID_NOM)        # upper end below 1
    inside = [0] * len(GRID_EQ)          # interval inside the equivalence bounds
    cell = {}                            # (i_nom, i_eq) -> [ADV, EQ, REV, INC]
    s1 = s2 = sb = 0.0
    m = per_session - 1
    for _ in range(machines):
        pops = []
        a = b = 0.0
        for h in range(SESSIONS):
            pop = []
            for _i in range(per_session):
                x = abs(sd_seq[h] * draw(dist, rng))
                y = abs(sd_duet[h] * draw(dist, rng))
                a += x
                b += y
                pop.append(complex(x, y))
            pops.append(pop)
        est = math.log(a / b)
        logs = []
        for _r in range(boot):
            t = 0j
            for pop in pops:
                t += sum(choices(pop, k=m))
            logs.append(math.log(t.real / t.imag))
        logs.sort()
        mean = sum(logs) / boot
        sb += sum((v - mean) ** 2 for v in logs) / (boot - 1)
        s1 += est
        s2 += est * est
        los = [pct(logs, g / 2) for g in GRID_NOM]
        his = [pct(logs, 1 - g / 2) for g in GRID_NOM]
        eqs = [pct(logs, g) > -lnS and pct(logs, 1 - g) < lnS for g in GRID_EQ]
        for i in range(len(GRID_NOM)):
            if los[i] > 0:
                excl_lo[i] += 1
            if his[i] < 0:
                excl_hi[i] += 1
        for j in range(len(GRID_EQ)):
            if eqs[j]:
                inside[j] += 1
        for i in range(len(GRID_NOM)):
            for j in range(len(GRID_EQ)):
                c = cell.setdefault((i, j), [0, 0, 0, 0])
                if eqs[j]:
                    c[1] += 1
                elif los[i] > 0:
                    c[0] += 1
                elif his[i] < 0:
                    c[2] += 1
                else:
                    c[3] += 1
    return excl_lo, excl_hi, inside, cell, s1, s2, sb, machines


def run(pool, seed_base, idx, per_session, dist, sd_seq, sd_duet, boot, machines):
    blocks = [(seed_base + idx * 1000003 + k, per_session, dist, sd_seq, sd_duet, boot, min(BLOCK, machines - k * BLOCK))
              for k in range((machines + BLOCK - 1) // BLOCK)]
    tot = None
    for r in pool.imap(one_block, blocks):
        if tot is None:
            tot = [list(r[0]), list(r[1]), list(r[2]), {k: list(v) for k, v in r[3].items()}, r[4], r[5], r[6], r[7]]
        else:
            for q in (0, 1, 2):
                for i, v in enumerate(r[q]):
                    tot[q][i] += v
            for k, v in r[3].items():
                for i in range(4):
                    tot[3][k][i] += v[i]
            for q in (4, 5, 6, 7):
                tot[q] += r[q]
    return tot


def se(p, n):
    return math.sqrt(max(p * (1 - p), 0.0) / n)


def scenarios():
    """(label, kind, per_session, dist, sd_seq, sd_duet); kind: null | bound | power."""
    out = []
    for per, tag in ((10, "n=60"), (8, "n=48")):
        for dist in ("normal", "t4"):
            out.append((f"N {tag} {dist:<6} equal sessions      rho=1.00", "null", per, dist, [1.0] * 6, [1.0] * 6))
            out.append((f"N {tag} {dist:<6} 3 quiet + 3 busy x2 rho=1.00", "null", per, dist, [1, 1, 1, 2, 2, 2], [1, 1, 1, 2, 2, 2]))
            out.append((f"E {tag} {dist:<6} equal sessions      rho=1.50", "bound", per, dist, [1.5] * 6, [1.0] * 6))
            out.append((f"E {tag} {dist:<6} 3 quiet + 3 busy x2 rho=1.50", "bound", per, dist, [1.5, 1.5, 1.5, 3, 3, 3], [1, 1, 1, 2, 2, 2]))
    for per, tag in ((10, "n=60"), (8, "n=48")):
        for dist in ("normal", "t4"):
            out.append((f"P {tag} {dist:<6} equal sessions      rho=2.00", "power", per, dist, [2.0] * 6, [1.0] * 6))
    for dist in ("normal", "t4"):
        out.append((f"P n=60 {dist:<6} equal sessions      rho=1.25", "power", 10, dist, [1.25] * 6, [1.0] * 6))
        out.append((f"P n=60 {dist:<6} equal sessions      rho=3.00", "power", 10, dist, [3.0] * 6, [1.0] * 6))
        out.append((f"P n=60 {dist:<6} quiet rho 1, busy SEQ x2 (MAE ratio 1.50)", "power", 10, dist, [1, 1, 1, 2, 2, 2], [1, 1, 1, 1, 1, 1]))
        out.append((f"P n=60 {dist:<6} equal sessions      rho=0.50", "power", 10, dist, [0.5] * 6, [1.0] * 6))
    return out


def main():
    sc = scenarios()
    n_a = 200 if QUICK else 10000
    boot_a = 200 if QUICK else 2000
    n_b = 200 if QUICK else 20000
    n_b_pow = 200 if QUICK else 5000
    boot_b = 200 if QUICK else 10000
    print(f"python {sys.version.split()[0]} | SESOI {SESOI} | sessions {SESSIONS} | resample m_h = n_h - 1 | target {TARGET} | phase A selects at {SELECT_AT} | quick={QUICK}")
    print(f"grids: a_nom {GRID_NOM} ; a_eq {GRID_EQ}")
    with multiprocessing.Pool(PROCS) as pool:
        print(f"== PHASE A: calibration. seed base {SEED_A}; {n_a} machines per scenario; B = {boot_a} ==")
        worst_nom = [0.0] * len(GRID_NOM)
        worst_eq = [0.0] * len(GRID_EQ)
        for idx, (label, kind, per, dist, sq, sd) in enumerate(sc):
            if kind == "power":
                continue
            t = run(pool, SEED_A, idx, per, dist, sq, sd, boot_a, n_a)
            n = t[7]
            if kind == "null":
                rates = [(t[0][i] + t[1][i]) / n for i in range(len(GRID_NOM))]
                print(f"[A-{idx:02d}] {label} | P(interval excludes 1) at a_nom "
                      + " ".join(f"{g}:{r:.4f}" for g, r in zip(GRID_NOM, rates)) + f" | MC se at 0.05: {se(0.05, n):.4f}")
                for i, r in enumerate(rates):
                    worst_nom[i] = max(worst_nom[i], r + 2 * se(r, n))
            else:
                rates = [t[2][j] / n for j in range(len(GRID_EQ))]
                print(f"[A-{idx:02d}] {label} | P(EQ) at a_eq "
                      + " ".join(f"{g}:{r:.4f}" for g, r in zip(GRID_EQ, rates)) + f" | MC se at 0.05: {se(0.05, n):.4f}")
                for j, r in enumerate(rates):
                    worst_eq[j] = max(worst_eq[j], r + 2 * se(r, n))
            sys.stdout.flush()
        print("[A-WORST-NOM] largest (rate + 2 se) over the null scenarios: " + " ".join(f"{g}:{w:.4f}" for g, w in zip(GRID_NOM, worst_nom)))
        print("[A-WORST-EQ]  largest (rate + 2 se) over the boundary scenarios: " + " ".join(f"{g}:{w:.4f}" for g, w in zip(GRID_EQ, worst_eq)))
        ok_nom = [i for i, w in enumerate(worst_nom) if w <= SELECT_AT]
        ok_eq = [j for j, w in enumerate(worst_eq) if w <= SELECT_AT]
        if not ok_nom or not ok_eq:
            print("[A-CHOICE] no grid value meets the target; the rule cannot be locked from this run")
            return 1
        i_nom, j_eq = ok_nom[0], ok_eq[0]            # grids are in decreasing order: first admissible = largest
        a_nom, a_eq = GRID_NOM[i_nom], GRID_EQ[j_eq]
        print(f"[A-CHOICE] selection rule: largest grid value whose worst (rate + 2 se) is <= {SELECT_AT} -> a_nom = {a_nom} "
              f"(two-sided {100 * (1 - a_nom):g}% interval, percentiles {100 * a_nom / 2:g} and {100 * (1 - a_nom / 2):g}); "
              f"a_eq = {a_eq} (two-sided {100 * (1 - 2 * a_eq):g}% interval, percentiles {100 * a_eq:g} and {100 * (1 - a_eq):g})")
        print(f"== PHASE B: verification on fresh machines. seed base {SEED_B}; B = {boot_b}; null and boundary scenarios "
              f"{n_b} machines, power scenarios {n_b_pow}; rule fixed at a_nom = {a_nom}, a_eq = {a_eq} ==")
        worst_fd = worst_fe = 0.0
        for idx, (label, kind, per, dist, sq, sd) in enumerate(sc):
            n_req = n_b_pow if kind == "power" else n_b
            t = run(pool, SEED_B, idx, per, dist, sq, sd, boot_b, n_req)
            n = t[7]
            adv, eq, rev, inc = (v / n for v in t[3][(i_nom, j_eq)])
            sd_true = math.sqrt(max(t[5] / n - (t[4] / n) ** 2, 0.0))
            sd_boot = math.sqrt(t[6] / n)
            line = (f"[B-{idx:02d}] {label} | machines {n} | ADV={adv:.4f} EQ={eq:.4f} REV={rev:.4f} INC={inc:.4f} "
                    f"| MC se of ADV {se(adv, n):.4f}, of EQ {se(eq, n):.4f}")
            if kind == "null":
                fd = adv + rev
                ex = (t[0][i_nom] + t[1][i_nom]) / n
                worst_fd = max(worst_fd, ex + 2 * se(ex, n))
                line += (f" | false difference ADV+REV = {fd:.4f} (MC se {se(fd, n):.4f}); interval excludes 1, EQ or not = {ex:.4f} "
                         f"(MC se {se(ex, n):.4f}); if a second machine also runs, at least one false difference = {1 - (1 - fd) ** 2:.4f}")
            if kind == "bound":
                worst_fe = max(worst_fe, eq + 2 * se(eq, n))
                line += f" | false equivalence EQ = {eq:.4f} (MC se {se(eq, n):.4f})"
            line += f" | sd of ln rho_hat {sd_true:.4f}, root mean bootstrap variance {sd_boot:.4f}, ratio {sd_boot / sd_true:.3f}"
            print(line)
            sys.stdout.flush()
        print(f"[B-WORST-FD] largest (P(interval excludes 1) + 2 se) over the null scenarios = {worst_fd:.4f} ; target {TARGET} ; "
              + ("HELD" if worst_fd <= TARGET else "NOT HELD"))
        print(f"[B-WORST-FE] largest (P(EQ) + 2 se) over the boundary scenarios = {worst_fe:.4f} ; target {TARGET} ; "
              + ("HELD" if worst_fe <= TARGET else "NOT HELD"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
