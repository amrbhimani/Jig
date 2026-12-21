"""Placing exported parts in a robot copy in Fusion (spec 6.6): `jig fusion-place-script`,
`jig fusion-place-compare`, `jig fusion-place-verify` and `jig fusion-copy-script`.

The writer works out everything on the Jig side, from the brief and a snapshot of the robot copy:

- each part's occurrence transform in Fusion's own frame. A part file's frame is its Fusion part
  document's frame, and the robot frame is the snapshot's (z up). So the transform is
  ``S^-1 * P`` with ``S`` the snapshot's ``source_to_robot`` and ``P`` the brief's placement;
- the joint moves that test each part follows its mount, and where the part must land, from the
  snapshot's kinematics with the new parts overlaid;
- the neighbours to check for interference (within ``neighbour_mm`` in the saved pose), and what
  ``jig.audit`` finds on the same overlay, so the Fusion result can be compared with it.

It writes the Fusion script (place_runtime.py plus the plan) and an expectation file beside it.
After the run, ``compare`` reads the script's JIG_PLACE line against that file; after the copy is
imported again, ``verify_import`` checks the new parts are where the brief put them.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np

from jig.core import JigError
from jig.fusion import config
from jig.fusion.target import COPY_MARK

RUNTIME = Path(__file__).with_name("place_runtime.py")
TOL_MM = 1e-3
TOL_DEG = 1e-3
ROTATE_STEP_DEG = 90.0
SLIDE_STEP_MM = 10.0
NEIGHBOUR_MM = 5.0
_AXIS_TO_ROBOT = {
    "+z": np.eye(3),
    "+y": np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]]),
    "-z": np.array([[1.0, 0, 0], [0, -1, 0], [0, 0, -1]]),
    "-y": np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]]),
    "+x": np.array([[0.0, 0, -1], [0, 1, 0], [1, 0, 0]]),
    "-x": np.array([[0.0, 0, 1], [0, 1, 0], [-1, 0, 0]]),
}


# ---------------------------------------------------------------- small helpers

def _flat(m) -> list[float]:
    return [float(x) for x in np.asarray(m, dtype=float).reshape(16)]


def _clean(a: list[float]) -> list[float]:
    """Round off float noise (1e-12) so the plan reads cleanly; exact values are unchanged."""
    return [0.0 if abs(x) < 1e-12 else round(x, 12) for x in a]


def mat_diff(a, b) -> tuple[float, float]:
    """(largest translation difference in mm, rotation between the two in degrees)."""
    a = np.asarray(a, dtype=float).reshape(4, 4)
    b = np.asarray(b, dtype=float).reshape(4, 4)
    dt = float(np.abs(a[:3, 3] - b[:3, 3]).max())
    r = a[:3, :3].T @ b[:3, :3]
    c = max(-1.0, min(1.0, (float(np.trace(r)) - 1.0) / 2.0))
    ang = math.degrees(math.acos(c))
    if ang < 1e-3:
        ang = math.degrees(math.sqrt(float(((r - np.eye(3)) ** 2).sum()) / 2.0))
    return dt, ang


def source_to_robot(snap, source_up: str | None = None) -> np.ndarray:
    """The 4x4 that takes Fusion's frame of the robot document to the snapshot's robot frame."""
    if source_up is not None:
        if source_up not in _AXIS_TO_ROBOT:
            raise JigError("bad_option", f"source_up must be one of {', '.join(_AXIS_TO_ROBOT)}", source_up=source_up)
        m = np.eye(4)
        m[:3, :3] = _AXIS_TO_ROBOT[source_up]
        return m
    s = getattr(snap.manifest, "source_to_robot", None)
    if s is None:
        raise JigError("no_source_frame", "the snapshot does not record the Fusion frame it was imported from",
                       fix="import the robot copy with `jig fusion-import-script`, or pass --source-up "
                           "(+y for a document built Y-up, like the Jig test robot)")
    return np.asarray(s, dtype=float).reshape(4, 4)


def _doc_names(brief, ids, parts_dir: Path, documents: dict | None, target, exports=None) -> tuple[dict[str, str], dict[str, str]]:
    """The Fusion document each part was exported to, and where that name came from: given
    (--doc), else the export record of the same build (the name Fusion saved it under when
    fusion-compare has recorded it), else the name `jig fusion-script` gives it."""
    from jig.fusion.writer import export_name, export_names, make_plan, plan_digest
    from jig.part import build

    records = export_names(exports) if exports else {}
    out, source = {}, {}
    for pid in ids:
        if documents and pid in documents:
            out[pid], source[pid] = documents[pid], "given (--doc)"
            continue
        spec = brief.part(pid)
        r = build(parts_dir / spec.filename, dict(spec.params) or None)
        plan = make_plan(r, overrides=dict(spec.params) or None, target=target)
        # an export from before the digest left out computed numbers is recorded under the older one
        rec = export_name(records, plan["digest"]) or export_name(records, plan_digest(plan))
        if rec:
            out[pid] = rec["document"]
            source[pid] = f"export record {rec['record']}" + ("" if rec["saved"] else " (not yet compared: the planned name)")
        else:
            out[pid] = plan["doc_name"]
            source[pid] = "the engine's default name (no export record of this build" + (f" in {exports})" if exports else ")")
    return out, source


def _check_snapshot(snap, copy_name: str) -> None:
    names = [d.name for d in snap.manifest.documents if d.is_root]
    if names and names[0] != copy_name and snap.manifest.source_application == "Autodesk Fusion":
        raise JigError("snapshot_not_the_copy", f"the snapshot was imported from {names[0]!r}, not from the robot copy {copy_name!r}",
                       fix="import the robot copy itself, so its occurrence ids and joint values are the copy's")


def _joint_value(j) -> float:
    d = j.dofs[0]
    return float(d.value_deg if d.kind == "rotate" else d.value_mm)


def _motion_delta(j, step: float | None) -> float:
    d = j.dofs[0]
    rotate = d.kind == "rotate"
    lo, hi = (d.min_deg, d.max_deg) if rotate else (d.min_mm, d.max_mm)
    v = _joint_value(j)
    s = step if step is not None else (ROTATE_STEP_DEG if rotate else SLIDE_STEP_MM)
    if lo is not None and hi is not None and not rotate:
        s = min(s, (hi - lo) / 2.0)
    for cand in (s, -s):
        if (hi is None or v + cand <= hi + 1e-9) and (lo is None or v + cand >= lo - 1e-9):
            return cand
    return s


def _moving_joints(ov, occ_id: str, prefer: list[str]) -> list[str]:
    """One-degree joints that move this occurrence, the brief's motions first; a joint on a removed
    occurrence goes with it."""
    out = []
    gone = getattr(ov, "removed", {}) or {}
    names = prefer + sorted(n for n in ov.joints if n not in prefer)
    for n in names:
        j = ov.joints.get(n)
        if j is None or j.suppressed or len(j.dofs) != 1 or j.occurrence_one in gone or j.occurrence_two in gone:
            continue
        if occ_id in ov.moved_by(n):
            out.append(n)
    return out


def _removed(brief, placed, snap) -> dict[str, str]:
    """Robot occurrences the copy loses with the new parts: the brief's `remove` list and what each
    placed part `replaces`, {occurrence id: why}. Each is deleted from the copy (with its children)
    before the parts go in, so it is out of the clash checks on both sides. An occurrence inside a
    linked component is refused: deleting it would change that other document."""
    out = {x.occurrence: x.reason for x in getattr(brief, "remove", [])}
    for p in placed:
        for o in p.replaces:
            out[o] = f"replaced by the new part {p.name!r}"
    for o in out:
        if o not in snap.occurrences:
            raise JigError("unknown_occurrence", f"{o!r} is removed or replaced in the brief, but it is not in the snapshot",
                           occurrence=o)
        par = snap.occurrences[o].parent
        while par is not None:
            po = snap.occurrences[par]
            if snap.components[po.component].linked:
                raise JigError("removed_in_linked", f"{o!r} sits inside {par!r}, a linked component: removing it would change "
                               "that component's own document, not only the robot copy", occurrence=o, linked=par,
                               fix=f"remove {par!r} itself, or leave {o!r} in and accept its clashes")
            par = po.parent
        for p in placed:
            m = p.placement.attach_to
            if m is not None and (m == o or m.startswith(o + "+")):
                raise JigError("mount_removed", f"part {p.id!r} mounts on {m!r}, which the brief removes ({o!r})",
                               part=p.id, occurrence=o)
    return out


# ---------------------------------------------------------------- the plan

def make_place_plan(brief_path, snapshot_dir, *, copy_name: str | None = None, parts_folder: str = "parts",
                    parts: list[str] | None = None, documents: dict | None = None, exports=None,
                    mode: str = "place", source_up: str | None = None, neighbour_mm: float = NEIGHBOUR_MM,
                    motion_step: float | None = None, audit: bool = True, local_config=None,
                    team_config=None) -> tuple[dict, dict]:
    """(plan for the Fusion script, expectation for `compare` and `verify_import`).

    The robot copy and the folder holding the exported parts come from jig-team.json, pinned to the
    sandbox by jig-local.json (see jig.fusion.target): in the sandbox `copy_name` names the copy and
    must carry the copy mark; in a team's project the copy is the one jig-team.json names."""
    from jig.part import build
    from jig.pipeline import brief as briefs
    from jig.snapshot.loader import load
    from jig.snapshot.overlay import NewPart, Overlay

    if mode not in ("place", "check"):
        raise JigError("bad_option", "mode must be 'place' or 'check'", mode=mode)
    bp = Path(brief_path)
    brief = briefs.load(bp)
    parts_dir = bp.parent / "parts"
    tgt = config.load(team_config, local_config, Path.cwd(), bp.parent)
    copy_folder, copy_name = tgt.robot_copy(copy_name)
    parts_folder = tgt.folder(parts_folder)
    snap = load(Path(snapshot_dir))
    _check_snapshot(snap, copy_name)
    placed = [p for p in brief.parts if p.placement is not None]
    if parts:
        unknown = [i for i in parts if i not in {p.id for p in brief.parts}]
        if unknown:
            raise JigError("unknown_part", f"not in the brief: {', '.join(unknown)}", parts=unknown)
        unplaced = [i for i in parts if i not in {p.id for p in placed}]
        if unplaced:
            raise JigError("not_placed", f"the brief gives no placement for: {', '.join(unplaced)}", parts=unplaced)
        placed = [p for p in placed if p.id in parts]
    if not placed:
        raise JigError("not_placed", "the brief places no parts")
    for p in placed:
        if p.placement.attach_to is not None and p.placement.attach_to not in snap.occurrences:
            raise JigError("unknown_occurrence", f"part {p.id!r} mounts on {p.placement.attach_to!r}, which is not in the snapshot",
                           part=p.id, occurrence=p.placement.attach_to)
    docs, doc_from = _doc_names(brief, [p.id for p in placed], parts_dir, documents, tgt, exports)
    S = source_to_robot(snap, source_up)
    Sinv = np.linalg.inv(S)

    shapes, native = {}, {}
    for p in placed:
        r = build(parts_dir / p.filename, dict(p.params) or None)
        shapes[p.id] = r.shape()
        native[p.id] = r.summary()
    removed = _removed(brief, placed, snap)
    ov = Overlay(snap, [NewPart(p.id, p.name, shapes[p.id], p.placement.matrix, attach_to=p.placement.attach_to)
                        for p in placed], removed=removed)
    remove = [{"occurrence": o, "reason": why, "with": sorted(k for k in ov.removed if k.startswith(o + "+"))}
              for o, why in removed.items()]

    # Fusion occurrence id of each new part: "<document>:<n>", n one more than any already there
    fusion_id, jig_id = {}, {}
    for p in placed:
        n = 1
        while f"{docs[p.id]}:{n}" in snap.occurrences or f"{docs[p.id]}:{n}" in fusion_id.values():
            n += 1
        fusion_id[p.id] = f"{docs[p.id]}:{n}"
        jig_id[p.id] = ov.new_occurrences[p.id]
    to_fusion_id = {jig_id[k]: fusion_id[k] for k in fusion_id}

    def fz(m) -> list[float]:
        return _clean(_flat(Sinv @ np.asarray(m, dtype=float).reshape(4, 4)))

    plan_parts = []
    for p in placed:
        mount = p.placement.attach_to
        plan_parts.append({
            "id": p.id, "name": p.name, "document": docs[p.id], "document_from": doc_from[p.id],
            "occurrence": fusion_id[p.id], "attach_to": mount,
            "joint_name": None if mount is None else f"Jig: {p.name} to {snap.occurrences[mount].name}",
            "placement_robot_mm": _clean(list(map(float, p.placement.matrix))),
            "placement_fusion_mm": fz(p.placement.matrix),
        })

    prefer = [m.joint for m in brief.motions] if getattr(brief, "motions", None) else []
    motion_tests, motion_notes = [], []
    for p in placed:
        mount = p.placement.attach_to
        if mount is None:
            motion_notes.append({"part": p.id, "note": "grounded: no mount joint to move"})
            continue
        js = _moving_joints(ov, mount, prefer)
        if not js:
            motion_notes.append({"part": p.id, "note": f"no joint moves its mount {mount!r}: it is fixed to the robot frame"})
            continue
        jn = js[0]
        j = ov.joints[jn]
        v0 = _joint_value(j)
        delta = _motion_delta(j, motion_step)
        moved = ov.placement(jig_id[p.id], {jn: v0 + delta})
        motion_tests.append({"part": p.id, "joint": jn, "kind": j.dofs[0].kind, "value_saved": v0, "delta": delta,
                             "occurrence": fusion_id[p.id], "mount": mount,
                             "expected_robot_mm": _clean(_flat(moved)), "expected_fusion_mm": fz(moved)})

    near: dict[str, list[str]] = {}
    for p in placed:
        near[p.id] = [o for o in ov.near_occurrence(jig_id[p.id], neighbour_mm, {})
                      if o not in to_fusion_id and o != jig_id[p.id] and o not in ov.removed]
        if p.placement.attach_to and p.placement.attach_to not in near[p.id]:
            near[p.id].append(p.placement.attach_to)
    neighbours = sorted({o for v in near.values() for o in v})

    expect_audit = None
    if audit:
        import time

        from jig import audit as jaudit

        t = time.time()
        rep = jaudit.run(ov, checks=["interference"], focus=list(jig_id.values()), workers=1)
        new = set(jig_id.values())

        def fid(o):
            return to_fusion_id.get(o, o)

        clashes = [sorted(fid(o) for o in f["parts"]) for f in rep.findings if f["check"] == "interference"]
        contacts = [{"parts": sorted(fid(o) for o in c["parts"]), "kind": c["kind"], "gap_mm": c["gap_mm"]}
                    for c in rep.checked["interference"]["contacts"] if new & set(c["parts"])]
        intended = [{"parts": sorted(fid(o) for o in c["parts"]), "kind": c["kind"]}
                    for c in rep.checked["interference"]["intended_overlaps"] if new & set(c["parts"])]
        expect_audit = {"clashes": clashes, "contacts": contacts, "intended_overlaps": intended,
                        "time_s": round(time.time() - t, 2)}

    plan = {
        "copy_name": copy_name, "parts_folder": parts_folder, "target_mode": tgt.mode, **tgt.plan_fields(),
        "mode": mode, "tol_mm": TOL_MM, "tol_deg": TOL_DEG,
        "parts": plan_parts, "motion_tests": motion_tests, "remove": remove,
        "interference": {"new": [fusion_id[p.id] for p in placed], "neighbours": neighbours},
        "save_description": "Jig: placed " + ", ".join(p.name for p in placed),
    }
    expect = {
        "brief": brief.name, "copy_name": copy_name, "copy_folder": "/".join(copy_folder), "target": tgt.mode,
        "source_to_robot": _flat(S),
        "parts": [{"id": p["id"], "name": p["name"], "document": p["document"], "occurrence": p["occurrence"],
                   "jig_occurrence": jig_id[p["id"]], "attach_to": p["attach_to"],
                   "placement_robot_mm": p["placement_robot_mm"], "placement_fusion_mm": p["placement_fusion_mm"],
                   "native": native[p["id"]]} for p in plan_parts],
        "motion_tests": motion_tests, "motion_notes": motion_notes, "remove": remove,
        "neighbours": {fusion_id[k]: v for k, v in near.items()}, "neighbour_mm": neighbour_mm,
        "audit": expect_audit, "tol_mm": TOL_MM, "tol_deg": TOL_DEG,
    }
    return plan, expect


