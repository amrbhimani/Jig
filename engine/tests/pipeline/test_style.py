"""Style profile from the robot's geometry, and how a new part differs from it."""

from __future__ import annotations

import json
import shutil

import numpy as np

from jig.pipeline import style


def test_profile_of_the_test_robot(style_profile):
    p = style_profile["profile"]
    assert p["hole_grid"]["pitch_mm"] == 8.0
    assert p["hole_grid"]["support_holes"] > 100
    assert p["fasteners"]["sizes"] == ["M4"]
    assert p["printed_wall"]["min_mm"] > 0
    assert {"PETG", "PLA", "TPU"} <= set(p["materials"]["printed_families"])
    assert p["edges"]["printed_parts_with_fillets"] == 0


def test_grid_comes_from_geometry_not_names(snapshot_dir, tmp_path):
    """Rename every component and occurrence to meaningless names: the pitch is still 8 mm."""
    from jig.snapshot.loader import load

    dst = tmp_path / "anon"
    shutil.copytree(snapshot_dir, dst)
    sp = dst / "structure.json"
    s = json.loads(sp.read_text(encoding="utf-8"))
    for i, c in enumerate(s["components"]):
        c["name"] = f"thing {i}"
        c["part_number"] = None
        c["description"] = None
        for k, b in enumerate(c["bodies"]):
            b["name"] = f"body {k}"
    for o in s["occurrences"]:
        o["name"] = f"thing {o['id']}"
    sp.write_text(json.dumps(s), encoding="utf-8")
    p = style.extract(load(dst))
    assert p["hole_grid"]["pitch_mm"] == 8.0
    assert p["fasteners"]["from_part_names"] == {}
    assert p["fasteners"]["sizes"] == ["M4"]  # from the grid holes' diameter


def test_detect_pitch_from_spacings():
    rng = np.random.default_rng(1)
    holes = [{"center_mm": [8 * i + rng.normal(0, 0.01), 8 * j, 0], "axis": [0, 0, 1]} for i in range(6) for j in range(3)]
    pitch, n = style.detect_pitch(style.nn_spacings(holes, (0, 0, 1)))
    assert abs(pitch - 8.0) < 0.05 and n == len(holes)


def test_compare_lists_differences_with_numbers(snap, style_profile):
    import build123d as bd

    rail = "Chassis:1+1120-0015-0384 U-Channel (15 Hole, 384mm):1"
    plate = bd.Box(30, 30, 1.5, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    plate -= bd.Pos(8.5, 0, 0) * bd.Cylinder(2.2, 10)
    plate -= bd.Pos(-8, 0, 0) * bd.Cylinder(1.7, 10)
    plate = bd.fillet(plate.edges().filter_by(bd.Axis.Z), 2)
    P = np.eye(4)
    P[:3, 3] = (144, 0, 72)
    cmp = style.compare(style_profile["profile"], plate, name="Plate", material="PLA", placement=P.ravel().tolist(),
                        attach_to=rail, snap=snap)
    items = {d["item"] for d in cmp["differences"]}
    assert {"hole_grid", "fasteners", "wall", "fillets"} <= items
    off = next(d for d in cmp["differences"] if d["item"] == "hole_grid" and "off_grid_mm" in d)
    assert abs(off["off_grid_mm"] - 0.5) < 1e-3
    assert all(d["text"] for d in cmp["differences"])
