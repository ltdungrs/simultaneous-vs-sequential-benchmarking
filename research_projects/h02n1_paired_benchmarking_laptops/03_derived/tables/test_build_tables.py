"""test_build_tables.py - the table builder against missing and empty numbers (no result file is touched; everything runs in memory).

For every distinct (id, file) that the builder reads (about 700):
  A. the entry is REMOVED: the builder must stop and name that id (what main() reports);
  B. the entry's value is set to None: the builder must not crash, no output text may contain the word None, and a machine-state cell
     must never say "not computed" for a group of 12 or more comparisons.
Also checks the guards that raise on purpose (an unknown label code). Prints a summary; exit 0 only when every case passed.

Run (repository root):  python3 research_projects/h02n1_paired_benchmarking_laptops/03_derived/tables/test_build_tables.py
"""
import sys

sys.dont_write_bytecode = True

import copy
import os
import re
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_tables as B  # noqa: E402


def build_text(M, facts, ledger):
    body, app = B.build(M, facts, ledger)
    return "\n".join(t.tex() for _n, t in body) + "\n".join(t.tex() for t in app)


def fresh():
    return B.Metrics({B.TAG_MAIN: os.path.join(B.DERIVED, "metrics.json"), B.TAG_REP: os.path.join(B.DERIVED, "metrics_replication.json"),
                      B.TAG_POST: os.path.join(B.DERIVED, "metrics_posthoc.json")})


def main():
    raw = os.path.join(B.TOPIC, "02_experiments", "raw")
    state = os.path.join(raw, sorted(n for n in os.listdir(raw) if n.startswith("state_mac_"))[0])
    facts = B.machine_facts(state)
    ledger = B.refused_reasons(os.path.join(B.TOPIC, "02_experiments", "replication", "run_logs", "ledger_final.jsonl"))
    M0 = fresh()
    text0 = build_text(M0, facts, ledger)
    ids = sorted({(u["id"], u["file"]) for u in M0.used if u["id"] in M0.entries[u["file"]]})
    print("baseline build: %d distinct ids read" % len(ids))
    bad_a = bad_b = 0
    t0 = time.time()
    for i, tag in ids:
        # A: removed
        M = fresh()
        saved = M.entries[tag].pop(i)
        try:
            build_text(M, facts, ledger)
            named = bool(M.missing)
        except Exception:
            named = bool(M.missing)
        if not (named and any(m[2] == i and m[3] == tag for m in M.missing)):
            bad_a += 1
            print("A FAIL: removing %s (%s) is not reported by name" % (i, tag))
        # B: value None
        M = fresh()
        M.entries[tag][i] = dict(M.entries[tag][i], value=None)
        try:
            text = build_text(M, facts, ledger)
        except ValueError:
            continue                                   # a guard stopped the build with a message (a null label, a null number that must agree with another): allowed
        except Exception as e:
            if M.missing:
                continue
            bad_b += 1
            print("B FAIL: value None for %s (%s) crashes: %s: %s" % (i, tag, type(e).__name__, e))
            continue
        if re.search(r"\bNone\b", text):
            bad_b += 1
            print("B FAIL: value None for %s (%s) prints the word None" % (i, tag))
        for m in re.finditer(r"not computed, n = (\d+)", text):
            if int(m.group(1)) >= B.L.CLASS_MIN_AA:
                bad_b += 1
                print("B FAIL: value None for %s (%s) gives 'not computed' for n = %s" % (i, tag, m.group(1)))
    print("A (removed id is named): %d of %d failed; B (null value is handled): %d failures; %.0f s" % (bad_a, len(ids), bad_b, time.time() - t0))
    # C: an unknown label code is refused, not printed
    M = fresh()
    M.entries[B.TAG_MAIN]["label_mac"] = dict(M.entries[B.TAG_MAIN]["label_mac"], value="XYZ")
    try:
        build_text(M, facts, ledger)
        print("C FAIL: an unknown label was printed")
        return 1
    except ValueError:
        print("C ok: an unknown label code stops the build")
    # D: a missing interval bound of a ratio of medians is announced in the note, not silently dropped from the list
    M = fresh()
    M.entries[B.TAG_POST]["x5_ratio_seq_duet_block2_rep_lo"] = dict(M.entries[B.TAG_POST]["x5_ratio_seq_duet_block2_rep_lo"], value=None)
    if "Entries missing and therefore not listed" not in build_text(M, facts, ledger):
        print("D FAIL: a missing bound is not announced in the note of table S6")
        return 1
    print("D ok: a missing bound is announced in the note of table S6")
    # E: the same for a missing median in table S7
    M = fresh()
    M.entries[B.TAG_POST]["x5_median_abs_e_duet_block3_rep"] = dict(M.entries[B.TAG_POST]["x5_median_abs_e_duet_block3_rep"], value=None)
    if "Entries missing and therefore not listed" not in build_text(M, facts, ledger).split("tab:s7")[-1]:
        print("E FAIL: a missing median is not announced in the note of table S7")
        return 1
    print("E ok: a missing median is announced in the note of table S7")
    print("TEST %s" % ("OK" if not (bad_a or bad_b) else "FAILED"))
    return 0 if not (bad_a or bad_b) else 1


if __name__ == "__main__":
    sys.exit(main())
