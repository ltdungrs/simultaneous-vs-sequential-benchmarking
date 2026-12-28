#!/usr/bin/env python3
"""H02N1 protocol_lock evidence (round 2): every derived number quoted in protocol_lock.md that is not a simulation result.

Standard library only. Reads no file. No measurement: the timing inputs in section 1 are ASSUMPTIONS, checked later by
the instrument check (item IC11). Run:  python3 pl_calc.py > pl_calc_stdout.txt
IDs in square brackets are the handles protocol_lock.md refers to (pl_calc_stdout.txt#<ID>).
Round 2 changes: one machine (the Mac) is the primary path; session and instrument-check watchdogs; interval levels
taken from pl_size_sim_stdout.txt#A-CHOICE (pl_refcheck.py asserts the two constants below equal that line);
new instrument-check items IC13, IC14; thresholds that had no line in round 1 (memory, sleep rule, disk).
"""
import math

# ---------------------------------------------------------------- design constants (locked in protocol_lock.md)
T0 = 2.0            # target timed seconds of one trial of version A
R = 10              # trials per side per comparison (pair-trials in DUET)
WORKLOADS = 5
AA_PER_SESSION = 10
INJ_PER_SESSION = 5
SESSIONS_PLANNED = 6      # per machine
SESSIONS_CAP = 8          # per machine, started
INJ = 0.05                # injected extra work of version B
CTRL = 0.50               # positive control used only in the instrument check
SESOI = 1.5
SKEW_FRAC = 0.02
IC_ATTEMPTS_CAP = 3       # counted attempts per machine
A_NOM = 0.025             # two-sided nominal level of the ADV / REV interval   (pl_size_sim_stdout.txt#A-CHOICE)
A_EQ = 0.03               # one-sided nominal level of the equivalence interval (pl_size_sim_stdout.txt#A-CHOICE)
BOOT = 10000
SESSION_WATCHDOG = 68 * 60.0     # s; no trial is launched after this much session time
SESSION_FINALISE = 2 * 60.0      # s; allowance for the trial in flight (<= 20 s), packaging and hashes
IC_WATCHDOG = 19 * 60.0
IC_FINALISE = 60.0
MAC_MEM_BYTES = 19327352832      # hw.memsize, protocol_evidence/mac_readonly_commands_stdout.txt
Y545_MEM_GB = 32                 # 00_meta/devices.json
MAC_CORES = 11                   # hw.ncpu, same evidence file

# ---------------------------------------------------------------- assumptions, not measured
LAUNCH = 0.30       # s, interpreter start + imports + data build
WARM_FRAC = 0.25    # warm-up iterations as a fraction of N_A
HANDSHAKE = 0.05    # s, READY/GO exchange
TRIPLE_OVERHEAD = 6.0     # s, power reads, diagnostics, checkpoint write
SESSION_OVERHEAD = 180.0  # s, pre-flight with the smoke triple, packaging, hashes
TRIAL_LINE_BYTES = 700    # assumed size of one line of trials.jsonl


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_ppf(p):
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if norm_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def t_pdf(x, df):
    return math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi) * (1 + x * x / df) ** (-(df + 1) / 2)


def t_cdf(x, df, steps=20000):
    a, b = 0.0, abs(x)                      # Simpson integration of the density from 0 to |x|
    h = (b - a) / steps
    s = t_pdf(a, df) + t_pdf(b, df)
    for i in range(1, steps):
        s += (4 if i % 2 else 2) * t_pdf(a + i * h, df)
    area = s * h / 3
    return 0.5 + area if x >= 0 else 0.5 - area