def script_text(plan: dict, entry: str = "place") -> str:
    from jig.fusion.writer import guard_text, save_text

    runtime = RUNTIME.read_text(encoding="utf-8") + guard_text() + save_text()
    data = json.dumps(plan, separators=(",", ":"))
    call = {"place": "Placer(PLAN).run()", "copy": "copy_robot(PLAN)", "open": "open_copy(PLAN)",
            "close": "close_copy(PLAN)"}[entry]
    return (f"{runtime}\n\n# ---- plan written by `jig fusion-{entry}-script` ----\n"
            f"PLAN = json.loads({data!r})\n\n\n"
            f"def run(_context: str):\n    {call}\n")


def write_place_script(brief_path, snapshot_dir, out_path, *, copy_name: str | None = None, **kw) -> dict:
    out = Path(out_path)
    if kw.get("exports") is None:
        kw["exports"] = out.parent  # the export scripts and their records usually sit beside the placement script
    plan, expect = make_place_plan(brief_path, snapshot_dir, copy_name=copy_name, **kw)
    out.write_text(script_text(plan), encoding="utf-8")
    exp = out.with_suffix(".expect.json")
    exp.write_text(json.dumps(expect, indent=1), encoding="utf-8")
    return {"ok": True, "script": str(out), "expect": str(exp), "copy": plan["copy_name"], "target": plan["target_mode"],
            "mode": plan["mode"],
            "parts": [{"id": p["id"], "document": p["document"], "document_from": p["document_from"],
                       "occurrence": p["occurrence"], "attach_to": p["attach_to"]}
                      for p in plan["parts"]],
            "motion_tests": [{"part": m["part"], "joint": m["joint"], "delta": m["delta"]} for m in plan["motion_tests"]],
            "motion_notes": expect["motion_notes"],
            "remove": [{"occurrence": r["occurrence"], "reason": r["reason"], "with": len(r["with"])} for r in remove_of(plan)],
            "neighbours": len(plan["interference"]["neighbours"]),
            "audit": None if expect["audit"] is None else {"clashes": len(expect["audit"]["clashes"]),
                                                          "contacts": len(expect["audit"]["contacts"]),
                                                          "time_s": expect["audit"]["time_s"]}}


