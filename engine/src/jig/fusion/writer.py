"""Turns a part file into a Python script that makes the same part in Fusion, and compares the
script's self-check output with the native build."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from jig.core import JigError

RUNTIME = Path(__file__).with_name("runtime.py")
TARGET_RUNTIME = Path(__file__).with_name("target.py")
GUARD_RUNTIME = Path(__file__).with_name("guard_runtime.py")
SAVE_RUNTIME = Path(__file__).with_name("save_runtime.py")
VOLUME_REL_TOL = 1e-4  # 0.01 %
BBOX_TOL_MM = 1e-3
EXPORT_FORMAT = 1  # part of every digest: raise it when the writer makes a different document from the same part file


def find_local_config(*starts: Path) -> Path:
    """jig-local.json in a start folder or any parent (the repo root holds it, outside git)."""
    for start in starts:
        for d in [start.resolve(), *start.resolve().parents]:
            p = d / "jig-local.json"
            if p.is_file():
                return p
    raise JigError("no_local_config", "jig-local.json not found in this folder or any parent; it names the "
                   "Fusion sandbox hub and project and is required for any Fusion script")


def check_output(path) -> Path:
    """The folder a script is written to must exist: say so instead of a traceback."""
    out = Path(path)
    if not out.parent.is_dir():
        raise JigError("output_folder_missing", f"the folder for {str(out)!r} does not exist",
                       path=str(out), folder=str(out.parent), fix="create the folder or write the script elsewhere")
    return out


def number_text(value) -> str:
    """One spelling per number, so the plan's digest is over values, not how they were written:
    72, 72.0, 72.00 and a brief's float 72.0 all become "72"; 8.15 stays "8.15"; -30.0 becomes
    "-30". Text that is not a plain number (an expression such as "hub_side / 2") is kept as written."""
    t = str(value).strip()
    try:
        x = float(t)
    except ValueError:
        return t
    if not math.isfinite(x):
        return t
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    return repr(x)


def _declared(obj):
    """A part file's model as plain data: expressions as their text, numbers in one spelling, and
    fields left at their default dropped (so a field added to the format later moves no digest)."""
    from pydantic import BaseModel

    from jig.part.schema import Expr

    if isinstance(obj, Expr):
        return number_text(obj.text)
    if isinstance(obj, BaseModel):
        return {k: _declared(getattr(obj, k)) for k, f in type(obj).model_fields.items()
                if f.is_required() or getattr(obj, k) != f.default}
    if isinstance(obj, (list, tuple)):
        return [_declared(v) for v in obj]
    if isinstance(obj, (int, float)) and not isinstance(obj, bool):
        return number_text(obj)
    return obj


def build_digest(part, params: list[dict]) -> str:
    """The build's id, in the document name and the export record: over what the part file declares
    (its features and the parameter values used), the part format and EXPORT_FORMAT. Nothing
    computed takes part. The plan's areas, centroids, face frames and polygon corners come from the
    geometry kernel and the maths library, whose last digits differ between systems, so a digest
    over the plan was one thing on a Mac and another on Linux and Windows."""
    from jig.part.schema import parse_entity

    feats = []
    for f in part.features:
        d = _declared(f)
        if f.kind == "sketch":  # held as written in the part file: read them as the builder does
            d["entities"] = [_declared(parse_entity(f.name, i, e)) for i, e in enumerate(f.entities)]
        feats.append(d)
    data = {"part_format": part.jig_part, "export_format": EXPORT_FORMAT, "params": params, "features": feats}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:8]


def plan_digest(plan: dict) -> str:
    """The digest exports made before build_digest carry: over the whole plan, computed numbers
    included. Only for finding their export records, on the kind of system that made them."""
    return hashlib.sha256(json.dumps([plan["params"], plan["features"]], sort_keys=True, default=str).encode()).hexdigest()[:8]


def make_plan(result, *, folder: str | None = None, local_config=None, team_config=None, doc_name: str | None = None,
              fallback_step: str | None = None, overrides: dict | None = None, target=None) -> dict:
    """The plan the Fusion script runs. Where it saves comes from jig-team.json (work folder and
    subfolder), pinned to the sandbox by jig-local.json when that names one (see jig.fusion.target)."""
    from jig.fusion import config

    t = target or config.load(team_config, local_config)
    folder = t.folder(folder)
    part = result.part
    overrides = overrides or {}
    params = []
    for p in part.params:
        expr = number_text(overrides.get(p.name, p.value.text))
        params.append({"name": p.name, "expr": expr, "unit": p.unit, "comment": p.comment})
    feats = [f.fusion for f in result.features]
    unsupported = [f["name"] for f in feats if f.get("fusion_supported", True) is False]
    digest = build_digest(part, params)
    return {
        "part": part.name,
        "digest": digest,
        "doc_name": doc_name or f"Jig - {part.name} - {digest}",
        "folder": folder,
        "target_mode": t.mode,
        **t.plan_fields(),
        "fallback_step": fallback_step if unsupported else None,
        "fallback_feature": unsupported[0] if unsupported else None,
        "params": params,
        "features": feats,
    }


def guard_text() -> str:
    """target.py and guard_runtime.py, pasted into every write script after its runtime."""
    return (f"\n\n# ---- jig.fusion.target ----\n{TARGET_RUNTIME.read_text(encoding='utf-8')}"
            f"\n\n# ---- jig.fusion.guard_runtime ----\n{GUARD_RUNTIME.read_text(encoding='utf-8')}")


def save_text() -> str:
    """save_runtime.py, for the scripts that report the version a save made."""
    return f"\n\n# ---- jig.fusion.save_runtime ----\n{SAVE_RUNTIME.read_text(encoding='utf-8')}"


def script_text(plan: dict, entry: str = "build") -> str:
    runtime = RUNTIME.read_text(encoding="utf-8") + guard_text()
    data = json.dumps(plan, separators=(",", ":"))
    call = {"build": "Runner(PLAN).run()", "params": "live_params(PLAN)", "open": "open_saved(PLAN)",
            "close": "close_saved(PLAN)"}[entry]
    return (
        f"{runtime}\n\n# ---- plan written by `jig fusion-script` from the native build ----\n"
        f"PLAN = json.loads({data!r})\n\n\n"
        f"def run(_context: str):\n    {call}\n"
    )


def write_script(part_path, out_path, *, overrides=None, folder=None, local_config=None, team_config=None,
                 doc_name=None) -> dict:
    from jig.fusion import config
    from jig.part import build

    out = Path(out_path)
    t = config.load(team_config, local_config, Path.cwd(), Path(part_path).parent)
    folder = t.folder(folder)
    result = build(part_path, overrides)
    step = None
    if any(f.fusion.get("fusion_supported", True) is False for f in result.features):
        from build123d import export_step

        step = out.with_suffix(".fallback.step")
        export_step(result.shape(), str(step))
        step = str(step.resolve())
    plan = make_plan(result, folder=folder, doc_name=doc_name, fallback_step=step, overrides=overrides, target=t)
    out.write_text(script_text(plan), encoding="utf-8")
    record = record_path(out)
    write_record(record, {"jig_export": 1, "part": plan["part"], "part_file": str(Path(part_path).resolve()),
                          "digest": plan["digest"], "document": plan["doc_name"], "folder": folder, "saved_document": None})
    return {"ok": True, "script": str(out), "document": plan["doc_name"], "record": str(record), "folder": folder, "target": t.mode,
            "config": t.source(), "features": len(plan["features"]), "fallback_from": plan["fallback_feature"], "fallback_step": step,
            "native": result.summary()}


# The export record: beside each export script, <script>.export.json names the document the script
# makes (its plan's name, or --doc-name), keyed by the build's digest (build_digest).
# `jig fusion-compare` adds the name Fusion saved it under (the self-check's 'document', which is
# 'name (2)' when the folder already held one), and `jig fusion-place-script` reads it from there.
RECORD_SUFFIX = ".export.json"


def record_path(script_or_report) -> Path:
    """The export record beside an export script, or beside the file holding its Fusion output
    (run/fusion/fin.py and run/fusion/fin.txt share run/fusion/fin.export.json)."""
    p = Path(script_or_report)
    stem = p.stem.removesuffix(".export")  # the suite's <id>.export.py and <id>.export.txt
    return p.with_name(stem + RECORD_SUFFIX)


def write_record(path, rec: dict) -> None:
    Path(path).write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")


def read_record(path) -> dict | None:
    try:
        rec = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return rec if isinstance(rec, dict) and rec.get("jig_export") == 1 and rec.get("digest") else None


def record_saved_name(report_path, report: dict, record=None) -> dict | None:
    """Put the name Fusion saved the document under into the export record (given, or the one
    beside the report). Returns the updated record, or None when there is none."""
    path = Path(record) if record else record_path(report_path)
    rec = read_record(path)
    if rec is None:
        if record:
            raise JigError("no_export_record", f"no export record at {str(path)!r}", path=str(path),
                           fix="give the .export.json that `jig fusion-script` wrote beside the script")
        return None
    if report.get("part") not in (None, rec["part"]):
        raise JigError("record_mismatch", f"the Fusion output is for part {report.get('part')!r}, the export record "
                       f"{str(path)!r} for {rec['part']!r}", path=str(path),
                       fix="compare the output with the part it was made from, or pass --record")
    if report.get("document"):
        rec["saved_document"] = report["document"]
        write_record(path, rec)
    return {**rec, "path": str(path)}


def export_names(folder) -> dict[str, list[dict]]:
    """digest -> [{document, record, saved, part}] from the export records in a folder (the saved
    name when fusion-compare has recorded one)."""
    out: dict[str, list[dict]] = {}
    folder = Path(folder)
    if not folder.is_dir():
        return out
    for path in sorted(folder.glob("*" + RECORD_SUFFIX)):
        rec = read_record(path)
        if rec is not None:
            out.setdefault(rec["digest"], []).append({"document": rec.get("saved_document") or rec["document"], "record": str(path),
                                                      "saved": bool(rec.get("saved_document")), "part": rec["part"]})
    return out


def export_name(records: dict[str, list[dict]], digest: str) -> dict | None:
    """The one document the records give for a build, or None. Two records of one build that name
    different documents are refused: the part was exported twice under two names."""
    recs = records.get(digest) or []
    names = {r["document"] for r in recs}
    if len(names) > 1:
        raise JigError("two_documents", f"part {recs[0]['part']!r} was exported under {len(names)} names: "
                       + "; ".join(f"{r['document']!r} ({r['record']})" for r in recs), part=recs[0]["part"],
                       records=[r["record"] for r in recs],
                       fix="remove the record of the export you do not mean, or pass --doc ID=DOCUMENT")
    return max(recs, key=lambda r: r["saved"]) if recs else None


def write_doc_script(out_path, action: str, *, doc_name: str, folder=None, local_config=None,
                     team_config=None) -> dict:
    """A script that opens (action "open") or closes ("close") a saved Jig document in the work
    folder, changing nothing: the steps around a read-only re-import."""
    from jig.fusion import config

    t = config.load(team_config, local_config, Path.cwd())
    folder = t.folder(folder)
    config.call(config.tg.check_document, t.data, list(t.data["work_folder"]) + [folder], doc_name)
    plan = {"doc_name": doc_name, "folder": folder, "target_mode": t.mode, **t.plan_fields()}
    Path(out_path).write_text(script_text(plan, entry=action), encoding="utf-8")
    return {"ok": True, "script": str(out_path), "document": doc_name, "action": action}


def write_params_script(part_path, out_path, sets: dict, *, doc_name: str, folder=None,
                        local_config=None, team_config=None) -> dict:
    from jig.fusion import config
    from jig.part import load_part

    part = load_part(part_path)
    kinds = {p.name: {"mm": "length", "deg": "angle", "": "number"}[p.unit] for p in part.params}
    for k in sets:
        if k not in kinds:
            raise JigError("unknown_param", f"--set {k}: no parameter called {k!r}", param=k)
    t = config.load(team_config, local_config, Path.cwd(), Path(part_path).parent)
    folder = t.folder(folder)
    config.call(config.tg.check_document, t.data, list(t.data["work_folder"]) + [folder], doc_name)
    plan = {"doc_name": doc_name, "folder": folder, "target_mode": t.mode, **t.plan_fields(), "set": sets,
            "kinds": kinds}
    Path(out_path).write_text(script_text(plan, entry="params"), encoding="utf-8")
    return {"ok": True, "script": str(out_path), "document": doc_name, "set": sets, "target": t.mode,
            "config": t.source()}


def parse_output(text: str, tag: str = "JIG_SELF_CHECK") -> dict:
    """The JSON a Fusion script printed after its tag (the MCP returns it inside a message)."""
    i = text.find(tag + " ")
    if i < 0:
        raise JigError("no_self_check", f"no {tag} line in the Fusion output")
    s = text[i + len(tag) + 1:]
    obj, _ = json.JSONDecoder().raw_decode(s.replace('\\"', '"') if s.startswith('{\\"') else s)
    return obj


def compare_metrics(native: dict, fusion: dict) -> dict:
    nv, fv = native["volume_mm3"], fusion["volume_mm3"]
    rel = abs(nv - fv) / nv if nv > 0 else abs(fv)
    if native["bbox_mm"] is None or fusion["bbox_mm"] is None:
        box = 0.0 if native["bbox_mm"] == fusion["bbox_mm"] else float("inf")
    else:
        box = max(abs(a - b) for a, b in zip(native["bbox_mm"], fusion["bbox_mm"]))
    ok = rel <= VOLUME_REL_TOL and box <= BBOX_TOL_MM and native["faces"] == fusion["faces"]
    return {"ok": ok, "volume_rel_diff": rel, "bbox_max_diff_mm": box, "faces_native": native["faces"],
            "faces_fusion": fusion["faces"], "volume_native_mm3": nv, "volume_fusion_mm3": fv}


def compare(result, report: dict) -> dict:
    """Feature by feature: the first feature where Fusion and the native build disagree."""
    rows = []
    first = None
    by_name = {r["name"]: r for r in report["features"]}
    for f in result.features:
        r = by_name.get(f.name)
        if r is None:
            rows.append({"name": f.name, "ok": False, "missing_in_fusion": True})
            first = first or f.name
            continue
        if r.get("from_step") and f.name != result.features[-1].name:
            continue  # after a STEP fallback only the final result is comparable
        c = compare_metrics(f.metrics, r)
        rows.append({"name": f.name, **c})
        if not c["ok"] and first is None:
            first = f.name
    final = rows[-1] if rows else {}
    return {"ok": first is None, "first_divergence": first, "final": final, "features": rows,
            "fallback_from": report.get("fallback_from"), "fusion_time_s": report.get("time_s")}
