"""Unblind the judges' results: per case and arm, case graders and G4 graders passed.

    python score.py <judge-dir> > results-table.md
"""
import json
import pathlib
import sys

J = pathlib.Path(sys.argv[1])
key = json.loads((J / "key.json").read_text())
rows, tot = [], {}
for case, labels in sorted(key.items()):
    res = json.loads((J / f"{case}.result.json").read_text())
    for lab, run in sorted(labels.items(), key=lambda x: x[1]):
        g = res[lab]
        case_g = {k: v for k, v in g.items() if not k.startswith("g4-")}
        g4_g = {k: v for k, v in g.items() if k.startswith("g4-")}
        c, n = sum(v["pass"] for v in case_g.values()), len(case_g)
        f = sum(v["pass"] for v in g4_g.values())
        failed = ", ".join(k for k, v in g.items() if not v["pass"]) or "none"
        rows.append(f"| {case} | {run} | {c}/{n} | {f}/4 | {failed} |")
        arm = run.split("-")[0]
        t = tot.setdefault((case, arm), [0, 0])
        t[0] += c + f
        t[1] += n + 4
print("| Case | Run | Case graders | G4 graders | Failed |\n|---|---|---|---|---|")
print("\n".join(rows))
print("\n| Case | Jig arm | Plain arm |\n|---|---|---|")
for case in sorted(key):
    j, p = tot[(case, "jig")], tot[(case, "plain")]
    print(f"| {case} | {j[0]}/{j[1]} | {p[0]}/{p[1]} |")
