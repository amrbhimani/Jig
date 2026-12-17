"""`jig brief show BRIEF --part ID [--stage part]`: only what the builder needs for one part.

The whole brief is the builder's largest read (measured: 10.9 KB of JSON plus 5.9 KB of text for a
two-part brief), and most of it is for the other parts and the later stages. This gives one part:
its spec (material by the engine's material name, fixed parameters, print orientation), the
requirements of the chosen stage that name it, the holes it shares with other parts or must line
up with on the robot (`interfaces`, at every stage: in the part's own frame where the brief places
it, each marked `stage: fit` with the check that tests it), and the printer when a
bed-fit requirement needs it. At the fit stage (and `all`) it also gives what the fit checker
places and moves: the part's placement and attach_to, what it replaces, the robot-frame hole
positions, the motions its requirements sweep through, the occurrences the brief removes and the
accepted risks that name it. Sources, placements and other parts are left out; `jig brief
validate` and the brief itself have the rest.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from jig.core import JigError
from jig.pipeline.brief import STAGES, Brief, stage_of

DROP = {"source", "part", "kind"}


def _names_part(req, part_id: str) -> bool:
    if getattr(req, "part", None) == part_id:
        return True
    if part_id in (getattr(req, "parts", None) or []):
        return True
    if req.kind == "clearance" and not req.parts:
        return True  # every placed new part
    if req.kind == "tool_access":
        return any(s.part == part_id for s in req.screws)
    return False


def _compact(req) -> dict:
    d = req.model_dump(exclude_none=True)
    out = {"id": d.pop("id"), "kind": req.kind}
    for k in DROP:
        d.pop(k, None)
    if req.kind == "tool_access":
        d["screws"] = [{k: v for k, v in s.items() if k != "part"} for s in d["screws"]]
    out.update(d)
    return out


def _material(name: str) -> dict:
    from jig.physics.materials import describe_material

    try:
        m = describe_material(name)
    except JigError:
        return {"material": name}  # a plain name for a metal part, not in the data
    return {"material": name, "material_kind": m["kind"], **({"material_family": m["family"]} if m.get("family") else {})}


# Interface holes are checked at the fit stage (against the robot or the other new part), but they
# fix where this part's own holes go, so the builder gets them at every stage, in the part's frame.
HOLES_NOTE = ("make these holes at these points (part frame) and diameters; the fit stage checks them, so a part-stage "
              "pass does not cover them")


def _to_part(placement, p_robot) -> list[float] | None:
    if placement is None:
        return None
    m = np.asarray(placement.matrix, float).reshape(4, 4)
    p = np.linalg.inv(m) @ np.array([*p_robot, 1.0])
    return [round(float(x), 4) for x in p[:3]]


def _axis_to_part(placement, axis) -> list[float] | None:
    if placement is None:
        return None
    r = np.asarray(placement.matrix, float).reshape(4, 4)[:3, :3]
    a = r.T @ np.asarray(axis, float)
    return [round(float(x), 6) for x in a]


def part_view(b: Brief, part_id: str, stage: str = "part") -> dict[str, Any]:
    """The builder's view of one part (see the module notes). stage: part, fit, physics or all."""
    spec = next((p for p in b.parts if p.id == part_id), None)
    if spec is None:
        raise JigError("unknown_part", f"the brief has no part {part_id!r}", part=part_id, parts=[p.id for p in b.parts],
                       fix="use one of the part ids listed in `parts`")
    if stage != "all" and stage not in STAGES:
        raise JigError("bad_option", "stage must be part, fit, physics or all", value=stage,
                       fix="pass --stage part, fit, physics or all")
    part: dict[str, Any] = {"id": spec.id, "name": spec.name, "file": spec.file or f"{spec.id}.yaml", **_material(spec.material)}
    if spec.params:
        part["params"] = spec.params
    if spec.print_orientation is not None:
        part["print_orientation"] = spec.print_orientation.model_dump(exclude_none=True, exclude={"source"})
    if spec.note:
        part["note"] = spec.note
    fit = stage in ("fit", "all")
    if fit:  # where the part goes on the robot: what the fit checker places and moves
        if spec.placement is not None:
            part["placement"] = spec.placement.model_dump(exclude_none=True, exclude={"source"})
        if spec.replaces:
            part["replaces"] = list(spec.replaces)
    mine = [r for r in b.requirements if _names_part(r, part_id)]
    reqs = [_compact(r) for r in mine if stage == "all" or stage_of(r) == stage]
    later = {}
    for r in mine:
        s = stage_of(r)
        if stage != "all" and s != stage:
            later[s] = later.get(s, 0) + 1
    holes = []
    for r in b.requirements:  # holes to line up with the robot: given in the part frame
        if r.kind == "interface" and r.part == part_id:
            holes.append({"interface": r.id, "stage": "fit", "checked_by": r.id, "frame": "part", "build": HOLES_NOTE,
                          "with": r.occurrence, "position_tolerance_mm": r.position_tolerance_mm,
                          "holes": [h.model_dump(exclude_none=True, exclude=None if fit else {"robot_point_mm"})
                                    for h in r.holes]})
    for si in b.interfaces:  # holes shared with the other new parts
        if part_id not in si.parts:
            continue
        pts = []
        for p in si.points:
            d = {"name": p.name, "diameter_mm": p.hole_diameter_mm.get(part_id)}
            in_part = _to_part(spec.placement, p.position_mm)
            if in_part is not None:
                d["point_mm"] = in_part
                d["axis"] = _axis_to_part(spec.placement, p.axis)
            if in_part is None or fit:
                d["robot_point_mm"], d["robot_axis"] = list(p.position_mm), list(p.axis)
            if p.keepout is not None:
                d["keepout"] = p.keepout.model_dump()
            pts.append(d)
        holes.append({"interface": si.id, "stage": "fit", "checked_by": si.id,
                      "frame": "part" if spec.placement is not None else "robot (the brief does not place this part)",
                      "build": HOLES_NOTE, "name": si.name, "with": [x for x in si.parts if x != part_id],
                      "position_tolerance_mm": si.position_tolerance_mm, "diameter_tolerance_mm": si.diameter_tolerance_mm,
                      "points": pts})
    out: dict[str, Any] = {"ok": True, "brief": b.name, "stage": stage, "part": part, "requirements": reqs}
    if holes:
        out["interfaces"] = holes
    if any(r["kind"] == "bed_fit" for r in reqs) and b.team.printer is not None:
        out["printer"] = {"name": b.team.printer.name, "bed_mm": list(b.team.printer.bed_mm)}
    ps = b.team.print_settings.model_dump(exclude_none=True, exclude={"source"})
    if ps:
        out["print_settings"] = ps
    accepted = [a.item for a in b.style.accepted if a.part in (None, part_id)]
    if accepted:
        out["style_accepted"] = accepted
    if fit:
        named = {m for r in b.requirements if _names_part(r, part_id) for m in (getattr(r, "motions", None) or [])}
        motions = [m.model_dump(exclude_none=True, exclude={"source"}) for m in b.motions if m.name in named]
        if motions:
            out["motions"] = motions  # the motions this part's requirements sweep through
        if b.remove:
            out["removed"] = [{"occurrence": r.occurrence, "reason": r.reason} for r in b.remove]
        risks = [a.model_dump(exclude={"source"}) for a in b.accepted
                 if part_id in a.parts or any(r.id == a.requirement and _names_part(r, part_id) for r in b.requirements)]
        if risks:
            out["accepted_risks"] = risks
    if later:
        out["other_stages"] = later  # requirements on this part checked at later stages (counts)
    return out
