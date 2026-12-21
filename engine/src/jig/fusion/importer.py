"""Robot import from Fusion (spec 6.1): the read-only import script, and the conversion of what it
writes (fusion/scan.json + parts/*.step) into a raw Jig snapshot that `jig snapshot prepare` makes
ready.

The script never embeds hub or project names; it asserts the active document name it is given.
"""

from __future__ import annotations

import json
import shutil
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


def import_plan(out_dir: str | Path, doc_name: str, *, project: str | None = None, folder: str | None = None,
                previous: str | Path | None = None, budget_s: float = DEFAULT_BUDGET_S, read_properties: bool = False,
                hidden_pass: bool = False, hidden_parts: str = "mesh", mesh_deviation_mm: float = 0.02,
                config_paths: dict | None = None) -> dict:
    if hidden_parts not in ("mesh", "skip"):
        raise JigError("bad_option", "hidden_parts must be mesh or skip", hidden_parts=hidden_parts)
    return {
        "mode": "hidden" if hidden_pass else "read",
        "hidden_parts": hidden_parts,
        "mesh_deviation_mm": float(mesh_deviation_mm),
        "read_properties": read_properties,
        "out_dir": str(Path(out_dir).resolve()),
        "doc_name": doc_name,
        "project": project,
        "folder": folder.strip("/") if folder else None,
        "previous": str(Path(previous).resolve()) if previous else None,
        "budget_s": float(budget_s),
        **(config_paths or {}),  # hidden pass: jig-team.json / jig-local.json, read again in Fusion
    }


def script_text(plan: dict) -> str:
    from jig.fusion.writer import guard_text

    runtime = RUNTIME.read_text(encoding="utf-8") + guard_text()  # the hidden pass uses its document rules
    data = json.dumps(plan, separators=(",", ":"))
    return (
        f"{runtime}\n\n# ---- plan written by `jig fusion-import-script` ----\n"
        f"PLAN = json.loads({data!r})\n\n\n"
        "def run(_context: str):\n    Scanner(PLAN).run()\n"
    )