def remove_of(plan_or_expect: dict) -> list[dict]:
    return plan_or_expect.get("remove") or []


def write_copy_script(out_path, *, source_name: str, copy_name: str, local_config=None, team_config=None) -> dict:
    """The script that copies the robot document into a plainly named copy (part 1). Sandbox only:
    in a team's project the team makes the copy and records it in jig-team.json."""
    t = config.load(team_config, local_config)
    if t.mode != "sandbox":
        raise JigError("copy_by_team", "Jig copies the robot only in the sandbox; in a team's project the team makes "
                       "the copy in Fusion and names it in jig-team.json (fusion.robot_copy)")
    folder, copy_name = t.robot_copy(copy_name)
    if COPY_MARK in source_name:
        raise JigError("not_a_copy", f"the source {source_name!r} already carries the copy mark {COPY_MARK!r}")
    plan = {"source_name": source_name, "copy_name": copy_name, **t.plan_fields()}
    Path(out_path).write_text(script_text(plan, entry="copy"), encoding="utf-8")
    return {"ok": True, "script": str(out_path), "source": source_name, "copy": copy_name, "folder": "/".join(folder)}


def write_copy_doc_script(out_path, action: str, *, copy_name: str, local_config=None, team_config=None) -> dict:
    """The script that opens ("open") or closes ("close") the robot copy, changing nothing: the steps
    around a read-only re-import of the copy. Works in the sandbox and on a team's recorded copy."""
    if action not in ("open", "close"):
        raise JigError("bad_option", f"action must be open or close, not {action!r}")
    t = config.load(team_config, local_config)
    folder, copy_name = t.robot_copy(copy_name)
    plan = {"copy_name": copy_name, **t.plan_fields()}
    Path(out_path).write_text(script_text(plan, entry=action), encoding="utf-8")
    return {"ok": True, "script": str(out_path), "copy": copy_name, "folder": "/".join(folder), "action": action}


