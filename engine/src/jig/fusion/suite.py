"""The export suite (spec 12, G8): every example part, every format-trial reference part, every
brief part and the Fusion export cases (engine/tests/fusion/suite-parts: parts that pin down a
fault Fusion once showed), made in Fusion by the script writer and checked against the native build.

One command writes the suite (``jig fusion-suite-scripts``): per part an export script, a
parameter script that changes one parameter, and the native expectations for both, in
``suite.json``. Someone with Fusion runs the scripts one at a time and saves each printed output in
``results/`` (``<stem>.export.txt``, ``<stem>.params.txt``), then re-imports the saved document
with the importer (``<stem>.open.py``, ``<stem>.import.py``, ``<stem>.close.py``; the import lands in
``results/<stem>.import/``), and records the wall time of each call (``results/timings.jsonl``, one
``{"id", "step", "wall_s"}`` per line). Every write script saves and closes what it opens. One command scores it (``jig fusion-suite-score``).

A part passes when Fusion's final body matches the native one (volume within 0.01 %, bounding box
within 0.001 mm, the same face count), every feature matches on the way, and changing the chosen
parameter in Fusion gives the same body as a native rebuild with that value (so the parameter
really drives the features that use it). A STEP fallback is reported, never counted as a pass of
the timeline.

The parameter is chosen, not hand-picked: the first parameter, in file order, whose change by +10 %
(counts: +1), else -10 % (counts: -1), still builds natively and changes the body's volume.
``suite-params.json`` beside the output may pin a part's change instead ({"<id>": {"name": value}}).
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from jig.core import JigError


def _repo() -> Path:
    """The repository whose examples and bench parts the suite uses: this package's own checkout
    when it runs from source, else the first folder at or above the working folder that holds
    engine/examples/parts (an installed wheel has no examples)."""
    src = Path(__file__).resolve().parents[4]
    if (src / "engine" / "examples" / "parts").is_dir():
        return src
    for d in (Path.cwd(), *Path.cwd().parents):
        if (d / "engine" / "examples" / "parts").is_dir():
            return d
    return src


REPO = _repo()
ENGINE = REPO / "engine"
SETS = {
    "examples": ENGINE / "examples" / "parts",
    "format-trial": REPO / "bench" / "format-trial" / "key" / "ref",
    "briefs": ENGINE / "examples" / "briefs",
    "fusion-cases": ENGINE / "tests" / "fusion" / "suite-parts",
}


def suite_parts(sets: list[str] | None = None) -> list[tuple[str, Path]]:
    """(id, path) of every part in the named sets (default all), ids unique across sets."""
    out = []
    for name in sets or list(SETS):
        root = SETS.get(name)
        if root is None:
            raise JigError("unknown_set", f"no part set {name!r}", sets=list(SETS))
        paths = sorted(root.glob("*/parts/*.yaml")) if name == "briefs" else sorted(root.glob("*.yaml"))
        for p in paths:
            pid = f"{name}/{p.parent.parent.name}/{p.stem}" if name == "briefs" else f"{name}/{p.stem}"
            out.append((pid, p))
    return out


def _uses(part, name: str) -> list[str]:
    """Features whose definition mentions the parameter."""
    pat = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])")
    return [f.name for f in part.features if pat.search(json.dumps(f.model_dump(), default=str))]


def _metrics(result) -> dict:
    return dict(result.features[-1].metrics)


def choose_change(path: Path, base: dict, pinned: dict | None = None) -> dict | None:
    """The parameter change the suite makes in Fusion, with its native result. None for a part
    with no parameters (the format-trial reference parts are written with plain numbers)."""
    from jig.part import build, load_part

    part = load_part(path)
    tried = []
    if not part.params and not pinned:
        return None
    if pinned:
        cands = [(k, v) for k, v in pinned.items()]
    else:
        cands = []
        for p in part.params:
            try:
                v = float(p.value.text)  # literal values only; expressions follow the others
            except ValueError:
                continue
            if v == 0:
                continue
            if p.unit == "":
                cands += [(p.name, int(v) + 1), (p.name, int(v) - 1)]
            else:
                cands += [(p.name, round(v * 1.1, 4)), (p.name, round(v * 0.9, 4))]
    for name, value in cands:
        try:
            r = build(path, {name: value})
            m = _metrics(r)
        except Exception as e:  # noqa: BLE001 - a candidate that does not build is skipped, and recorded
            tried.append({"name": name, "value": value, "error": str(e)[:200]})
            continue
        if pinned or abs(m["volume_mm3"] - base["volume_mm3"]) > 1e-6 * max(1.0, base["volume_mm3"]):
            return {"name": name, "value": value, "features": _uses(part, name), "native": m, "tried": tried}
        tried.append({"name": name, "value": value, "error": "volume unchanged"})
    raise JigError("no_parameter_change", f"{path.name}: no parameter change builds and changes the body", tried=tried)


def write_suite(out_dir, *, sets: list[str] | None = None, only: list[str] | None = None, tag: str | None = None,
                folder: str | None = None, local_config=None, team_config=None) -> dict:
    from jig.fusion.importer import write_import_script
    from jig.fusion.writer import write_doc_script, write_params_script, write_script

    out = Path(out_dir)
    (out / "scripts").mkdir(parents=True, exist_ok=True)
    (out / "results").mkdir(exist_ok=True)
    tag = tag or time.strftime("%Y%m%d")
    pins = {}
    pin_file = out / "suite-params.json"
    if pin_file.is_file():
        pins = json.loads(pin_file.read_text())
    entries = []
    for pid, path in suite_parts(sets):
        if only and pid not in only and pid.split("/")[-1] not in only:
            continue
        stem = pid.replace("/", "--")
        doc = f"Jig suite - {stem} - {tag}"
        t0 = time.perf_counter()
        w = write_script(path, out / "scripts" / f"{stem}.export.py", folder=folder, local_config=local_config,
                         team_config=team_config, doc_name=doc)
        native_s = time.perf_counter() - t0
        from jig.part import build

        base = _metrics(build(path))
        change = choose_change(path, base, pins.get(pid))
        if change is not None:
            write_params_script(path, out / "scripts" / f"{stem}.params.py", {change["name"]: str(change["value"])},
                                doc_name=doc, folder=w["folder"], local_config=local_config, team_config=team_config)
        for action in ("open", "close"):
            write_doc_script(out / "scripts" / f"{stem}.{action}.py", action, doc_name=doc, folder=w["folder"],
                             local_config=local_config, team_config=team_config)
        write_import_script(out / "scripts" / f"{stem}.import.py", (out / "results" / f"{stem}.import").resolve(), doc)
        entries.append({"id": pid, "stem": stem, "part": str(path.relative_to(REPO)), "document": doc,
                        "folder": w["folder"], "fallback_from": w["fallback_from"], "native": base,
                        "native_write_s": native_s, "change": change})
    if not entries:
        raise JigError("no_parts", "no part matched", only=only)
    suite = {"format": "jig-fusion-suite", "version": 1, "tag": tag, "parts": entries}
    (out / "suite.json").write_text(json.dumps(suite, indent=1, default=str))
    return {"ok": True, "suite": str(out / "suite.json"), "parts": len(entries),
            "fallbacks": [e["id"] for e in entries if e["fallback_from"]],
            "no_parameters": [e["id"] for e in entries if e["change"] is None],
            "order": STEPS}


STEPS = ("for each part, one script at a time: scripts/<stem>.export.py (makes, saves and closes the document); "
         "scripts/<stem>.params.py where there is one (opens, changes one parameter, restores, saves, closes); "
         "then the timed re-import: scripts/<stem>.open.py, scripts/<stem>.import.py (readOnly, until remaining 0), "
         "scripts/<stem>.close.py. Save each printed output as results/<stem>.<step>.txt and each call's wall "
         "time as a line of results/timings.jsonl")


def _timings(results: Path) -> dict:
    out: dict = {}
    f = results / "timings.jsonl"
    if f.is_file():
        for line in f.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                out.setdefault(r["id"], {})[r["step"]] = r["wall_s"]
    return out


def _reimport(e: dict, results: Path) -> dict | None:
    """The re-imported part (results/<stem>.import/, a fusion-import folder): volume, faces and
    sorted box extents of its STEP against the native body (frames may differ, so extents only)."""
    d = results / f"{e['stem']}.import"
    steps = sorted(d.rglob("*.step")) + sorted(d.rglob("*.stp")) if d.is_dir() else []
    if not steps:
        if (results / f"{e['stem']}.import.txt").is_file() or d.is_dir():
            # the re-import ran but brought back no part: a fail, never a silent skip
            return {"ok": False, "note": "the re-import ran but wrote no part geometry", "volume_rel_diff": None,
                    "extents_max_diff_mm": None, "faces": None, "file": None}
        return None
    from build123d import import_step

    shape = import_step(str(steps[0]))
    bb = shape.bounding_box()
    ext = sorted([bb.size.X, bb.size.Y, bb.size.Z])
    n = e["native"]
    nb = n["bbox_mm"]
    next_ = sorted([nb[3] - nb[0], nb[4] - nb[1], nb[5] - nb[2]])
    vol = shape.volume
    rel = abs(vol - n["volume_mm3"]) / n["volume_mm3"]
    from jig.fusion.writer import BBOX_TOL_MM, VOLUME_REL_TOL

    box = max(abs(a - b) for a, b in zip(ext, next_))
    faces = len(shape.faces())
    return {"ok": rel <= VOLUME_REL_TOL and box <= BBOX_TOL_MM and faces == n["faces"], "volume_rel_diff": rel,
            "extents_max_diff_mm": box, "faces": faces, "file": str(steps[0].relative_to(results))}


def score(suite_dir) -> dict:
    """Score every part that has results; parts without results are listed as not run."""
    from jig.fusion.writer import compare, compare_metrics, parse_output
    from jig.part import build

    root = Path(suite_dir)
    suite = json.loads((root / "suite.json").read_text())
    results = root / "results"
    times = _timings(results)
    rows = []
    for e in suite["parts"]:
        chg = e["change"]
        row: dict = {"id": e["id"], "fallback_from": e["fallback_from"],
                     "change": {chg["name"]: chg["value"]} if chg else {}, "drives": chg["features"] if chg else []}
        exp = results / f"{e['stem']}.export.txt"
        if not exp.is_file():
            rows.append({**row, "status": "not run"})
            continue
        rep = parse_output(exp.read_text())
        c = compare(build(REPO / e["part"]), rep)
        row["export"] = {"ok": c["ok"] and rep.get("saved") and not rep.get("unhealthy"),
                         "first_divergence": c["first_divergence"], "final": c["final"],
                         "unhealthy": rep.get("unhealthy"), "time_s": rep.get("time_s", {}).get("total")}
        par = results / f"{e['stem']}.params.txt"
        if chg is None:
            row["params"] = {"ok": None, "note": "the part has no parameters"}
        elif par.is_file():
            live = parse_output(par.read_text(), tag="JIG_LIVE_PARAMS")
            ch = compare_metrics(chg["native"], live["changed"])
            back = compare_metrics(e["native"], live["restored"])
            row["params"] = {"ok": ch["ok"] and back["ok"] and not live.get("unhealthy_after_change"),
                             "changed": ch, "restored_ok": back["ok"],
                             "time_s": live.get("time_s", {}).get("total")}
        ri = _reimport(e, results)
        if ri is not None:
            row["reimport"] = ri
        row["wall_s"] = times.get(e["id"], {})
        checks = [row["export"]["ok"]] + ([row.get("params", {}).get("ok", False)] if chg else []) + (
            [ri["ok"]] if ri is not None else [])
        row["status"] = "fallback" if e["fallback_from"] else ("pass" if all(checks) else "fail")
        rows.append(row)
    run = [r for r in rows if r["status"] != "not run"]
    summary = {"parts": len(rows), "run": len(run), "pass": sum(r["status"] == "pass" for r in run),
               "fail": [r["id"] for r in run if r["status"] == "fail"],
               "fallback": [r["id"] for r in run if r["status"] == "fallback"],
               "not_run": [r["id"] for r in rows if r["status"] == "not run"]}
    return {"ok": not summary["fail"] and not summary["not_run"], "summary": summary, "parts": rows}


def markdown(scored: dict) -> str:
    """The score as a table for a report."""
    def f(x, nd=1):
        return "" if x is None else f"{x:.{nd}f}"

    head = ("| Part | Status | Export: final volume diff | Faces (native/Fusion) | Parameter change | Change matches | "
            "Re-import | Export s (in Fusion) | Params s | Export call s | Re-import calls s |")
    lines = [head, "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in scored["parts"]:
        ex = r.get("export", {})
        fin = ex.get("final", {})
        pa = r.get("params", {})
        ri = r.get("reimport")
        ch = ", ".join(f"{k} = {v}" for k, v in r["change"].items())
        w = r.get("wall_s", {})
        re_s = sum(w[k] for k in ("open", "import", "close") if k in w) if "import" in w else None
        lines.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            r["id"], r["status"] + (f" ({r['fallback_from']})" if r.get("fallback_from") else ""),
            f"{fin['volume_rel_diff']:.1e}" if "volume_rel_diff" in fin else "",
            f"{fin.get('faces_native')}/{fin.get('faces_fusion')}" if fin else "",
            ch or "(no parameters)", {True: "yes", False: "no"}.get(pa.get("ok"), "n/a" if not ch else ""),
            "" if ri is None else ("yes" if ri["ok"] else "no"), f(ex.get("time_s")), f(pa.get("time_s")),
            f(w.get("export")), f(re_s)))
    s = scored["summary"]
    lines.append("")
    lines.append(f"{s['pass']} of {s['run']} run parts pass; {len(s['fallback'])} STEP fallback; "
                 f"{len(s['not_run'])} not run.")
    return "\n".join(lines)
