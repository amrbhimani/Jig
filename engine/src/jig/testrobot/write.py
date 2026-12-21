"""Write a robot definition as a Jig snapshot (plus its ground truth and definition files).

Output layout for ``make_snapshot(out)``:

    out/snapshot/            the snapshot (manifest.json, structure.json, ... see snapshot/FORMAT.md)
    out/ground-truth.json    the planted faults with exact numbers (scoring only: never give it to the audit)
    out/robot-definition.json  the neutral definition the snapshot was made from
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from jig.core import JigError
from jig.snapshot import store
from jig.snapshot.models import (
    Body,
    Component,
    Geometry,
    Manifest,
    Motion,
    Note,
    Notes,
    Occurrence,
    SourceCheck,
    Structure,
)
from jig.snapshot.partnumbers import parse_part_number
from jig.testrobot.definition import GroundTruth, RobotDef

IMPORTER = "jig.testrobot 0.1"


def build_parts(robot: RobotDef, only: set[str] | None = None) -> dict:
    """Build every part with bodies: {part id: TopoDS compound of its bodies in order}."""
    from jig.snapshot import geometry as geo
    from jig.testrobot.recipes import build

    shapes = {}
    for p in robot.parts:
        if not p.bodies or (only is not None and p.id not in only):
            continue
        solids = []
        for b in p.bodies:
            s = geo.unwrap(build(b.solid))
            found = geo.solids(s)
            if len(found) != 1:
                raise JigError("recipe_not_one_solid", f"part {p.id} body {b.name} built {len(found)} solids", part=p.id, body=b.name)
            solids.append(found[0])
        shapes[p.id] = geo.make_compound(solids)
    return shapes


def write_robot(robot: RobotDef, root: Path, *, imported_at: str, shapes: dict | None = None) -> dict:
    """Write the snapshot folder (raw stage, then prepared). Returns prepare()'s summary."""
    from jig.snapshot import geometry as geo
    from jig.snapshot.prepare import prepare

    root = Path(root)
    if root.exists():
        known = {store.MANIFEST, store.STRUCTURE, store.MOTION, store.NOTES, store.TEAM, store.NOTES_DIR, store.PARTS_DIR, store.CACHE_DIR, store.MESH_DIR}
        if any(p.name not in known for p in root.iterdir()):
            raise JigError("output_not_empty", "output folder holds files that are not part of a snapshot; refusing to delete them", path=str(root))
        shutil.rmtree(root)
    (root / store.PARTS_DIR).mkdir(parents=True)
    (root / store.NOTES_DIR).mkdir()
    shapes = dict(shapes) if shapes else build_parts(robot)
    components = []
    for p in robot.parts:
        bodies = []
        densities = []
        for b in p.bodies:
            mat = robot.material(b.material)
            densities.append(mat.density_g_per_cm3)
            bodies.append(Body(name=b.name, material=b.material, density_g_per_cm3=mat.density_g_per_cm3, hidden=b.hidden))
        geometry = None
        source = None
        if p.bodies:
            shape = shapes[p.id]
            m = geo.measure(shape, densities)
            for body, vol, dens in zip(bodies, m["body_volumes_mm3"], densities):
                body.volume_mm3 = vol
                body.mass_g = vol * dens / 1000.0
            source = SourceCheck(
                volume_mm3=m["volume_mm3"],
                bbox_min_mm=m["bbox_min_mm"],
                bbox_max_mm=m["bbox_max_mm"],
                face_count=m["face_count"],
                com_mm=m["com_mm"],
                mass_g=m["mass_g"],
                area_mm2=geo.area(shape),
            )
            rel = f"{store.PARTS_DIR}/{p.id}.step"
            geo.write_step(shape, root / rel)
            geometry = Geometry(step=rel)
        components.append(
            Component(
                id=p.id,
                name=p.name,
                part_number=parse_part_number(p.name),
                document=p.document,
                linked=p.linked,
                bodies=bodies,
                geometry=geometry,
                source=source,
                description=p.description,
            )
        )
    structure = Structure(
        components=components,
        occurrences=[
            Occurrence(id=o.id, name=o.name, component=o.part, parent=o.parent, placement=o.placement, hidden=o.hidden, grounded=o.grounded, tags=o.tags)
            for o in robot.occurrences
        ],
    )
    motion = Motion(joints=[j.model_copy(deep=True) for j in robot.joints], rigid_groups=robot.rigid_groups)
    notes = Notes(
        notes=[
            Note(id=n.id, file=f"{store.NOTES_DIR}/{n.file}", title=n.title, author=n.author, written_at=n.written_at, claims=n.claims)
            for n in robot.notes
        ]
    )
    for n in robot.notes:
        (root / store.NOTES_DIR / n.file).write_text(n.text, encoding="utf-8")
    manifest = Manifest(
        robot_name=robot.name,
        source_application="jig.testrobot",
        documents=robot.documents,
        imported_at=imported_at,
        importer=IMPORTER,
        default_material=robot.default_material,
    )
    store.write_json(root / store.MANIFEST, manifest)
    store.write_json(root / store.STRUCTURE, structure)
    store.write_json(root / store.MOTION, motion)
    store.write_json(root / store.NOTES, notes)
    if robot.poses:
        from jig.snapshot.models import Team

        store.write_json(root / store.TEAM, Team(poses=robot.poses))
    return prepare(root, shapes=shapes)


def make_snapshot(out: str | Path, *, faults: set[str] | None = None, scale: int | None = None, unique: int = 150,
                  revision: int | None = None, dense: int | None = None) -> dict:
    """Generate the test robot into out/ (snapshot, ground truth, definition). faults=None plants all.
    revision: the robot's geometry revision (default robot.REVISION; 1 is the robot built in the
    sandbox Fusion). dense: add dense modules (scale.add_dense) to reach about this many
    occurrences."""
    from jig.testrobot.robot import FAULTS, IMPORTED_AT, REVISION, make_robot
    from jig.testrobot.scale import add_dense, add_filler

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    chosen = set(FAULTS) if faults is None else set(faults)
    robot, truth, _ = make_robot(chosen, revision=REVISION if revision is None else revision)
    if scale:
        robot, filler = add_filler(robot, target_occurrences=scale, target_unique=unique)
        truth = truth.model_copy(update={"notes": [*truth.notes, f"Scale variant: {filler['occurrences']} filler occurrences of {filler['unique']} filler parts tagged 'reference', beside the robot."]})
    if dense:
        robot, added = add_dense(robot, target_occurrences=dense)
        truth = truth.model_copy(update={"notes": [*truth.notes, f"Dense variant: {added['modules']} modules, {added['occurrences']} occurrences of plates, channels, fasteners, threaded screws and freeform tyres beside the robot, not tagged; the audit checks them (not scored)."]})
    summary = write_robot(robot, out / "snapshot", imported_at=IMPORTED_AT)
    _write(out / "ground-truth.json", truth)
    _write(out / "robot-definition.json", robot)
    return {
        "snapshot": str(out / "snapshot"),
        "ground_truth": str(out / "ground-truth.json"),
        "definition": str(out / "robot-definition.json"),
        "variant": truth.variant,
        "revision": truth.revision,
        "faults": truth.faults_enabled,
        "occurrences": len(robot.occurrences),
        "unique_parts": sum(1 for p in robot.parts if p.bodies),
        **{k: v for k, v in summary.items() if k != "components"},
    }


def _write(path: Path, model: RobotDef | GroundTruth) -> None:
    path.write_text(json.dumps(model.model_dump(mode="json"), indent=1) + "\n", encoding="utf-8")