# ---------------------------------------------------------------- reading results

def parse_output(text: str, tag: str = "JIG_PLACE") -> dict:
    """The last `tag {json}` in a script's output (a check run also repeats it in its rollback error)."""
    hits = re.findall(re.escape(tag) + r" (\{.*?\})(?=\s*$|\s*['\"]|\n)", text, flags=re.MULTILINE | re.DOTALL)
    if not hits:
        raise JigError("no_report", f"no {tag} line in the Fusion output")
    for h in reversed(hits):
        try:
            return json.loads(h)
        except json.JSONDecodeError:
            continue
    raise JigError("no_report", f"the {tag} line is not valid JSON")


def _saved_version(report: dict) -> dict:
    """The version the save made, or None and why. A report without 'version_before_save' is from a
    script that read the version before Fusion had updated it, so its number is not used."""
    v, before = report.get("version"), report.get("version_before_save")
    if v is not None and before is not None and v > before:
        return {"saved_version": v}
    if not report.get("saved"):
        note = "nothing was saved"
    elif before is None:
        note = "version after save: unknown (the script that ran read it too early; write the script again)"
    else:
        note = report.get("version_note") or "version after save: unknown"
    return {"saved_version": None, "saved_version_note": note}


def compare(expect: dict, report: dict) -> dict:
    """The self-check table: placements, motion, the occurrences the brief removes or replaces (gone
    from the copy), and Fusion's interference against jig.audit."""
    tol_mm, tol_deg = expect["tol_mm"], expect["tol_deg"]
    want = {p["occurrence"]: p for p in expect["parts"]}
    rows = []
    got = {r["occurrence"]: r for r in report.get("placements", [])}
    for occ, p in want.items():
        r = got.get(occ)
        if r is None:
            rows.append({"part": p["id"], "check": "placement", "ok": False, "note": "not in the Fusion report"})
            continue
        dt, da = mat_diff(r["placement_fusion_mm"], p["placement_fusion_mm"])
        rows.append({"part": p["id"], "check": "placement", "translation_diff_mm": dt, "rotation_diff_deg": da,
                     "linked": r.get("linked"), "ok": dt <= tol_mm and da <= tol_deg and bool(r.get("linked"))})
    mrep = {(m["part"], m["joint"]): m for m in report.get("motion", [])}
    for m in expect["motion_tests"]:
        r = mrep.get((m["part"], m["joint"]))
        if r is None:
            rows.append({"part": m["part"], "check": f"follows {m['joint']}", "ok": False, "note": "not in the Fusion report"})
            continue
        rows.append({"part": m["part"], "check": f"follows {m['joint']} {m['delta']:+g}",
                     "moved_mm": r["part_moved_mm"], "turned_deg": r["part_turned_deg"],
                     "relative_to_mount_mm": r["relative_to_mount_diff_mm"], "vs_snapshot_mm": r["vs_snapshot_diff_mm"],
                     "vs_snapshot_deg": r["vs_snapshot_diff_deg"], "restored_mm": r["restored_diff_mm"], "ok": bool(r["ok"])})
    for n in expect["motion_notes"]:
        rows.append({"part": n["part"], "check": "follows mount", "ok": None, "note": n["note"]})
    gone = {r["occurrence"]: r for r in report.get("removed", [])}
    for r in remove_of(expect):
        g = gone.get(r["occurrence"])
        rows.append({"part": r["occurrence"], "check": "removed from the copy", "reason": r["reason"],
                     "with": len(r["with"]), "ok": bool(g and g.get("gone")),
                     **({} if g else {"note": "not in the Fusion report"})})
    inter = None
    fi = report.get("interference")
    if expect.get("audit") is not None and fi is not None:
        a = expect["audit"]
        f_clash = sorted({tuple(r["parts"]) for r in fi["pairs"] if not r["coincident"] and r["volume_mm3"] > 1e-3})
        f_touch = sorted({tuple(r["parts"]) for r in fi["pairs"] if r["coincident"] or r["volume_mm3"] <= 1e-3})
        j_clash = sorted({tuple(p) for p in a["clashes"]})
        j_touch = sorted({tuple(c["parts"]) for c in a["contacts"]})
        j_fit = sorted({tuple(c["parts"]) for c in a["intended_overlaps"]})
        clash_agree = set(f_clash) - set(j_fit) == set(j_clash)
        touch_unexplained = sorted(set(f_touch) - set(j_touch) - set(j_clash) - set(j_fit))
        inter = {"fusion_clashes": f_clash, "jig_clashes": j_clash, "fusion_touching": f_touch, "jig_touching": j_touch,
                 "jig_intended_overlaps": j_fit, "jig_touching_not_in_fusion": sorted(set(j_touch) - set(f_touch)),
                 "fusion_touching_not_in_jig": touch_unexplained, "bodies": fi.get("bodies"),
                 "fusion_time_s": fi.get("time_s"), "jig_time_s": a.get("time_s"),
                 "ok": clash_agree and not touch_unexplained}
        rows.append({"part": "all", "check": "interference vs jig.audit", "ok": inter["ok"],
                     "fusion_clashes": len(f_clash), "jig_clashes": len(j_clash),
                     "fusion_touching": len(f_touch), "jig_touching": len(j_touch)})
    ok = all(r["ok"] is not False for r in rows) and bool(report.get("ok", True))
    return {"ok": ok, "copy": expect["copy_name"], **_saved_version(report), "rows": rows,
            "interference": inter, "time_s": report.get("time_s")}