def write_import_script(out_script: str | Path, out_dir: str | Path, doc_name: str, *, project: str | None = None,
                        folder: str | None = None, previous: str | Path | None = None, budget_s: float = DEFAULT_BUDGET_S,
                        read_properties: bool = False, hidden_pass: bool = False, hidden_parts: str = "mesh",
                        mesh_deviation_mm: float = 0.02, team_config=None, local_config=None) -> dict:
    """Write the import script. The read pass is read-only: run it (readOnly: true) until it reports
    remaining 0. Hidden parts, which Fusion's STEP export leaves out, are written as triangle meshes
    (hidden_parts="mesh", the default; "skip" leaves them out and reports them).

    hidden_pass=True writes the old exact pass for hidden parts, for the sandbox or a copy only, never
    a team's own document: run once with readOnly: false; it copies each hidden component's bodies
    into a temporary component, exports it as STEP and ends in a deliberate error (JIG_ROLLBACK) that
    undoes the changes, and closes the document without saving (so no modified document is left
    open for Fusion's autosave). It refuses to start while any open document has unsaved changes.

    The hidden pass changes the document (unhides, then rolls back), so it runs only on a document
    inside the Jig work folder: the sandbox (jig-local.json) or the robot copy and work folder
    (jig-team.json), never on a team's own document, whoever opened it. The script reads those files
    again in Fusion and refuses any other document, leaving it open and untouched. On a team's own
    document only the read pass is allowed (hidden parts as meshes)."""
    if previous is not None and not (Path(previous) / SCAN).is_file():
        raise JigError("previous_not_an_import", "the previous folder holds no fusion/scan.json from an earlier import",
                       path=str(previous))
    config_paths = None
    if hidden_pass:
        from jig.fusion import config
        from jig.fusion import target as tg

        t = config.load(team_config, local_config)
        if folder:
            config.call(tg.check_document, t.data, tg.split_path(folder.strip("/"), "--folder"), doc_name)
        config_paths = t.plan_fields()
    plan = import_plan(out_dir, doc_name, project=project, folder=folder, previous=previous, budget_s=budget_s,
                       read_properties=read_properties, hidden_pass=hidden_pass, hidden_parts=hidden_parts,
                       mesh_deviation_mm=mesh_deviation_mm, config_paths=config_paths)
    Path(out_script).write_text(script_text(plan), encoding="utf-8")
    if hidden_pass:
        run = ("only on a document in the Jig work folder (the sandbox or the robot copy), never a team's own document: readOnly: false, once, after the read pass; it ends "
               "with a JIG_ROLLBACK error on purpose, which removes its temporary components, and closes the "
               "document without saving; reopen it to carry on")
    else:
        run = "readOnly: true; repeat until the JIG_IMPORT line says remaining 0"
    return {"ok": True, "script": str(out_script), "out_dir": plan["out_dir"], "document": doc_name,
            "previous": plan["previous"], "budget_s": budget_s, "read_only": not hidden_pass,
            "mode": plan["mode"], "hidden_parts": hidden_parts, "run": run}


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
    ids = [c["id"] for c in scan["components"]]
    if len(set(ids)) != len(ids):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        raise JigError("duplicate_component_ids", "the scan gave two components the same id, so their files collide; "
                       "scan again with the current import script", ids=dup[:10])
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
                       volume_mm3=b["volume_mm3"], com_mm=tuple(b["com_mm"]) if b.get("com_mm") else None, hidden=b["hidden"])
                  for b in c["bodies"]]
        failed = [b["name"] for b in c["bodies"] if b.get("physical_properties_failed")]
        if failed:
            issues.append(ImportIssue(code="source_mass_missing", component=c["id"], message=(
                f"Fusion's physical properties give volume and mass 0 for {', '.join(failed)}, so Fusion's own mass "
                "totals leave it out; volume and mass here are from the body's geometry and material, and its "
                "centre of mass is taken as its box centre")))
        geometry = source = None
        if c["bodies"]:
            step = f"{store.PARTS_DIR}/{c['id']}.step"
            stls = [f"{store.PARTS_DIR}/{c['id']}.b{i}.stl" for i in range(len(c["bodies"]))]
            if (root / step).is_file() or not all((root / f).is_file() for f in stls):
                if not (root / step).is_file():
                    if c["key"] in hidden:
                        msg = "hidden in Fusion and not exported yet (the read pass writes hidden parts as meshes unless told to skip them)"
                    else:
                        msg = "the import script has not written this part's STEP yet; run it again"
                    issues.append(ImportIssue(code="geometry_not_exported", message=msg, component=c["id"]))
                geometry = Geometry(step=step)
            else:
                dev = plan_deviation(root)
                geometry = Geometry(stl=stls, mesh_only=True, mesh_deviation_mm=dev)
                issues.append(ImportIssue(code="geometry_mesh_only", component=c["id"], message=(
                    "hidden in Fusion, whose STEP export leaves hidden parts out, so it came across as a triangle mesh "
                    f"within {dev} mm of the true surface: no exact faces, holes or curvature; checks on it are approximate")))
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
    team_from = carry_team_file(root)
    return {"components": len(components), "occurrences": len(occurrences), "joints": len(joints),
            "rigid_groups": len(groups), "issues": len(issues), "source_up_axis": axis,
            "team_file_from": team_from}


def carry_team_file(root: Path) -> str | None:
    """A re-import keeps what the team said: copy team.json (named poses, parts that differ from the
    real robot) from the previous import named in fusion/plan.json, unless this folder has one.
    Returns the folder it came from, or None."""
    from jig.snapshot import store

    if (root / store.TEAM).is_file():
        return None
    plan_path = root / "fusion" / "plan.json"
    if not plan_path.is_file():
        return None
    try:
        previous = json.loads(plan_path.read_text(encoding="utf-8")).get("previous")
    except ValueError:
        return None
    if not previous or not (Path(previous) / store.TEAM).is_file():
        return None
    shutil.copy2(Path(previous) / store.TEAM, root / store.TEAM)
    return str(previous)


def placement_error_mm(a, b) -> float:
    """Largest difference between two placements: translation in mm, rotation as mm at 100 mm."""
    a = np.asarray(a, float).reshape(4, 4)
    b = np.asarray(b, float).reshape(4, 4)
    return float(max(np.abs(a[:3, 3] - b[:3, 3]).max(), 100.0 * np.abs(a[:3, :3] - b[:3, :3]).max()))


# ---------------------------------------------------------------- candidate list

