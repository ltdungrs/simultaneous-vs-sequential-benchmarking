"""compare_seed_row.py - proves that the fix of the bootstrap row of Table 1 (finding B9) changed that row and no other printed value.

Compares every table file of 03_derived/tables/ at an old commit (git blob) with the file in the working tree, byte for byte. Prints both SHA-256 values,
every changed line, and for each .tex file the numbers that were added or removed (as a multiset). Nothing is written.

Run (repository root):  python3 h02_cross_hardware_latency/h02n1_paired_benchmarking_laptops/03_derived/compare_seed_row.py [--old COMMIT]
Exit 0 only when the only changed .tex line is the Bootstrap row of tab_01 and tables_sources.json only gained entries for the bootstrap cell.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import collections
import difflib
import hashlib
import json
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ("tab_01_design_machine.tex", "tab_02_sessions_triples.tex", "tab_03_results.tex", "tab_04_replication.tex", "tab_05_per_workload.tex",
         "appendix_online_tables.tex", "tables_sources.json")
NUMBER = re.compile(r"\d+(?:\.\d+)?")


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", default="bbe5df30d")
    args = ap.parse_args(argv)
    ok = True
    for name in FILES:
        old = subprocess.run(["git", "-C", HERE, "cat-file", "blob", "%s:./tables/%s" % (args.old, name)], capture_output=True, check=True).stdout
        with open(os.path.join(HERE, "tables", name), "rb") as f:
            new = f.read()
        print("== %s: %s\n   old %s\n   new %s" % (name, "IDENTICAL" if old == new else "CHANGED", hashlib.sha256(old).hexdigest(), hashlib.sha256(new).hexdigest()))
        if old == new:
            continue
        a, b = old.decode("utf-8").split("\n"), new.decode("utf-8").split("\n")
        if name.endswith(".tex"):
            changed = [i for i in range(max(len(a), len(b))) if (a[i:i + 1] != b[i:i + 1])]
            for i in changed:
                print("   line %d\n   - %s\n   + %s" % (i + 1, "".join(a[i:i + 1]), "".join(b[i:i + 1])))
            na, nb = collections.Counter(NUMBER.findall(old.decode("utf-8"))), collections.Counter(NUMBER.findall(new.decode("utf-8")))
            print("   numbers in file: old %d, new %d; removed %s; added %s" % (sum(na.values()), sum(nb.values()), dict(na - nb), dict(nb - na)))
            ok = ok and name == "tab_01_design_machine.tex" and len(a) == len(b) and len(changed) == 1 and a[changed[0]].startswith("Bootstrap & ")
        else:
            key = lambda u: json.dumps(u, sort_keys=True)
            sa, sb = collections.Counter(map(key, json.loads(old)["sources"])), collections.Counter(map(key, json.loads(new)["sources"]))
            print("   sources: old %d, new %d; removed %s; added %s" % (sum(sa.values()), sum(sb.values()), list(sa - sb), list(sb - sa)))
            ok = ok and name == "tables_sources.json" and not (sa - sb) and all(json.loads(k)["cell"] == "bootstrap" for k in sb - sa)
    print("RESULT: %s" % ("OK, only the Bootstrap row changed" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