def verify_import(expect: dict, snapshot_dir, *, tol_mm: float = TOL_MM, tol_deg: float = TOL_DEG,
                  volume_rel_tol: float = 1e-4) -> dict:
    """After the copy is imported again: each new part is where the brief put it (robot frame), is
    the same solid as the native build, and is fixed to its mount by a joint; every occurrence the
    brief removes or replaces is gone, with its children."""
    from jig.snapshot.loader import load

    snap = snapshot_dir if hasattr(snapshot_dir, "occurrences") else load(Path(snapshot_dir))
    rows = []
    for p in expect["parts"]:
        occ = p["occurrence"]
        if occ not in snap.occurrences:
            rows.append({"part": p["id"], "occurrence": occ, "ok": False, "note": "not in the import"})
            continue
        dt, da = mat_diff(snap.placement(occ), p["placement_robot_mm"])
        row = {"part": p["id"], "occurrence": occ, "translation_diff_mm": dt, "rotation_diff_deg": da}
        try:
            from build123d import Shape

            from jig.measure.core import volume

            vol = float(volume(Shape.cast(snap.local_shape(snap.occurrences[occ].component)))["volume_mm3"])
        except JigError:  # a part without exact geometry is reported, not fatal
            vol = None
        nat = p["native"].get("volume_mm3")
        row["volume_mm3"] = vol
        row["native_volume_mm3"] = nat
        vol_ok = vol is not None and nat is not None and abs(vol - nat) <= volume_rel_tol * nat
        joined = None
        if p["attach_to"] is not None:
            joined = any({j.occurrence_one, j.occurrence_two} == {occ, p["attach_to"]} for j in snap.motion.joints)
            row["joint_to_mount"] = joined
        row["ok"] = dt <= tol_mm and da <= tol_deg and vol_ok and joined is not False
        rows.append(row)
    for r in remove_of(expect):
        still = [o for o in [r["occurrence"], *r["with"]] if o in snap.occurrences]
        rows.append({"part": r["occurrence"], "check": "removed", "still_there": still, "ok": not still})
    return {"ok": all(r["ok"] for r in rows), "snapshot": str(getattr(snap, "root", snapshot_dir)), "rows": rows}
