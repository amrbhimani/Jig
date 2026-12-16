"""Robot import from Fusion (spec 6.1): the read-only import script, and the conversion of what it
writes (fusion/scan.json + parts/*.step) into a raw Jig snapshot that `jig snapshot prepare` makes
ready.

The script never embeds hub or project names; it asserts the active document name it is given.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from jig.core import JigError

RUNTIME = Path(__file__).with_name("import_runtime.py")
SCAN = "fusion/scan.json"
IMPORTER = "jig.fusion import 1.0"
SOURCE_APPLICATION = "Autodesk Fusion"
DEFAULT_BUDGET_S = 40.0  # one MCP script call times out after about 60 s

_AXES = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}

# Rotation taking the source frame to the robot frame (z up, front toward -y). Fusion's Y-up
# designs face their front view (+z) forward, so +z there becomes -y here; a Z-up design faces -y.
_TO_ROBOT = {
    "+z": np.eye(3),
    "+y": np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]]),  # x -> x, y -> z, z -> -y
    "-z": np.array([[1.0, 0, 0], [0, -1, 0], [0, 0, -1]]),
    "-y": np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]]),
    "+x": np.array([[0.0, 0, -1], [0, 1, 0], [1, 0, 0]]),
    "-x": np.array([[0.0, 0, 1], [0, 1, 0], [-1, 0, 0]]),
}


def import_plan(out_dir: str | Path, doc_name: str, *, project: str | None = None, previous: str | Path | None = None,
                budget_s: float = DEFAULT_BUDGET_S, read_properties: bool = False, hidden_pass: bool = False) -> dict:
    return {
        "mode": "hidden" if hidden_pass else "read",
        "read_properties": read_properties,
        "out_dir": str(Path(out_dir).resolve()),
        "doc_name": doc_name,
        "project": project,
        "previous": str(Path(previous).resolve()) if previous else None,
        "budget_s": float(budget_s),
    }


def script_text(plan: dict) -> str:
    runtime = RUNTIME.read_text(encoding="utf-8")
    data = json.dumps(plan, separators=(",", ":"))
    return (
        f"{runtime}\n\n# ---- plan written by `jig fusion-import-script` ----\n"
        f"PLAN = json.loads({data!r})\n\n\n"
        "def run(_context: str):\n    Scanner(PLAN).run()\n"
    )


def write_import_script(out_script: str | Path, out_dir: str | Path, doc_name: str, *, project: str | None = None,
                        previous: str | Path | None = None, budget_s: float = DEFAULT_BUDGET_S,
                        read_properties: bool = False, hidden_pass: bool = False) -> dict:
    """Write the import script. The read pass is read-only: run it (readOnly: true) until it reports
    remaining 0. If it then reports hidden_remaining > 0, write the hidden pass (hidden_pass=True)
    and run that once with readOnly: false: Fusion's STEP export leaves hidden geometry out, so it
    copies each hidden component's bodies into a temporary component, exports that, and ends in a
    deliberate error (JIG_ROLLBACK) that undoes the changes.
    It never saves."""
    if previous is not None and not (Path(previous) / SCAN).is_file():
        raise JigError("previous_not_an_import", "the previous folder holds no fusion/scan.json from an earlier import",
                       path=str(previous))
    plan = import_plan(out_dir, doc_name, project=project, previous=previous, budget_s=budget_s,
                       read_properties=read_properties, hidden_pass=hidden_pass)
    Path(out_script).write_text(script_text(plan), encoding="utf-8")
    if hidden_pass:
        run = ("readOnly: false, once, after the read pass; it ends with a JIG_ROLLBACK error on purpose, which "
               "removes its temporary components; then close the document without saving and reopen it")
    else:
        run = "readOnly: true; repeat until the JIG_IMPORT line says remaining 0; then, if hidden_remaining > 0, the hidden pass"
    return {"ok": True, "script": str(out_script), "out_dir": plan["out_dir"], "document": doc_name,
            "previous": plan["previous"], "budget_s": budget_s, "read_only": not hidden_pass,
            "mode": plan["mode"], "run": run}


def parse_output(text: str, tag: str = "JIG_IMPORT") -> dict:
    """The JSON the import script printed after its tag."""
    from jig.fusion.writer import parse_output as _p

    return _p(text, tag=tag)


# ---------------------------------------------------------------- conversion


def up_axis(up_vector) -> str:
    v = np.asarray(up_vector, float)
    k = int(np.argmax(np.abs(v)))
    if abs(v[k]) < 0.99:
        raise JigError("up_axis_unclear", "the design's top view does not look along a main axis", up_vector=list(map(float, v)))
    return ("+" if v[k] > 0 else "-") + "xyz"[k]


def to_robot_matrix(axis: str) -> np.ndarray:
    m = np.eye(4)
    m[:3, :3] = _TO_ROBOT[axis]
    return m


def is_fusion_import(root: Path) -> bool:
    return (Path(root) / SCAN).is_file()


def read_scan(root: Path) -> dict:
    p = Path(root) / SCAN
    if not p.is_file():
        raise JigError("not_a_fusion_import", "no fusion/scan.json in this folder", path=str(p))
    scan = json.loads(p.read_text(encoding="utf-8"))
    if scan.get("format") != "jig-fusion-scan":
        raise JigError("not_a_fusion_import", "fusion/scan.json is not a Jig Fusion scan", path=str(p))
    return scan


def _unit(v) -> tuple[float, float, float]:
    a = np.asarray(v, float)
    n = float(np.linalg.norm(a))
    if n < 1e-12:
        raise ValueError("zero axis")
    a = a / n
    a[np.abs(a) < 1e-12] = 0.0
    return tuple(float(x) for x in a)


def _limits(lo, hi) -> str:
    if lo is not None and hi is not None:
        return "both"
    if lo is not None:
        return "min_only"
    if hi is not None:
        return "max_only"
    return "none"


def convert(root: str | Path) -> dict:
    """Write manifest.json, structure.json and motion.json (raw stage) from fusion/scan.json."""
    from jig.snapshot import store
    from jig.snapshot.models import (
        Body,
        Component,
        Geometry,
        ImportIssue,
        Joint,
        Manifest,
        Motion,
        Occurrence,
        RigidGroup,
        RotateDof,
        SlideDof,
        SourceCheck,
        SourceDocument,
        Structure,
    )
    from jig.snapshot.partnumbers import parse_part_number

    root = Path(root)
    scan = read_scan(root)
    axis = up_axis(scan["up_vector"])
    C4 = to_robot_matrix(axis)
    C = C4[:3, :3]
    issues: list[ImportIssue] = []
    key_to_id = {c["key"]: c["id"] for c in scan["components"]}
    visible = {o["component"] for o in scan["occurrences"] if o["visible"]}
    hidden = {c["key"] for c in scan["components"] if c["bodies"] and (c["key"] not in visible or any(b["hidden"] for b in c["bodies"]))}
    uses: dict[str, int] = {}
    for o in scan["occurrences"]:
        uses[o["component"]] = uses.get(o["component"], 0) + 1
    occ_comp = {o["id"]: o["component"] for o in scan["occurrences"]}

    for i in scan["issues"]:
        issues.append(ImportIssue(code=i["code"], message=i["message"], component=key_to_id.get(i.get("component")),
                                  occurrence=i.get("occurrence"), joint=i.get("joint")))

    docs = [SourceDocument(key=d["key"], name=d["name"], version=d["version"], saved_at=d["saved_at"],
                           fusion_id=d["fusion_id"], is_root=d["is_root"]) for d in scan["documents"]]

    components = []
    for c in scan["components"]:
        bodies = [Body(name=b["name"], material=b["material"], density_g_per_cm3=b["density_g_per_cm3"], mass_g=b["mass_g"],
                       volume_mm3=b["volume_mm3"], hidden=b["hidden"]) for b in c["bodies"]]
        geometry = source = None
        if c["bodies"]:
            step = f"{store.PARTS_DIR}/{c['id']}.step"
            if not (root / step).is_file():
                if c["key"] in hidden:
                    msg = "hidden in Fusion, so the read pass skipped it; run the hidden pass"
                else:
                    msg = "the import script has not written this part's STEP yet; run it again"
                issues.append(ImportIssue(code="geometry_not_exported", message=msg, component=c["id"]))
            geometry = Geometry(step=step)
            s = c["source"]
            source = SourceCheck(volume_mm3=s["volume_mm3"], bbox_min_mm=tuple(s["bbox_min_mm"]), bbox_max_mm=tuple(s["bbox_max_mm"]),
                                 face_count=s["face_count"], com_mm=tuple(s["com_mm"]), mass_g=s["mass_g"], area_mm2=s["area_mm2"])
        components.append(Component(id=c["id"], name=c["name"], part_number=parse_part_number(c["name"]), document=c["document"],
                                    linked=c["linked"], bodies=bodies, geometry=geometry, source=source,
                                    description=c.get("description"), source_id=c["key"], fingerprint=c.get("fingerprint")))

    occurrences = []
    for o in scan["occurrences"]:
        m = C4 @ np.asarray(o["placement_fusion_mm"], float).reshape(4, 4)
        m[3] = (0.0, 0.0, 0.0, 1.0)
        occurrences.append(Occurrence(id=o["id"], name=o["name"], component=key_to_id[o["component"]], parent=o["parent"],
                                      placement=[float(x) for x in m.reshape(16)], hidden=not o["visible"],
                                      grounded=bool(o["grounded"])))
        if o.get("suppressed"):
            issues.append(ImportIssue(code="occurrence_suppressed", message="suppressed in Fusion; imported anyway", occurrence=o["id"]))
    occ_ids = {o.id for o in occurrences}

    joints = []
    names_used: dict[str, int] = {}
    for j in scan["joints"]:
        name = j["name"]
        if j["type"] == "unknown":
            issues.append(ImportIssue(code="joint_type_unknown", message="Fusion joint type not recognised; not imported", joint=name))
            continue
        sides = [j["occurrence_one"], j["occurrence_two"]]
        if any(s is None or s not in occ_ids for s in sides):
            issues.append(ImportIssue(code="joint_side_not_imported", message=f"joint connects {sides[0]!r} and {sides[1]!r}; one side is the root component or unknown, so it is not imported", joint=name))
            continue
        dofs = []
        for d in j["dofs"]:
            ax = _unit(C @ np.asarray(d["axis"], float))
            if d["kind"] == "rotate":
                origin = tuple(float(x) for x in C @ np.asarray(d["origin_mm"], float))
                dofs.append(RotateDof(name=d["name"], axis=ax, origin_mm=origin, value_deg=d["value_deg"], min_deg=d["min_deg"],
                                      max_deg=d["max_deg"], limits=_limits(d["min_deg"], d["max_deg"])))
            else:
                dofs.append(SlideDof(name=d["name"], axis=ax, value_mm=d["value_mm"], min_mm=d["min_mm"], max_mm=d["max_mm"],
                                     limits=_limits(d["min_mm"], d["max_mm"])))
        n = names_used.get(name, 0) + 1
        names_used[name] = n
        if n > 1:
            name = f"{name} ({n})"
            issues.append(ImportIssue(code="joint_name_repeated", message=f"another joint has the name {j['name']!r}; renamed", joint=name))
        ctx = j.get("context")
        if ctx and uses.get(occ_comp.get(ctx), 1) > 1:
            issues.append(ImportIssue(code="joint_in_shared_subassembly", message=f"defined inside a sub-assembly used {uses[occ_comp[ctx]]} times; in Fusion it moves every copy together, here each copy moves on its own", joint=name))
        if j.get("locked"):
            issues.append(ImportIssue(code="joint_locked", message="locked in Fusion: the saved value is the only one the team modelled", joint=name))
        if j.get("healthy") is False:
            issues.append(ImportIssue(code="joint_unhealthy", message="Fusion reports this joint with an error or warning", joint=name))
        for d in dofs:
            if d.limits != "both":
                issues.append(ImportIssue(code="joint_no_limits", message=f"{d.name}: limits {d.limits}", joint=name))
        joints.append(Joint(name=name, type=j["type"], occurrence_one=sides[0], occurrence_two=sides[1], dofs=dofs,
                            suppressed=j["suppressed"], as_built=j["kind"] == "as_built"))

    groups = []
    gnames: dict[str, int] = {}
    for g in scan["rigid_groups"]:
        n = gnames.get(g["name"], 0) + 1
        gnames[g["name"]] = n
        name = g["name"] if n == 1 else f"{g['name']} ({n})"
        members = [m for m in dict.fromkeys(g["occurrences"]) if m in occ_ids]
        if g.get("suppressed"):
            issues.append(ImportIssue(code="rigid_group_suppressed", message=f"rigid group {name!r} is suppressed; not imported"))
            continue
        groups.append(RigidGroup(name=name, occurrences=members))

    default_material = scan.get("default_material_preference")
    manifest = Manifest(
        robot_name=scan["document"]["name"],
        source_application=SOURCE_APPLICATION,
        documents=docs,
        imported_at=scan["scanned_at"],
        importer=IMPORTER,
        default_material=default_material,
        issues=issues,
        up_axis="+z",
        source_up_axis=axis,
        source_to_robot=[float(x) for x in C4.reshape(16)],
    )
    structure = Structure(components=components, occurrences=occurrences)
    motion = Motion(joints=joints, rigid_groups=groups)
    store.write_json(root / store.MANIFEST, manifest)
    store.write_json(root / store.STRUCTURE, structure)
    store.write_json(root / store.MOTION, motion)
    return {"components": len(components), "occurrences": len(occurrences), "joints": len(joints),
            "rigid_groups": len(groups), "issues": len(issues), "source_up_axis": axis}


def placement_error_mm(a, b) -> float:
    """Largest difference between two placements: translation in mm, rotation as mm at 100 mm."""
    a = np.asarray(a, float).reshape(4, 4)
    b = np.asarray(b, float).reshape(4, 4)
    return float(max(np.abs(a[:3, 3] - b[:3, 3]).max(), 100.0 * np.abs(a[:3, :3] - b[:3, :3]).max()))
