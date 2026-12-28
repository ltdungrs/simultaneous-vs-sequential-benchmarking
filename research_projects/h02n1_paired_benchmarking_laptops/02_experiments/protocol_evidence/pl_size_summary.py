#!/usr/bin/env python3
"""H02N1 protocol_lock evidence (round 2): ranges read mechanically from pl_size_sim_stdout.txt (phase B lines).
Standard library only; reads that one file; computes nothing but minima, maxima and sums.
Run from this folder:  python3 pl_size_summary.py > pl_size_summary_stdout.txt
"""
import pathlib
import re

text = (pathlib.Path(__file__).resolve().parent / "pl_size_sim_stdout.txt").read_text(encoding="utf-8")
rows = {}
for line in text.splitlines():
    m = re.match(r"\[(B-\d\d)\] (.*?) \| machines (\d+) \| ADV=([0-9.]+) EQ=([0-9.]+) REV=([0-9.]+) INC=([0-9.]+)", line)
    if m:
        rows[m.group(1)] = (m.group(2).strip(), int(m.group(3)), *(float(m.group(k)) for k in (4, 5, 6, 7)), line)


def pick(prefix, n=None, rho=None, dist=None):
    out = []
    for k, (label, _mach, adv, eq, rev, inc, line) in rows.items():
        if not label.startswith(prefix):
            continue
        if n and f"n={n}" not in label:
            continue
        if rho and f"rho={rho}" not in label and f"ratio {rho}" not in label:
            continue
        if dist and f" {dist}" not in label:
            continue
        out.append((k, label, adv, eq, rev, inc, line))
    return out


def rng(vals):
    return "%.4f to %.4f" % (min(vals), max(vals))


choice = [l for l in text.splitlines() if l.startswith("[A-CHOICE]")][0]
print("[S-CHOICE] " + choice[len("[A-CHOICE] "):])
null = pick("N ")
def fdval(r):
    return float(re.search(r"false difference ADV\+REV = ([0-9.]+)", r[6]).group(1))


fd = [fdval(r) for r in null]
print("[S-FD] false difference (ADV + REV when the true ratio is 1), %d null scenarios (n = 60 and n = 48, normal and t4, equal and unequal sessions): %s"
      % (len(null), rng(fd)))
fd60 = [fdval(r) for r in pick("N ", n=60)]
print("[S-FD-60] the same for the %d scenarios with n = 60: %s" % (len(fd60), rng(fd60)))
two = [float(re.search(r"at least one false difference = ([0-9.]+)", r[6]).group(1)) for r in null]
print("[S-FD-TWO] if a second machine also runs under the same rule, at least one of the two shows a false difference: %s" % rng(two))
bound = pick("E ")
print("[S-FE] false equivalence (EQ when the true ratio is 1.5), %d boundary scenarios: %s" % (len(bound), rng([r[3] for r in bound])))
print("[S-EQ-NULL-60] correct EQ when the true ratio is 1, n = 60: normal %s ; t4 %s"
      % (rng([r[3] for r in pick("N ", n=60, dist="normal")]), rng([r[3] for r in pick("N ", n=60, dist="t4")])))
print("[S-PWR15-60] ADV when the true ratio is 1.5, n = 60: normal %s ; t4 %s"
      % (rng([r[2] for r in pick("E ", n=60, dist="normal")]), rng([r[2] for r in pick("E ", n=60, dist="t4")])))
print("[S-PWR15-48] ADV when the true ratio is 1.5, n = 48: normal %s ; t4 %s"
      % (rng([r[2] for r in pick("E ", n=48, dist="normal")]), rng([r[2] for r in pick("E ", n=48, dist="t4")])))
print("[S-PWR15-ALL] ADV when the true ratio is 1.5, n = 60, all four scenarios: %s" % rng([r[2] for r in pick("E ", n=60)]))
print("[S-PWR20-60] ADV when the true ratio is 2.0, n = 60: %s" % rng([r[2] for r in pick("P ", n=60, rho="2.00")]))
print("[S-PWR20-48] ADV when the true ratio is 2.0, n = 48: %s" % rng([r[2] for r in pick("P ", n=48, rho="2.00")]))
print("[S-PWR125-60] ADV when the true ratio is 1.25, n = 60: %s" % rng([r[2] for r in pick("P ", n=60, rho="1.25")]))
print("[S-MIX-60] ADV when quiet sessions have ratio 1 and busy sessions have SEQ twice DUET (overall ratio 1.5), n = 60: %s"
      % rng([r[2] for r in pick("P ", n=60, rho="1.50")]))
print("[S-REV05-60] REV when the true ratio is 0.5, n = 60: %s" % rng([r[4] for r in pick("P ", n=60, rho="0.50")]))
ratios = [float(re.search(r"ratio ([0-9.]+)$", r[6]).group(1)) for r in pick("")]
print("[S-BOOT-SD] bootstrap standard deviation of ln rho divided by its true standard deviation, all %d scenarios: %s" % (len(ratios), rng(ratios)))
for tag in ("B-WORST-FD", "B-WORST-FE"):
    line = [l for l in text.splitlines() if l.startswith("[" + tag + "]")][0]
    print("[S-" + tag[2:] + "] " + line[len(tag) + 3:])
mcse = [float(re.search(r"false difference ADV\+REV = [0-9.]+ \(MC se ([0-9.]+)\)", r[6]).group(1)) for r in null]
print("[S-MCSE] Monte Carlo standard error of the false-difference rate, %d null scenarios: %s" % (len(null), rng(mcse)))
p20 = [r[2] for r in pick("P ", n=60, rho="2.00")]
p15 = [r[2] for r in pick("E ", n=60)]
print("[S-ROUND] the same ranges rounded for the plain-language summary: false difference %.3f to %.3f ; ADV at ratio 2.0, n = 60: %.2f to %.2f ; "
      "ADV at ratio 1.5, n = 60: %.2f to %.2f" % (min(fd), max(fd), min(p20), max(p20), min(p15), max(p15)))
print("[S-ROWS] phase B rows read: %d" % len(rows))
