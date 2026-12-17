"""jig.snapshot.overlay: new parts placed in a loaded snapshot, moving with what they attach to."""

from __future__ import annotations

import numpy as np
import pytest

from jig.core import JigError
from jig.snapshot.overlay import NewPart, Overlay, overlay

HUB_A = "Transfer:1+Whip Hub:1"
RAIL_R = "Chassis:1+1120-0015-0384 U-Channel (15 Hole, 384mm):1"


def _fin():
    import build123d as bd

    return bd.Box(6, 3, 36.5, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))


def _at(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m.ravel().tolist()


@pytest.fixture(scope="module")
def ov(snap):
    return Overlay(snap, [NewPart("fin", "Test fin", _fin(), _at(18, -60, 77.5), attach_to=HUB_A, material="PETG"),
                          NewPart("block", "Loose block", _fin(), _at(0, 0, 400))])


def test_new_parts_are_occurrences(ov, snap):
    assert ov.new_occurrences == {"fin": "Test fin:1", "block": "Loose block:1"}
    assert ov.is_new("Test fin:1") and not ov.is_new(HUB_A)
    assert len(ov.occurrences) == len(snap.occurrences) + 2
    assert "new" in ov.occurrences["Test fin:1"].tags
    assert snap.occurrences.get("Test fin:1") is None  # the base snapshot is untouched


def test_attached_part_moves_with_its_joint(ov):
    p0 = ov.placement("Test fin:1")
    assert np.allclose(np.asarray(p0).reshape(4, 4)[:3, 3], (18, -60, 77.5), atol=1e-6)
    p90 = np.asarray(ov.placement("Test fin:1", {"Transfer A": 90.0})).reshape(4, 4)
    assert np.allclose(p90[:3, 3], (18, -67.5, 70), atol=1e-6)
    assert "Test fin:1" in ov.moved_by("Transfer A")
    # the unattached part is grounded
    assert np.allclose(np.asarray(ov.placement("Loose block:1", {"Transfer A": 90.0})).reshape(4, 4)[:3, 3], (0, 0, 400))


def test_same_methods_as_a_snapshot(ov):
    v, t = ov.mesh("Test fin:1", {"Transfer A": 90.0})
    assert len(t) >= 12 and np.isclose(v[:, 1].min(), -67.5 - 36.5, atol=0.05)
    s = ov.shape("Test fin:1")
    assert abs(s.volume - 6 * 3 * 36.5) < 1e-6
    near = set(ov.near_occurrence("Test fin:1", 1.0))
    assert HUB_A in near
    ids, _, _ = ov.world_boxes()
    assert "Test fin:1" in ids
    assert any("Test fin:1" in pair for pair in ov.candidate_pairs(0.5))


def test_overlay_function_and_bad_attach(snap):
    o = overlay(snap, [NewPart("x", "X", _fin(), _at(0, 0, 500))])
    assert "X:1" in o.occurrences
    with pytest.raises(JigError):
        Overlay(snap, [NewPart("x", "X", _fin(), _at(0, 0, 0), attach_to="no such occurrence")])


def test_removed_parts_are_left_out_of_the_audit(snap):
    """A new part that takes the place of a robot part: with the old one marked removed, the
    audit does not report the two as overlapping; without the mark it does."""
    from build123d import Shape

    from jig import audit

    comp = snap.occurrences[HUB_A].component
    twin = NewPart("hub2", "New hub", Shape.cast(snap.local_shape(comp)), np.asarray(snap.placement(HUB_A)).ravel().tolist())
    kept = Overlay(snap, [twin])
    r = audit.run(kept, checks=["interference"], focus=["New hub:1"], workers=1)
    assert any(set(f["parts"]) == {HUB_A, "New hub:1"} for f in r.findings)

    gone = Overlay(snap, [twin], removed={HUB_A: "replaced by the new hub"})
    assert "removed" in gone.occurrences[HUB_A].tags and gone.removed[HUB_A] == "replaced by the new hub"
    assert "removed" not in snap.occurrences[HUB_A].tags  # the base snapshot is untouched
    r = audit.run(gone, checks=["interference"], focus=["New hub:1"], workers=1)
    assert not any(HUB_A in f["parts"] for f in r.findings)

    with pytest.raises(JigError) as e:
        Overlay(snap, [twin], removed={"No Such:1": "x"})
    assert e.value.code == "unknown_occurrence" and "fix" in e.value.data


def test_brief_replaces_and_remove(tmp_path):
    import json
    from pathlib import Path

    from jig.pipeline.brief import validate_data

    raw = json.loads((Path(__file__).resolve().parents[2] / "examples" / "briefs" / "transfer-fin" / "brief.json").read_text(encoding="utf-8"))
    fin = next(p for p in raw["parts"] if p["id"] == "fin")
    fin["replaces"] = [HUB_A]
    raw["remove"] = [{"occurrence": RAIL_R, "reason": "rail cut short", "source": raw["sources"][0]["id"]}]
    with pytest.raises(JigError) as e:  # the fin is attached to the hub it replaces
        validate_data(raw)
    assert any("removed or replaced" in p["problem"] for p in e.value.data["problems"])
    fin["placement"]["attach_to"] = None
    b = validate_data(raw)
    assert set(b.removed()) == {RAIL_R, HUB_A} and b.removed()[RAIL_R] == "rail cut short"
    assert b.removed()[HUB_A].startswith("replaced by the new part")
