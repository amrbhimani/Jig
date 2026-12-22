"""Snapshot format 1.1: conservative part boxes, team.json (named poses, parts that differ from
the real robot), the kinematic roots and joint tree as public API, a `fix` on every error, and
1.0 snapshots still loading."""

from __future__ import annotations

import ast
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from jig.cli import main
from jig.core import JigError
from jig.snapshot import geometry as geo
from jig.snapshot import store, team
from jig.snapshot.kinematics import joint_delta
from jig.snapshot.loader import load
from jig.snapshot.models import FORMAT_VERSION, NamedPose, Team

SRC = Path(__file__).resolve().parents[2] / "src" / "jig" / "snapshot"
LIFT = "Lift:1+Lift Carriage:1"


@pytest.fixture()
def copy(clean_dir, tmp_path):
    root = tmp_path / "snapshot"
    shutil.copytree(clean_dir / "snapshot", root)
    return root


def _as_1_0(root: Path) -> None:
    """Make a 1.1 snapshot look as a 1.0 import wrote it."""
    (root / store.TEAM).unlink(missing_ok=True)
    m = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    m["format_version"] = "1.0"
    (root / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    s = json.loads((root / "structure.json").read_text(encoding="utf-8"))
    for c in s["components"]:
        if c.get("geometry"):
            c["geometry"].pop("box_min_mm", None)
            c["geometry"].pop("box_max_mm", None)
    (root / "structure.json").write_text(json.dumps(s), encoding="utf-8")


def test_new_snapshots_are_1_1_with_exact_boxes(clean_dir):
    snap = load(clean_dir / "snapshot")
    assert snap.manifest.format_version == FORMAT_VERSION == "1.1"
    assert snap.box_sources["mesh_grown"] == 0 and snap.box_sources["exact"] > 0


def test_boxes_contain_the_parts(clean_dir):
    """Every part's box holds its exact shape (round wheels included, where a coarse mesh's box
    would cut the rim), so a broad phase on boxes never drops a pair."""
    snap = load(clean_dir / "snapshot")
    worst = 0.0
    for cid, c in snap.components.items():
        if c.geometry is None or c.geometry.mesh is None:
            continue
        lo, hi = snap.local_box(cid)
        blo, bhi = geo.bbox(snap.local_shape(cid))
        assert np.all(lo <= np.asarray(blo) + 1e-9) and np.all(hi >= np.asarray(bhi) - 1e-9), cid
        worst = max(worst, float(np.max(np.asarray(blo) - lo)), float(np.max(hi - np.asarray(bhi))))
    assert worst < 1e-5  # exact, not padded by millimetres


def test_a_1_0_snapshot_still_loads_with_safe_boxes(copy, clean_dir):
    _as_1_0(copy)
    old = load(copy)
    new = load(clean_dir / "snapshot")
    assert old.manifest.format_version == "1.0"
    assert old.poses == {} and old.differs == {} and old.starting_pose() is None
    assert old.box_sources["exact"] == 0 and old.box_sources["mesh_grown"] > 0
    pad = old.mesh_pad_mm
    assert pad == old.manifest.mesh_tolerance_mm > 0
    for cid in new.components:
        if new.components[cid].geometry is None or new.components[cid].geometry.mesh is None:
            continue
        lo0, hi0 = old.local_box(cid)
        lo1, hi1 = new.local_box(cid)
        assert np.all(lo0 <= lo1 + 1e-6) and np.all(hi0 >= hi1 - 1e-6), cid  # the mesh box grown still holds the part


def test_named_poses_and_differs(copy):
    snap = load(copy)
    assert snap.starting_pose().name == "Starting"
    assert snap.named_pose("Lift up") == {"Lift": 300.0}
    with pytest.raises(JigError) as e:
        snap.named_pose("Nope")
    assert e.value.code == "unknown_pose" and "fix" in e.value.data

    team.set_pose(copy, "Half lift", {"Lift": 150}, kind="deployed", description="halfway")
    with pytest.raises(JigError) as e:
        team.set_pose(copy, "Too high", {"Lift": 9000})
    assert e.value.code == "joint_value_out_of_limits" and "fix" in e.value.data
    with pytest.raises(JigError) as e:
        team.set_pose(copy, "Second start", {"Lift": 0}, kind="starting")
    assert e.value.code == "starting_pose_exists"
    team.set_differs(copy, LIFT, "real carriage is 2 mm thicker", noted_by="team", noted_at="2026-12-01")
    with pytest.raises(JigError) as e:
        team.set_differs(copy, "No Such:1", "x")
    assert e.value.code == "unknown_occurrence"

    snap = load(copy)
    assert snap.poses["Half lift"].kind == "deployed"
    assert snap.differs[LIFT].reason == "real carriage is 2 mm thicker"
    team.remove_pose(copy, "Half lift")
    team.clear_differs(copy, LIFT)
    snap = load(copy)
    assert "Half lift" not in snap.poses and snap.differs == {}


def test_team_file_rules():
    with pytest.raises(ValueError):
        Team(poses=[NamedPose(name="A", kind="starting", values={}), NamedPose(name="B", kind="starting", values={})])
    with pytest.raises(ValueError):
        Team(poses=[NamedPose(name="A", values={}), NamedPose(name="A", values={})])


def _run(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def test_cli_poses_differs_tree(copy, capsys):
    d = str(copy)
    code, r = _run(capsys, "snapshot", "poses", d, "set", "Half lift", "Lift=150", "--kind", "deployed")
    assert code == 0 and r["ok"]
    code, r = _run(capsys, "snapshot", "poses", d)
    assert code == 0 and "Half lift" in [p["name"] for p in r["poses"]]
    code, r = _run(capsys, "snapshot", "pose", d, "--name", "Half lift")
    assert code == 0
    assert next(c for c in r["changed"] if c["occurrence"] == LIFT)["placement"][11] == pytest.approx(150.0)
    code, r = _run(capsys, "snapshot", "differs", d, LIFT, "--reason", "printed in PLA, not aluminium")
    assert code == 0 and r["ok"]
    code, r = _run(capsys, "snapshot", "differs", d)
    assert [x["occurrence"] for x in r["differs"]] == [LIFT]
    code, r = _run(capsys, "snapshot", "tree", d)
    assert code == 0 and r["roots"] and r["tree"]


@pytest.mark.parametrize("pose", [{}, {"Lift": 120, "Turret": 75, "Intake Pivot": 90}])
def test_roots_and_tree_give_the_placements(clean_dir, pose):
    """Composing the public joint tree from the roots reproduces snap.placements(pose), so a
    viewer can animate from it without its own kinematics."""
    snap = load(clean_dir / "snapshot")
    roots = snap.kinematic_roots()
    assert roots and roots[0]["grounded"]
    g = snap.graph
    T = {r["link"]: np.eye(4) for r in roots}
    for e in snap.joint_tree():
        assert e.parent in T  # breadth-first: a parent comes before its children
        v = pose.get(e.joint)
        d = np.eye(4) if v is None else joint_delta(g.joints[e.joint], v)
        T[e.child] = T[e.parent] @ (np.linalg.inv(d) if e.inverse else d)
    got = dict(zip(snap.occurrences, snap.placements(pose), strict=True))
    for o in snap.occurrences:
        k = g.link_index(o)
        want = T.get(k, np.eye(4)) @ snap.placement(o, None)
        assert np.allclose(got[o], want, atol=1e-9), o


def _raises_without_fix(path: Path) -> list[str]:
    bad = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "JigError"
                and not any(k.arg == "fix" for k in node.keywords)):
            bad.append(f"{path.name}:{node.lineno}")
    return bad


def test_every_snapshot_error_has_a_fix():
    bad = [b for f in ("loader.py", "overlay.py", "kinematics.py", "store.py", "team.py") for b in _raises_without_fix(SRC / f)]
    assert bad == []


def test_a_folder_that_is_not_a_snapshot(clean_dir, tmp_path):
    with pytest.raises(JigError) as e:
        load(tmp_path)
    assert e.value.code == "not_a_snapshot" and "fix" in e.value.data
    with pytest.raises(JigError) as e:
        load(clean_dir)  # the robot folder, which holds the snapshot one level down
    assert e.value.code == "not_a_snapshot" and "snapshot" in e.value.data["fix"]


@pytest.mark.parametrize("name, at", [("structure.json", ("components", 0, "geometry")), ("structure.json", ("occurrences", 0)), ("motion.json", ()), ("manifest.json", ())])
def test_a_snapshot_with_a_field_this_version_does_not_know_says_so(copy, name, at):
    """A later version adds a field: the error says that the snapshot is newer, names the field, and what to do."""
    data = json.loads((copy / name).read_text(encoding="utf-8"))
    d = data
    for k in at:
        d = d[k]
    d["added_later"] = 3
    (copy / name).write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(JigError) as e:
        load(copy)
    assert e.value.code == "snapshot_newer" and "newer Jig" in e.value.message and "added_later" in e.value.message
    assert e.value.data["fields"] == ["added_later"] and "update Jig" in e.value.data["fix"]


def test_an_unknown_field_in_the_hand_written_team_file_is_not_a_newer_version(copy):
    path = copy / store.TEAM
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    path.write_text(json.dumps({**data, "naemd_poses": []}), encoding="utf-8")
    with pytest.raises(JigError) as e:
        store.read_team(copy)
    assert e.value.code == "snapshot_invalid" and e.value.data["where"] == "naemd_poses"