LIST_RUNTIME = Path(__file__).with_name("list_runtime.py")


def write_candidates_script(out_script: str | Path, out_file: str | Path, *, local_config: str | Path | None = None,
                            team_config: str | Path | None = None, budget_s: float = DEFAULT_BUDGET_S) -> dict:
    """Write the read-only script that lists the team project's documents into out_file, opening
    nothing. With a local config (developer machine) it reads the team hub and returns to the
    sandbox hub; with only a team config (team machine) it reads the project jig-team.json names on
    the active hub. Names are read from the config at run time, never written into the script."""
    if local_config is None and team_config is None:
        raise JigError("no_config", "neither jig-local.json nor jig-team.json was found in this folder or any parent",
                       fix="run from the team's repository, or pass --team-config or --local-config")
    plan = {"local_config": str(Path(local_config).resolve()) if local_config else None,
            "team_config": str(Path(team_config).resolve()) if team_config else None,
            "out": str(Path(out_file).resolve()), "budget_s": float(budget_s)}
    text = (f"# jig: no-active-document\n{LIST_RUNTIME.read_text(encoding='utf-8')}"
            "\n\n# ---- plan written by `jig fusion-candidates-script` ----\n"
            f"PLAN = json.loads({json.dumps(plan, separators=(',', ':'))!r})\n\n\n"
            "def run(_context: str):\n    run_listing(PLAN)\n")
    Path(out_script).write_text(text, encoding="utf-8")
    decided = plan["local_config"] or plan["team_config"]
    return {"ok": True, "script": str(out_script), "out": plan["out"], "read_only": True,
            "machine": "developer" if local_config else "team", "config": decided,
            "run": "readOnly: true, once; prints JIG_CANDIDATES with counts only"}


# ---------------------------------------------------------------- re-import report


def plan_deviation(root: Path) -> float | None:
    """The mesh deviation the import ran with, from fusion/plan.json if the script left one."""
    p = Path(root) / "fusion" / "plan.json"
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8")).get("mesh_deviation_mm")
    return None


def _match_documents(a_docs: list[dict], b_docs: list[dict]) -> tuple[dict[str, dict], str]:
    """{current document key: previous document} and how they were matched. Documents are matched
    by their Fusion data-file id (fusion_id), which survives a rename; by name only when a scan
    carries no ids (scans recorded before ids were kept)."""
    if all(d.get("fusion_id") for d in a_docs + b_docs):
        by = {d["fusion_id"]: d for d in a_docs}
        return {d["key"]: by[d["fusion_id"]] for d in b_docs if d["fusion_id"] in by}, "fusion_id"
    by = {d["name"]: d for d in a_docs}
    return {d["key"]: by[d["name"]] for d in b_docs if d["name"] in by}, "name"


def _local_key(key: str) -> str:
    """A component key without its document part ('urn:...#component-01' -> 'component-01'):
    scans before components were keyed by document hold the bare id."""
    return key.rpartition("#")[2]


def _match_components(a: dict, b: dict, doc_map: dict[str, dict]) -> dict[str, dict]:
    """{current component key: previous component}: by key; then, for the rest, by the matched
    document and the component's own id (keys recorded in another form); then by the matched
    document and name when that is unique on both sides."""
    ca = {c["key"]: c for c in a["components"]}
    out = {c["key"]: ca[c["key"]] for c in b["components"] if c["key"] in ca}
    taken = {c["key"] for c in out.values()}
    a_doc_key = {k: d["key"] for k, d in doc_map.items()}
    rest_b = [c for c in b["components"] if c["key"] not in out]
    for how in ("local", "name"):
        idx: dict[tuple, list[dict]] = {}
        for c in a["components"]:
            if c["key"] not in taken:
                idx.setdefault((c["document"], _local_key(c["key"]) if how == "local" else c["name"]), []).append(c)
        b_count: dict[tuple, int] = {}
        keys = {}
        for c in rest_b:
            dk = a_doc_key.get(c["document"])
            if dk is not None:
                keys[c["key"]] = (dk, _local_key(c["key"]) if how == "local" else c["name"])
                b_count[keys[c["key"]]] = b_count.get(keys[c["key"]], 0) + 1
        still = []
        for c in rest_b:
            k = keys.get(c["key"])
            hits = idx.get(k, []) if k is not None else []
            if len(hits) == 1 and b_count[k] == 1:
                out[c["key"]] = hits[0]
                taken.add(hits[0]["key"])
            else:
                still.append(c)
        rest_b = still
    return out


