"""The two-joint clash search must give the same pose on every platform.

A symmetric clash (the test robot's shooter hood in the lift carriage at turret +180 deg, which
is the same pose as -180 deg) has clash cells of equal volume at both ends of the turret's sweep.
Which one was refined used to depend on the last bits of an OpenCascade boolean, so Linux and
Windows reported -180 deg where macOS reported 180 deg (CI run 49706542222)."""

from __future__ import annotations

import pytest

from jig.audit.checks.combined import worst_cell


def test_ties_go_to_the_larger_value_in_the_sweep_frame():
    r1, r2 = (-180.0, 180.0), (0.0, 300.0)
    a = (18000.0, -178.5, 120.0, 1.5, 2.0)  # just past -180
    b = (18000.0 * (1 + 1e-9), 178.5, 120.0, 1.5, 2.0)  # just short of +180, a hair larger
    c = (18000.0 * (1 - 1e-9), 178.5, 120.0, 1.5, 2.0)
    assert worst_cell([a, b], r1, True, r2, False) == b
    assert worst_cell([b, a], r1, True, r2, False) == b
    assert worst_cell([a, c], r1, True, r2, False) == c  # a hair smaller still wins the tie
    # a real difference in volume is not a tie
    big = (18100.0, -178.5, 120.0, 1.5, 2.0)
    assert worst_cell([big, b], r1, True, r2, False) == big


@pytest.mark.slow
def test_symmetric_clash_is_reported_the_same_whatever_the_boolean_noise(tmp_path_factory, monkeypatch):
    from jig.audit import geom
    from jig.audit.checks import combined
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    snap = load(_robot_dir(tmp_path_factory, "fault-combined_pose_clash", faults={"combined_pose_clash"}) / "snapshot")
    ctx = Ctx(snap, Options(workers=1))
    tasks, _ = combined.plan(ctx)
    orig = geom.common
    results = []
    for sign in (1.0, -1.0):
        def noisy(a, b, sign=sign):
            v, s = orig(a, b)
            if s is None:
                return v, s
            lo, hi = geom.bbox(s)
            return v * (1 + sign * 1e-9 * (1 if lo[0] + hi[0] > 0 else -1)), s

        monkeypatch.setattr(geom, "common", noisy)
        clash = [r["clash"] for r in (combined.search_task(ctx, t) for t in tasks) if r["clash"]]
        assert len(clash) == 1
        results.append(clash[0])
    for c in results:
        assert c["worst"][0] == pytest.approx(180.0, abs=1e-3)
        assert c["range1"] == pytest.approx([136.04, 223.96], abs=0.01)
        assert c["range2"] == pytest.approx([83.0, 153.0], abs=0.01)


def _robot_dir(factory, name: str, **kwargs):
    """The session's shared test robot folder (the conftest helper of the same name; imported
    here by value because `conftest` resolves to another folder's module in a full run)."""
    from jig.testrobot.write import make_snapshot

    out = factory.getbasetemp() / "robots" / name
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, **kwargs)
    return out
