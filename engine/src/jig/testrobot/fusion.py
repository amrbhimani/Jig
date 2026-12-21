"""Turn the neutral robot definition into Fusion scripts that build the same robot as a real
assembly in the sandbox project's `test-robot` folder (spec 12, the G2 test).

Documents: every SourceDocument of the definition becomes a Fusion document in that folder. Its
non-root documents are built first; the root document links each of them in at the occurrence
that holds the linked sub-assembly (``linked`` parts). Fusion's new designs are Y-up here, so the
root document stands the robot up: robot (x, y, z) goes to Fusion (x, z, -y), front toward +z.
The import turns that back (see jig.fusion.importer).

Scripts, run one at a time through the Fusion MCP, in the order written:
  1  one per linked document: build it and save it (stage 'new')
  2  root document, geometry: components, bodies, occurrences, links; save
  3  root document, assembly: flags, joints, rigid groups, placement check; save a new version

Fusion constraints that shape the plan, all checked here so a script never fails half-way:
  - a component used more than once holds its children at one place in its own frame, so every
    occurrence of a sub-assembly must have the same child placements relative to itself;
  - a part inside a linked sub-assembly belongs to the linked document;
  - a joint that touches a linked part from the root document must be as-built;
  - a joint made from two points aligns the two parts' z axes, so joints between parts whose z
    axes differ are as-built in the definition (the builder refuses any joint that moves a part);
  - joint axes must lie along an axis of the joint's own frame.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from jig.core import JigError
from jig.snapshot import transforms as tf
from jig.testrobot.definition import RobotDef

RUNTIME = Path(__file__).with_name("fusion_runtime.py")
FOLDER = "test-robot"
ROBOT_TO_FUSION_Y_UP = np.array([[1.0, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]])  # (x, y, z) -> (x, z, -y)
PLACE_TOL = 1e-9


def doc_names(robot: RobotDef, prefix: str = "") -> dict[str, str]:
    """Fusion document name per definition document key."""
    return {d.key: prefix + d.name for d in robot.documents}


def _flat(m: np.ndarray) -> list[float]:
    out = [float(x) for x in np.asarray(m, float).reshape(16)]
    return [0.0 if abs(x) < 1e-12 else x for x in out]


def check_recipe(r, where: str) -> None:
    """Refuse a recipe the Fusion builder cannot make (so no script fails half-way). Prisms must
    be rectangles: the builder makes them as oriented boxes."""
    if r.op == "prism":
        p = [np.asarray(x, float) for x in r.points_mm]
        ok = len(p) == 4
        if ok:
            sides = [p[(i + 1) % 4] - p[i] for i in range(4)]
            ok = all(np.linalg.norm(v) > 1e-9 for v in sides) and all(
                abs(float(np.dot(sides[i], sides[(i + 1) % 4]))) < 1e-9 * max(1.0, float(np.linalg.norm(sides[i]) ** 2))
                for i in range(4)) and np.allclose(sides[0], -sides[2], atol=1e-9)
        if not ok:
            raise JigError("unsupported_recipe", f"{where}: the Fusion builder makes only rectangular prisms",
                           fix="draw the outline as a rectangle, or as box, cylinder and cut recipes")
    elif r.op == "union":
        for it in r.items:
            check_recipe(it, where)
    elif r.op == "cut":
        check_recipe(r.base, where)
        for t in r.tools:
            check_recipe(t, where)


def make_plans(robot: RobotDef, *, local_config: str | Path, prefix: str = "") -> list[dict]:
    """The plans for every build script, in run order."""
    for part in robot.parts:
        for b in part.bodies:
            check_recipe(b.solid, f"part {part.id!r} body {b.name!r}")
    names = doc_names(robot, prefix)
    root_key = next(d.key for d in robot.documents if d.is_root)
    parts = {p.id: p for p in robot.parts}
    occ = {o.id: o for o in robot.occurrences}
    absm = {o.id: tf.to_matrix(o.placement) for o in robot.occurrences}
    children: dict[str | None, list[str]] = {}
    for o in robot.occurrences:
        children.setdefault(o.parent, []).append(o.id)

    # the occurrence holding each linked document (its topmost occurrence of that document)
    link_root: dict[str, str] = {}
    for o in robot.occurrences:
        p = parts[o.part]
        if p.document != root_key and (o.parent is None or parts[occ[o.parent].part].document != p.document):
            if p.document in link_root:
                raise JigError("linked_document_twice", "the builder links each document once", document=p.document)
            link_root[p.document] = o.id

    def doc_of_occ(oid: str) -> str:
        return parts[occ[oid].part].document

    def inside(oid: str, top: str) -> bool:
        return oid == top or oid.startswith(top + "+")

    # every occurrence below a linked root must belong to that document
    for key, top in link_root.items():
        for o in robot.occurrences:
            if inside(o.id, top) and doc_of_occ(o.id) != key:
                raise JigError("not_realisable", f"{o.id!r} sits inside the linked {key!r} sub-assembly but belongs to {doc_of_occ(o.id)!r}",
                               occurrence=o.id)

    def build_tree(doc_key: str, frame: np.ndarray, top: str | None) -> tuple[dict, list, dict]:
        """parts table (with children of containers), root-level items and expected placements."""
        table: dict[str, dict] = {}
        child_local: dict[str, list] = {}
        expect: dict[str, list[float]] = {}

        def rel(oid: str) -> np.ndarray:
            par = occ[oid].parent
            if par is None or par == top:
                return absm[oid]
            return tf.inverse(absm[par]) @ absm[oid]

        def visit(oid: str, base_path: str) -> dict:
            o = occ[oid]
            p = parts[o.part]
            if p.id not in table:
                table[p.id] = {"name": p.name, "description": p.description, "children": [],
                               "bodies": [{"name": b.name, "material": None if b.material == robot.default_material else b.material,
                                           "hidden": b.hidden, "solid": b.solid.model_dump(mode="json")} for b in p.bodies]}
            kids = children.get(oid, [])
            sig = [(occ[k].part, rel(k)) for k in kids]
            if p.id in child_local:
                prev = child_local[p.id]
                if len(prev) != len(sig) or any(a[0] != b[0] or not np.allclose(a[1], b[1], atol=PLACE_TOL) for a, b in zip(prev, sig)):
                    raise JigError("not_realisable", f"{oid!r}: a repeated sub-assembly must hold its children at the same places in its own frame",
                                   occurrence=oid)
            else:
                child_local[p.id] = sig
                table[p.id]["children"] = [{"part": occ[k].part, "local": _flat(rel(k))} for k in kids]
            for k in kids:
                visit(k, base_path)
            return {}

        items = []
        level = children.get(top, []) if top else children.get(None, [])
        top_inv = tf.inverse(absm[top]) if top else np.eye(4)
        for oid in level:
            if doc_of_occ(oid) != doc_key:
                continue  # a linked sub-assembly: inserted, not built
            items.append({"part": occ[oid].part, "local": _flat(frame @ top_inv @ absm[oid])})
            visit(oid, "")
        # expected placements: everything this document shows, in the document's frame
        base = tf.inverse(absm[top]) if top else np.eye(4)
        for o in robot.occurrences:
            if top is None or (o.id != top and inside(o.id, top)):
                path = o.id[len(top) + 1:] if top else o.id
                expect[path] = _flat(frame @ base @ absm[o.id])
        return table, items, expect

    def joint_plans(doc_key: str, frame: np.ndarray, top: str | None) -> list[dict]:
        out = []
        for j in robot.joints:
            sides = [j.occurrence_one, j.occurrence_two]
            in_link = [next((k for k, t in link_root.items() if inside(s, t)), None) for s in sides]
            if top is not None:
                if not all(inside(s, top) for s in sides):
                    continue
            elif all(x is not None and x == in_link[0] for x in in_link):
                continue  # lives in the linked document
            if top is None and any(x is not None for x in in_link) and not j.as_built:
                raise JigError("not_realisable", f"joint {j.name!r} touches a linked part from the root document; make it as-built", joint=j.name)

            def path(s: str) -> str:
                return s[len(top) + 1:] if top else s

            base = tf.inverse(absm[top]) if top else np.eye(4)
            if j.dofs:
                origin = j.dofs[0].origin_mm if j.dofs[0].kind == "rotate" else None
            else:
                origin = None
            if origin is None:
                origin = absm[j.occurrence_two][:3, 3]
            o_doc = (frame @ base @ np.append(np.asarray(origin, float), 1.0))[:3]
            rec = {"name": j.name, "type": j.type, "one": path(j.occurrence_one), "two": path(j.occurrence_two),
                   "as_built": j.as_built, "origin_fusion_mm": [float(x) for x in o_doc]}
            if j.type not in ("rigid", "revolute", "slider"):
                raise JigError("joint_type_not_supported", f"joint {j.name!r}: the builder makes rigid, revolute and slider joints", joint=j.name)
            if j.dofs:
                d = j.dofs[0]
                rec["axis_fusion"] = [float(x) for x in (frame @ base)[:3, :3] @ np.asarray(d.axis, float)]
                rec["min"], rec["max"] = (d.min_deg, d.max_deg) if d.kind == "rotate" else (d.min_mm, d.max_mm)
                value = d.value_deg if d.kind == "rotate" else d.value_mm
                if abs(value) > 1e-12:
                    raise JigError("joint_value_not_supported", "the builder makes joints at value 0", joint=j.name)
            out.append(rec)
        return out

    def groups(top: str | None) -> list[dict]:
        out = []
        for g in robot.rigid_groups:
            ins = [top is not None and inside(o, top) for o in g.occurrences]
            linked = [any(inside(o, t) for t in link_root.values()) for o in g.occurrences]
            if top is not None and all(ins):
                out.append({"name": g.name, "occurrences": [o[len(top) + 1:] for o in g.occurrences]})
            elif top is None and not any(linked):
                out.append({"name": g.name, "occurrences": list(g.occurrences)})
            elif top is None and not all(linked):
                raise JigError("not_realisable", f"rigid group {g.name!r} mixes linked and root parts", group=g.name)
        return out

    def flags(top: str | None) -> dict:
        out = {}
        for o in robot.occurrences:
            if top is None and any(inside(o.id, t) for t in link_root.values()):
                if o.id in link_root.values() and (o.hidden or o.grounded):
                    out[o.id] = {"hidden": o.hidden, "grounded": o.grounded}
                continue  # flags inside a linked part are set in its own document
            if top is not None and not (o.id != top and inside(o.id, top)):
                continue
            if o.hidden or o.grounded:
                out[o.id[len(top) + 1:] if top else o.id] = {"hidden": o.hidden, "grounded": o.grounded}
        return out

    def materials(table: dict) -> list[dict]:
        used = sorted({b["material"] for p in table.values() for b in p["bodies"] if b["material"]})
        return [{"name": m, "density_g_per_cm3": robot.material(m).density_g_per_cm3} for m in used]

    cfg = str(Path(local_config).resolve())
    plans = []
    for key, top in link_root.items():
        frame = np.eye(4)
        table, items, expect = build_tree(key, frame, top)
        plans.append({"stage": "new", "doc_name": names[key], "folder": FOLDER, "local_config": cfg, "materials": materials(table),
                      "parts": table, "occurrences": items, "flags": flags(top), "joints": joint_plans(key, frame, top),
                      "rigid_groups": groups(top), "expect": expect, "label": f"linked document {key}"})
    frame = ROBOT_TO_FUSION_Y_UP
    table, items, expect = build_tree(root_key, frame, None)
    inserts = [{"doc_name": names[k], "local": _flat(frame @ absm[t]), "occurrence": t} for k, t in link_root.items()]
    geo_expect = {k: v for k, v in expect.items() if not any(k == t or k.startswith(t + "+") for t in link_root.values())}
    plans.append({"stage": "new", "doc_name": names[root_key], "folder": FOLDER, "local_config": cfg, "materials": materials(table),
                  "parts": table, "occurrences": items, "inserts": [], "flags": {}, "joints": [], "rigid_groups": [],
                  "expect": geo_expect, "label": "root document: geometry"})
    plans.append({"stage": "continue", "doc_name": names[root_key], "folder": FOLDER, "local_config": cfg, "materials": [],
                  "parts": {}, "occurrences": [], "inserts": inserts, "flags": flags(None), "joints": joint_plans(root_key, frame, None),
                  "rigid_groups": groups(None), "expect": expect, "label": "root document: links, joints, groups"})
    return plans


def script_text(plan: dict) -> str:
    from jig.fusion.writer import save_text

    runtime = RUNTIME.read_text(encoding="utf-8") + save_text()
    data = json.dumps(plan, separators=(",", ":"))
    return (f"{runtime}\n\n# ---- plan written by `jig testrobot fusion-scripts` ----\nPLAN = json.loads({data!r})\n\n\n"
            "def run(_context: str):\n    Builder(PLAN).build()\n")


def write_scripts(definition: str | Path | RobotDef, out_dir: str | Path, *, local_config: str | Path, prefix: str = "") -> dict:
    """Write the numbered build scripts for a robot definition (robot-definition.json)."""
    robot = definition if isinstance(definition, RobotDef) else RobotDef.model_validate_json(Path(definition).read_bytes())
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    plans = make_plans(robot, local_config=local_config, prefix=prefix)
    files = []
    for i, plan in enumerate(plans, 1):
        name = f"{i:02d}-{re.sub(r'[^a-z0-9]+', '-', plan['label'].lower()).strip('-')}.py"
        (out / name).write_text(script_text(plan), encoding="utf-8")
        files.append({"script": str(out / name), "document": plan["doc_name"], "stage": plan["stage"], "label": plan["label"],
                      "parts": len(plan["parts"]), "joints": len(plan["joints"]), "occurrences_checked": len(plan["expect"])})
    return {"ok": True, "folder": FOLDER, "documents": doc_names(robot, prefix), "scripts": files}


def change_plan(doc_name: str, component: str, tool: dict, *, local_config: str | Path, description: str) -> dict:
    return {"stage": "change", "doc_name": doc_name, "folder": FOLDER, "local_config": str(Path(local_config).resolve()),
            "change": {"component": component, "tool": tool, "description": description}}


def doc_plan(doc_name: str, action: str, *, local_config: str | Path) -> dict:
    """Open ("open") or close ("close") a built test-robot document unchanged: the steps around a
    read-only import of it (`jig fusion-import-script --doc-name`)."""
    if action not in ("open", "close"):
        raise JigError("bad_option", f"action must be open or close, not {action!r}")
    return {"stage": action, "doc_name": doc_name, "folder": FOLDER, "local_config": str(Path(local_config).resolve())}


def update_plan(doc_name: str, *, local_config: str | Path) -> dict:
    return {"stage": "update", "doc_name": doc_name, "folder": FOLDER, "local_config": str(Path(local_config).resolve())}


MOTION_POSES = [
    {"name": "lift up", "pose": {"Lift": 150.0}},
    {"name": "turret turned", "pose": {"Turret": 60.0}},
    {"name": "wheels and transfer", "pose": {"Drive FR": 90.0, "Drive FL": 45.0, "Transfer A": 30.0, "Transfer C": 200.0}},
    {"name": "everything at once", "pose": {"Lift": 250.0, "Turret": -120.0, "Flywheel": 90.0, "Drive BL": 270.0,
                                            "Transfer B": 135.0}},
]


def motion_plan(definition: str | Path | RobotDef, doc_name: str, out_file: str | Path, *, local_config: str | Path,
                poses: list[dict] | None = None) -> dict:
    """Plan for the motion check: Fusion sets each pose's joint values, writes every occurrence's world
    placement to out_file, and rolls everything back (readOnly: false; ends in JIG_ROLLBACK).

    Pose values are in the definition's terms. Fusion may hold a joint about the reverse axis (the
    builder does that when no direction of the joint geometry points the defined way), so the plan
    carries each joint's defined axis in Fusion's frame and the script turns values round to match."""
    robot = definition if isinstance(definition, RobotDef) else RobotDef.model_validate_json(Path(definition).read_text(encoding="utf-8"))
    poses = poses if poses is not None else MOTION_POSES
    joints = {j.name: j for j in robot.joints}
    axes = {}
    for p in poses:
        for name in p["pose"]:
            if name not in joints or not joints[name].dofs:
                raise JigError("unknown_joint", f"no movable joint {name!r} in the definition", joint=name)
            axes[name] = [float(x) for x in ROBOT_TO_FUSION_Y_UP[:3, :3] @ np.asarray(joints[name].dofs[0].axis, float)]
    return {"stage": "motion", "doc_name": doc_name, "folder": FOLDER, "local_config": str(Path(local_config).resolve()),
            "poses": poses, "axes": axes, "out": str(Path(out_file).resolve())}


def read_motion(path: str | Path) -> list[dict]:
    """The motion check's output as compare_motion takes it: placements in the robot frame (z up)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    to_robot = np.linalg.inv(ROBOT_TO_FUSION_Y_UP)
    out = []
    for p in data["poses"]:
        pl = {}
        for oid, m in p["placements_fusion_mm"].items():
            r = to_robot @ np.asarray(m, float).reshape(4, 4)
            r[3] = (0.0, 0.0, 0.0, 1.0)
            pl[oid] = [float(x) for x in r.reshape(16)]
        out.append({"name": p["name"], "pose": p["pose"], "placements": pl})
    return out
