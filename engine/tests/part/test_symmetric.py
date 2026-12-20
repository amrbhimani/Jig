"""A symmetric extrude or cut is one tool solid spanning both sides of the sketch plane, so no
face of the part is split at that plane (Fusion makes one face there, and the export compares
face counts)."""

import json
from pathlib import Path

import pytest

from jig.part import build, load_part

REPO = Path(__file__).parents[3]
COUNTS = Path(__file__).with_name("face_counts.json")

BLOCK = """
jig_part: 0
name: Block
features:
  - sketch: Block profile
    plane: XY
    entities:
      - rect: {center: [0, 0], size: [30, 20]}
  - extrude: Block
    sketch: Block profile
    distance: 12
  - sketch: Cutter
    plane: XZ
    entities:
      - circle: {center: [0, 6], d: 6}
  - cut: Bore
    sketch: Cutter
    direction: symmetric
"""


def _faces(text: str) -> tuple[int, int]:
    """(faces, cylindrical faces) of the built part."""
    from jig.part import selectors as sel

    s = build(load_part(text)).shape()
    return len(s.faces()), sum(1 for f in s.faces() if sel.face_type(f) == "cylindrical")


def test_two_tab_clamp_has_the_face_count_fusion_has():
    """The format trial's clamp: the Saddle is a symmetric through-all cut of a circle; its
    cylinder is one face, as in Fusion (14 faces; the halves left 15)."""
    r = build(REPO / "bench" / "format-trial" / "key" / "ref" / "10-two-tab-clamp.yaml")
    s = r.shape()
    assert len(s.faces()) == 14
    assert s.volume == pytest.approx(7892.959, abs=1e-3)


@pytest.mark.parametrize("extent", ["through_all: true", "distance: 30", "distance: 20"])
def test_a_symmetric_cut_leaves_one_cylinder(extent):
    """Through all, and by a distance at or past the block's depth: six block faces and one bore."""
    assert _faces(BLOCK + f"    {extent}\n") == (7, 1)


def test_a_symmetric_extrude_of_arcs_has_no_seam():
    """A slot extruded both ways: two ends, two flat sides and two half-cylinders."""
    text = """
jig_part: 0
name: Slot bar
features:
  - sketch: Slot
    plane: XY
    entities:
      - slot: {from: [0, 0], to: [20, 0], width: 8}
  - extrude: Bar
    sketch: Slot
    distance: 10
    direction: symmetric
"""
    s = build(load_part(text)).shape()
    assert len(s.faces()) == 6
    lo, hi = s.bounding_box().min.Z, s.bounding_box().max.Z
    assert (lo, hi) == pytest.approx((-5, 5))


def test_symmetric_extrude_groups_name_both_ends():
    """The ends of a symmetric extrude are still its start (below the plane) and end (above)."""
    text = BLOCK.replace("plane: XZ", "plane: XY").replace("center: [0, 6]", "center: [0, 0]") + "    distance: 4\n"
    r = build(load_part(text))
    g = r.state.groups["Bore"]
    assert len(g["start"]) == len(g["end"]) == 1 and len(g["sides"]) == 1


def test_no_parts_face_count_changes_unnoticed():
    """Every part of the export suite (examples, briefs, format trial, Fusion cases) against its
    recorded face count. A count that rises means the native builder split a face Fusion keeps
    whole; one that falls needs the part's expectations checked before the record is updated."""
    from jig.fusion.suite import suite_parts

    recorded = json.loads(COUNTS.read_text(encoding="utf-8"))
    now = {pid: len(build(p).shape().faces()) for pid, p in suite_parts()}
    rose = {k: (recorded.get(k), v) for k, v in now.items() if k in recorded and v > recorded[k]}
    fell = {k: (recorded[k], v) for k, v in now.items() if k in recorded and v < recorded[k]}
    assert not rose, f"face counts rose (recorded, now): {rose}"
    assert not fell, f"face counts fell (recorded, now): {fell}; check those parts' expectations, then update {COUNTS.name}"
    assert set(now) == set(recorded), f"parts added or removed: {sorted(set(now) ^ set(recorded))}; record them in {COUNTS.name}"
