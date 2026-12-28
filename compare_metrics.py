"""compare_metrics.py - compare two result files: same structure and text, numbers equal within a relative tolerance.
Usage: python compare_metrics.py REFERENCE NEW [relative tolerance, default 1e-9]"""
import json, math, sys

def walk(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            yield path, "keys", None
        for k in a.keys() & b.keys():
            yield from walk(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            yield path, "length", None
        for i, (x, y) in enumerate(zip(a, b)):
            yield from walk(x, y, f"{path}[{i}]")
    elif a != b:
        num = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (a, b))
        yield path, (a, b), abs(a - b) / max(abs(a), abs(b)) if num and math.isfinite(a) and math.isfinite(b) else None

ref, new = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
tol = float(sys.argv[3]) if len(sys.argv) > 3 else 1e-9
diffs = list(walk(ref, new))
bad = [d for d in diffs if d[2] is None or d[2] > tol]
print(f"{len(diffs)} values differ, largest relative difference {max([d[2] for d in diffs if d[2] is not None], default=0):.2e}; beyond {tol:g} or not numeric: {len(bad)}")
for d in bad[:10]:
    print("  ", d)
sys.exit(1 if bad else 0)