def _occurrence_paths(scan: dict, canon) -> dict[tuple, str]:
    """{path: occurrence id}, a path being each level's (component, instance) from the top, with
    components given by canon(component key). Occurrence ids are built from names, which carry a
    linked document's name, so a renamed document changes ids that this path keeps."""
    occ = {o["id"]: o for o in scan["occurrences"]}
    memo: dict[str, tuple] = {}

    def path(oid):
        if oid not in memo:
            o = occ[oid]
            inst = o["name"].rpartition(":")[2] if ":" in o["name"] else o["name"]
            if "~" in o["id"].rpartition("+")[2]:
                inst += "~" + o["id"].rpartition("~")[2]
            memo[oid] = (path(o["parent"]) if o.get("parent") in occ else ()) + ((canon(o["component"]), inst),)
        return memo[oid]

    return {path(oid): oid for oid in occ}


def changes(previous: str | Path, current: str | Path) -> dict:
    """What a re-import found changed since the previous import: documents whose version moved
    or that were renamed, parts whose numbers (fingerprint) changed, parts added, removed or
    renamed, and which STEP files were fetched from Fusion again versus copied from the previous
    import. Documents are matched by their Fusion id, so a renamed document is a rename, and the
    parts and occurrences inside it are the same ones."""
    a, b = read_scan(Path(previous)), read_scan(Path(current))
    doc_map, matched_by = _match_documents(a["documents"], b["documents"])
    docs = []
    for d in b["documents"]:
        old = doc_map.get(d["key"])
        if old is None:
            docs.append({"document": d["name"], "change": "new", "version": d["version"]})
            continue
        if old["name"] != d["name"]:
            docs.append({"document": d["name"], "change": "renamed", "from_name": old["name"], "to_name": d["name"],
                         **({"from": old["version"], "to": d["version"]} if old["version"] != d["version"] else {})})
        elif old["version"] != d["version"]:
            docs.append({"document": d["name"], "change": "version", "from": old["version"], "to": d["version"]})
    kept = {id(d) for d in doc_map.values()}
    docs += [{"document": d["name"], "change": "removed", "version": d["version"]} for d in a["documents"] if id(d) not in kept]
    cmap = _match_components(a, b, doc_map)
    matched_a = {c["key"] for c in cmap.values()}
    changed = [c["id"] for c in b["components"] if c["key"] in cmap and c["bodies"] and cmap[c["key"]]["fingerprint"] != c["fingerprint"]]
    added = [c["id"] for c in b["components"] if c["key"] not in cmap]
    removed = [c["id"] for c in a["components"] if c["key"] not in matched_a]
    renamed = [{"from": cmap[c["key"]]["id"], "to": c["id"]} for c in b["components"]
               if c["key"] in cmap and cmap[c["key"]]["id"] != c["id"]]
    pa = _occurrence_paths(a, lambda k: k)
    pb = _occurrence_paths(b, lambda k: cmap[k]["key"] if k in cmap else "new:" + k)
    occ_renamed = sorted(({"from": pa[p], "to": pb[p]} for p in pb if p in pa and pa[p] != pb[p]), key=lambda r: r["to"])
    state_path = Path(current) / "fusion" / "export-state.json"
    log = Path(current) / "fusion" / "progress.log"
    fetched = []
    if log.is_file():
        fetched = [line.split("export ", 1)[1].strip() for line in log.read_text(encoding="utf-8").splitlines() if " export " in line]
    with_bodies = [c["id"] for c in b["components"] if c["bodies"]]
    exported = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
    return {"ok": True, "documents_matched_by": matched_by, "documents_changed": docs,
            "parts_changed": changed, "parts_added": added, "parts_removed": removed, "parts_renamed": renamed,
            "occurrences_added": sorted(pb[p] for p in pb if p not in pa),
            "occurrences_removed": sorted(pa[p] for p in pa if p not in pb),
            "occurrences_renamed": occ_renamed,
            "steps_fetched": fetched, "steps_reused": [i for i in with_bodies if i in exported and i not in fetched],
            "steps_missing": [i for i in with_bodies if i not in exported]}