def t_ppf(p, df):
    lo, hi = 0.0, 50.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if t_cdf(mid, df, 4000) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def wilson(k, n, z=1.959964):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def binom_tail_ge(n, k, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def trial(timed):
    return LAUNCH + WARM_FRAC * T0 + HANDSHAKE + timed


def triple_seconds(extra):
    a, b = trial(T0), trial(T0 * (1 + extra))
    seq = R * a + R * b
    rmit = R * a + R * b
    duet = R * max(a, b)          # the two processes of a pair-trial run side by side
    return seq, rmit, duet, seq + rmit + duet + TRIPLE_OVERHEAD


print("== 1. Time arithmetic (ASSUMED inputs: launch %.2f s, warm-up %.2f x T0, handshake %.2f s, T0 %.1f s, R %d) ==" % (LAUNCH, WARM_FRAC, HANDSHAKE, T0, R))
aa = triple_seconds(0.0)
inj = triple_seconds(INJ)
ctl = triple_seconds(CTRL)
print("[T-AA]   A/A triple: SEQ %.1f s + RMIT %.1f s + DUET %.1f s + overhead %.1f s = %.1f s" % (aa[0], aa[1], aa[2], TRIPLE_OVERHEAD, aa[3]))
print("[T-INJ]  +5%% triple: SEQ %.1f s + RMIT %.1f s + DUET %.1f s + overhead = %.1f s" % (inj[0], inj[1], inj[2], inj[3]))
print("[T-CTL]  +50%% control triple (instrument check only): %.1f s" % ctl[3])
sess = AA_PER_SESSION * aa[3] + INJ_PER_SESSION * inj[3] + SESSION_OVERHEAD
print("[T-SESS] one session = %d A/A + %d injected triples + %.0f s overhead = %.1f s = %.1f min" % (AA_PER_SESSION, INJ_PER_SESSION, SESSION_OVERHEAD, sess, sess / 60))
TRIPLE_HARD = 240.0
print("[T-HARD] instrument-check limit for one A/A triple: %.0f s (item IC11) = %.2f times the expected %.1f s" % (TRIPLE_HARD, TRIPLE_HARD / aa[3], aa[3]))
sess_bound = SESSION_WATCHDOG + SESSION_FINALISE
print("[T-WATCH] session watchdog: no trial is launched after %.0f min (= 15 x %.0f s + 480 s = %.0f s; %.2f times the expected session); "
      "with %.0f s for the trial in flight, packaging and hashes a session occupies at most %.0f min"
      % (SESSION_WATCHDOG / 60, TRIPLE_HARD, 15 * TRIPLE_HARD + 480, SESSION_WATCHDOG / sess, SESSION_FINALISE, sess_bound / 60))
print("[T-NOWATCH] without the watchdog the trial timeout alone would allow 60 trials x 20 s = %.0f min per triple and %.1f h per session"
      % (60 * 20 / 60, 15 * 60 * 20 / 3600))
calib = WORKLOADS * (1.0 + 3 * trial(T0))
sync = 20 * trial(T0)
dur_ctl = 3 * (LAUNCH + HANDSHAKE + 1.0)
skew_ctl = 5 * (trial(T0) + 0.2)
ic = calib + sync + aa[3] + ctl[3] + dur_ctl + skew_ctl + 30.0
ic_bound = IC_WATCHDOG + IC_FINALISE
print("[T-IC]   instrument check = calibration %.1f s + 20 sync pair-trials %.1f s + A/A control %.1f s + +50%% control %.1f s "
      "+ known-duration control %.1f s + known-skew control %.1f s + 30 s = %.1f s = %.1f min; watchdog %.0f min, occupies at most %.0f min"
      % (calib, sync, aa[3], ctl[3], dur_ctl, skew_ctl, ic, ic / 60, IC_WATCHDOG / 60, ic_bound / 60))
plan1 = (SESSIONS_PLANNED * sess + ic) / 3600
cap1 = (SESSIONS_CAP * sess_bound + IC_ATTEMPTS_CAP * ic_bound) / 3600
print("[H-PLAN-1] planned machine-hours, one machine (the Mac): %d sessions x %.1f min + 1 instrument check x %.1f min = %.2f h"
      % (SESSIONS_PLANNED, sess / 60, ic / 60, plan1))
print("[H-CAP-1]  hard cap, one machine: %d sessions x %.0f min + %d instrument checks x %.0f min = %.0f min = %.2f h"
      % (SESSIONS_CAP, sess_bound / 60, IC_ATTEMPTS_CAP, ic_bound / 60, cap1 * 60, cap1))
print("[H-PLAN-2] if the optional second machine also runs: planned %.2f h in all" % (2 * plan1))
print("[H-CAP-2]  if the optional second machine also runs: hard cap %.2f h in all, %d sessions, %d counted instrument checks "
      "(the figures recorded in research_pipeline/NEEDS_USER.md, H02N1-PROTOCOL-1: 16 sessions, 6 instrument checks, 20.67 machine-hours)"
      % (2 * cap1, 2 * SESSIONS_CAP, 2 * IC_ATTEMPTS_CAP))
print("[RUNS-1]  runs started on the Mac by the worker agent: planned 1 self-test + 1 state check + 1 instrument check + %d sessions = %d; "
      "cap %d sessions + %d counted instrument checks = %d measuring runs"
      % (SESSIONS_PLANNED, SESSIONS_PLANNED + 3, SESSIONS_CAP, IC_ATTEMPTS_CAP, SESSIONS_CAP + IC_ATTEMPTS_CAP))
n_aa = SESSIONS_PLANNED * AA_PER_SESSION
n_inj = SESSIONS_PLANNED * INJ_PER_SESSION
print("[N-PLAN] per machine: A/A triples %d, injected triples %d, all triples %d; per workload: A/A %d, injected %d"
      % (n_aa, n_inj, n_aa + n_inj, n_aa // WORKLOADS, n_inj // WORKLOADS))
print("[N-FLOOR] floor for a machine's primary analysis: 80%% of %d = %d valid A/A triples; a session is COMPLETE with at least "
      "80%% of 15 = %d valid triples of which at least 80%% of %d = %d are A/A; %d COMPLETE sessions therefore give at least %d valid A/A triples"
      % (n_aa, int(0.8 * n_aa), int(0.8 * 15), AA_PER_SESSION, int(0.8 * AA_PER_SESSION), SESSIONS_PLANNED, SESSIONS_PLANNED * int(0.8 * AA_PER_SESSION)))
print("[OLD-PLAN] earlier plans: pivot_2026-12-23/evidence/out_N1rev_calc_stdout.txt section 4 had 41.7 h + 5.0 h = 46.7 h on two machines; "
      "round 1 of this protocol had 8.33 h on two machines; this round plans %.2f h on one machine = %.1f%% of 46.7 h" % (plan1, 100 * plan1 / 46.7))

print("== 2. Primary contrast (ratio of mean absolute errors): interval levels and a normal approximation ==")
print("[LEVELS] from pl_size_sim_stdout.txt#A-CHOICE: a_nom = %g -> two-sided %g%% interval, percentiles %g and %g of the bootstrap values; "
      "a_eq = %g -> two-sided %g%% interval, percentiles %g and %g"
      % (A_NOM, 100 * (1 - A_NOM), 100 * A_NOM / 2, 100 * (1 - A_NOM / 2), A_EQ, 100 * (1 - 2 * A_EQ), 100 * A_EQ, 100 * (1 - A_EQ)))
print("[B-COUNT] with B = %d bootstrap values, %.0f lie below the lower ADV/REV percentile and %.0f below the lower equivalence percentile"
      % (BOOT, BOOT * A_NOM / 2, BOOT * A_EQ))
for n in (48, 60):
    se = math.sqrt(2.0 * (math.pi / 2 - 1) / n)
    zc = norm_ppf(1 - A_NOM / 2)
    print("[MAE-MDE-n%d] normal approximation only (the simulation is the evidence): n=%d, SE(ln rho) ~ sqrt(2 (pi/2 - 1) / n) = %.4f, "
          "critical z = %.3f, ratio detectable with 80%% power ~ %.3f" % (n, n, se, zc, math.exp((zc + norm_ppf(0.80)) * se)))
print("[RESCALE] drawing n_h values with replacement from n_h understates a variance by the factor (n_h - 1)/n_h: for n_h = 10 the "
      "standard deviation is %.3f of the true one, for n_h = 8 it is %.3f; drawing n_h - 1 removes that factor"
      % (math.sqrt(9 / 10), math.sqrt(7 / 8)))
print("[LIT-RATIO] Drozdik 2023, conclusion (quoted in pivot_2026-12-23/investor_H02_N1_round1.md, B5): sequential 'had issues detecting even 10%%', "
      "duet detected '3 - 5%%' in the shared VM -> ratio of detectable slowdowns at least %.1f (10/5) and up to %.2f (10/3)" % (10 / 5, 10 / 3))
print("[SESOI]  an error-scale ratio of %.1f means %.2f times as many trials for the same precision (ratio squared)" % (SESOI, SESOI ** 2))

print("== 3. Secondary proportions: 95% Wilson intervals ==")
for label, k, n in (("false-alarm rate, 3 of 60 A/A (5%)", 3, 60), ("detection rate, 15 of 30 injected (50%)", 15, 30),
                    ("detection rate, 27 of 30 injected (90%)", 27, 30), ("interval coverage, 86 of 90 (95.6%)", 86, 90)):
    lo, hi = wilson(k, n)
    print("[W-%d-%d] %s: %.3f to %.3f (width %.3f)" % (k, n, label, lo, hi, hi - lo))
print("[BIAS-30] smallest mean error on 30 injected triples detectable at alpha 0.05, power 0.80, in units of the SD of the error: %.3f"
      % ((norm_ppf(0.975) + norm_ppf(0.80)) / math.sqrt(n_inj)))

print("== 4. Can one comparison see +5%? (95% interval excludes 0 with probability 0.80) ==")
theta = math.log(1 + INJ)
print("[THETA]  true log ratio of the injected pair = ln(1.05) = %.5f; control ln(1.50) = %.5f" % (theta, math.log(1 + CTRL)))
t18, t9 = t_ppf(0.975, 18), t_ppf(0.975, 9)
t18b, t9b = t_ppf(0.80, 18), t_ppf(0.80, 9)
print("[TQ]     t quantiles by numerical integration: t(0.975,18)=%.4f t(0.80,18)=%.4f t(0.975,9)=%.4f t(0.80,9)=%.4f" % (t18, t18b, t9, t9b))
cv_seq = theta / ((t18 + t18b) * math.sqrt(2.0 / R))
print("[CV-SEQ] unpaired layouts (Welch, R=%d per side): per-trial CV must be <= %.4f (%.2f%%)" % (R, cv_seq, 100 * cv_seq))
for kappa in (1.0, 0.5, 0.25):
    cv_duet = theta / ((t9 + t9b) * math.sqrt(2.0 * kappa / R))
    print("[CV-DUET-k%.2f] paired layout, cancellation factor kappa=%.2f: per-trial CV must be <= %.4f (%.2f%%)" % (kappa, kappa, cv_duet, 100 * cv_duet))

print("== 5. Instrument-check thresholds ==")
print("[IC-RES]  timer resolution limit 1e-6 s against the shortest accepted trial 0.8 x T0 = %.1f s: relative quantisation <= %.2e" % (0.8 * T0, 1e-6 / (0.8 * T0)))
print("[IC-CAL]  calibration window: %.2f s to %.2f s (0.8 x T0 to 1.25 x T0); N_A a multiple of 20 so that 1.05 x N_A and 1.5 x N_A are whole numbers; N_A >= 100 so that one iteration is <= %.1f%% of a trial"
      % (0.8 * T0, 1.25 * T0, 100.0 / 100))
skew = SKEW_FRAC * T0
print("[IC-SKEW] start-skew limit = %.0f%% of T0 = %.0f ms; A/A overlap then >= %.0f%%; a drift of 1%% per second shifts one pair by at most %.3f%%" % (100 * SKEW_FRAC, 1000 * skew, 100 * (1 - SKEW_FRAC), 1.0 * skew))
for p in (0.99, 0.97, 0.90, 0.80):
    print("[IC-SYNC-p%.2f] if a pair-trial meets the skew limit with probability %.2f, P(at least 19 of 20) = %.3f" % (p, p, binom_tail_ge(20, 19, p)))
lo_c, hi_c = 1.25, 1.80
lo_a, hi_a = 0.80, 1.25
# 0.234 below is an illustration, not a threshold: the upper controlled-condition CV that Alzhrani 2026 (DOI 10.3389/fcomp.2026.1928487,
# section 4.2) reports for two Windows laptops, as recorded in pivot_2026-12-23/evidence/N1_revised_log.txt PART 3, E3.
for cv in (0.01, 0.05, 0.10, 0.234):
    se = cv * math.sqrt(2.0 / R)
    p_ctl = norm_cdf((math.log(hi_c) - math.log(1 + CTRL)) / se) - norm_cdf((math.log(lo_c) - math.log(1 + CTRL)) / se)
    p_aa = norm_cdf(math.log(hi_a) / se) - norm_cdf(math.log(lo_a) / se)
    print("[IC-CTL-cv%.3f] per-trial CV %.1f%% (independent sides): SE=%.4f; P(+50%% estimate in [%.2f, %.2f]) = %.4f; P(A/A estimate in [%.2f, %.2f]) = %.4f; P(all 6 control estimates pass) = %.4f"
          % (cv, 100 * cv, se, lo_c, hi_c, p_ctl, lo_a, hi_a, p_aa, (p_ctl * p_aa) ** 3))
print("[IC-CTL-WINDOW] on the log scale the +50%% window accepts %.1f%% to %.1f%% of the true effect: IC10 shows the sign and the gross size, not accuracy at the 5%% level"
      % (100 * math.log(lo_c) / math.log(1 + CTRL), 100 * math.log(hi_c) / math.log(1 + CTRL)))
print("[IC-CTL-BUG] what IC10 can expose: sides swapped -> estimate %.3f; injected work lost -> 1.000; one side only misread by 1000 -> 1500 or 0.0015; all outside [%.2f, %.2f]. "
      "What IC10 cannot expose: a unit error common to both sides (the ratio is unchanged: 1.500 stays 1.500)" % (1 / (1 + CTRL), lo_c, hi_c))
dur_lo, dur_hi, dur_true = 0.99, 1.25, 1.0
print("[IC-DUR]  known-duration control (IC13): a timed region that sleeps %.3f s must be reported as %.2f s to %.2f s; a reading 1000 times too small (%.3f s) "
      "or too large (%.0f s) misses the window by a factor of at least %.0f; the window allows %.0f%% over-sleep"
      % (dur_true, dur_lo, dur_hi, dur_true / 1000, dur_true * 1000, min(dur_lo / (dur_true / 1000), dur_true * 1000 / dur_hi), 100 * (dur_hi - dur_true) / dur_true))
sk_inj, sk_lo, sk_hi = 0.200, 0.18, 0.40
print("[IC-SKEWCTL] known-skew control (IC14): the second GO is delayed by %.3f s; the measured start skew must be %.2f s to %.2f s and every such pair must be "
      "rejected by the %.0f ms rule (the lower end of the window is %.1f times the rule); a reading 1000 times too small would be %.4f s and would pass the rule unnoticed without this control"
      % (sk_inj, sk_lo, sk_hi, 1000 * skew, sk_lo / skew, sk_inj / 1000))
tmin = 30.0
least = (2 * R + 2 * R + R) * 0.8 * T0
print("[IC-TMIN] lower limit for the A/A control triple in IC11: %.0f s. The timed work alone is at least (20 + 20 + 10) x 0.8 x T0 = %.0f s when calibration holds, "
      "so a correct run cannot fall below the limit; a session clock reading 1000 times too small would show %.2f s for the expected %.1f s and fail"
      % (tmin, least, aa[3] / 1000, aa[3]))
for d1 in (0.05, 0.20):
    ratio = (1 + INJ) * (1 + d1 / 21.0) / (1 + d1 / 20.0)
    print("[IC-WARM-%.2f] if the first of 20 sub-blocks is %.0f%% slower than the rest, the injected time ratio is %.5f instead of %.2f: %.3f%% of the injected effect"
          % (d1, 100 * d1, ratio, 1 + INJ, 100 * abs(math.log(ratio) - theta) / theta))
mem = 256 * 2 ** 20
print("[IC-MEM]  memory limit per trial process (IC7): 256 MiB = %.2f%% of the Mac's %d bytes; two processes at once %.2f%%; on the optional %d GB machine %.2f%% and %.2f%%. "
      "The largest buffer a workload builds is 1 MiB (sha256_chain), so the limit is %d times that buffer"
      % (100 * mem / MAC_MEM_BYTES, MAC_MEM_BYTES, 200 * mem / MAC_MEM_BYTES, Y545_MEM_GB,
         100 * mem / (Y545_MEM_GB * 2 ** 30), 200 * mem / (Y545_MEM_GB * 2 ** 30), mem // 2 ** 20))

print("== 6. Session-level numbers ==")
v4 = 0.1
print("[V4-THR]  sleep rule: the two counters compared are driven by the same time base and differ only by the time the machine slept; without sleep their "
      "difference over a triple is the read gap. Limit %.1f s = %.3f%% of an expected triple (%.1f s); on the Mac it is %.1e times the reported clock resolution (4.2e-08 s, "
      "protocol_evidence/mac_round2_docs_stdout.txt); on Windows it is %.1f clock ticks if the tick is 1/64 s (tick length UNVERIFIED on the Y545)"
      % (v4, 100 * v4 / aa[3], aa[3], v4 / 4.2e-8, v4 * 64))
print("[V-TIMEOUT] trial hard timeout = 10 x T0 = %.0f s; DUET re-tries per comparison: at most 3 extra pair-trials" % (10 * T0))
print("[POWER-READS] mains power is read 4 times per triple (start, after each of the first two layouts, end); the longest stretch between two reads is one layout, about %.0f s; "
      "an unplug-and-replug shorter than that between two reads is not seen" % max(inj[0], inj[1]))
print("[DAYS]     at most 2 sessions per machine per calendar day -> %d planned sessions need >= %d days; cap %d sessions need >= %d days"
      % (SESSIONS_PLANNED, math.ceil(SESSIONS_PLANNED / 2), SESSIONS_CAP, math.ceil(SESSIONS_CAP / 2)))
print("[TECH-STOP] technical stop counts a session as bad when fewer than 8 of 15 triples are valid: 7/15 = %.1f%%, 8/15 = %.1f%%" % (100 * 7 / 15, 100 * 8 / 15))
print("[CAL-CAP]  calendar cap per machine: 21 days from its first counted session = %.1f times the minimum of %d days" % (21 / math.ceil(SESSIONS_PLANNED / 2), math.ceil(SESSIONS_PLANNED / 2)))
print("[TRIALS]   trial processes per triple: SEQ %d + RMIT %d + DUET %d = %d; per session %d" % (2 * R, 2 * R, 2 * R, 6 * R, 15 * 6 * R))
raw_mb = 15 * 6 * R * TRIAL_LINE_BYTES / 1e6
print("[DISK]     raw data per session: %d trial lines x %d bytes (ASSUMED line size) = %.2f MB; the 1 GB free-disk limit is %.0f times that"
      % (15 * 6 * R, TRIAL_LINE_BYTES, raw_mb, 1000 / raw_mb))
print("[CLASS]    usage classes (descriptive only): 'other-process CPU >= 100%%' is one core = %.1f%% of the Mac's %d cores; a class is summarised by a ratio only "
      "with at least 12 valid A/A triples = %.0f%% of the planned %d" % (100 / MAC_CORES, MAC_CORES, 100 * 12 / n_aa, n_aa))
print("[CONV]     conventions, not derived from a calculation: 60 minutes between sessions (%.2f times the expected session), 3 consecutive counted refusals, "
      "2 sessions per day, 120 s of no keyboard or pointer input for 'no person at the machine'" % (3600 / sess))
