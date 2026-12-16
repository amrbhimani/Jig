"""Per-check spread over several independent judgings of the same answers.

    python spread.py <judge-dir> [<judge-dir> ...] > spread.md

Each judge dir holds key.json and <case>.result.json. Prints, per case: each arm's total per judge, and per check
the passes per arm as "judge1 / judge2 ..." out of the runs in that arm.
"""
import json
import sys
from pathlib import Path

dirs = [Path(d) for d in sys.argv[1:]]
keys = [json.loads((d / "key.json").read_text()) for d in dirs]
for case in sorted(keys[0]):
    res = [json.loads((d / f"{case}.result.json").read_text()) for d in dirs]
    by = []  # per judge: {arm: {check: passes}}, {arm: runs}
    for k, r in zip(keys, res):
        t, n = {}, {}
        for lab, run in k[case].items():
            arm = run.split("-")[0]
            n[arm] = n.get(arm, 0) + 1
            for chk, v in r[lab].items():
                t.setdefault(arm, {}).setdefault(chk, 0)
                t[arm][chk] += bool(v["pass"])
        by.append((t, n))
    checks = sorted(by[0][0]["jig"])
    nj, np_ = by[0][1]["jig"], by[0][1]["plain"]
    print(f"\n### {case}\n")
    tot = lambda arm: " / ".join(str(sum(t[arm].values())) for t, _ in by)
    print(f"Totals (one figure per judge): Jig {tot('jig')} of {nj * len(checks)}; plain {tot('plain')} of {np_ * len(checks)}.\n")
    print(f"| Check | Jig, of {nj} | Plain, of {np_} |\n|---|---|---|")
    for c in checks:
        j = " / ".join(str(t["jig"].get(c, 0)) for t, _ in by)
        p = " / ".join(str(t["plain"].get(c, 0)) for t, _ in by)
        print(f"| {c} | {j} | {p} |")
