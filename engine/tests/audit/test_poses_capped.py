"""Pairs in named and given poses, and beside parts that turn on their own axis, are measured in workers and within the time
limit of a pair: a kernel call that never ends costs that pair, which is then an unknown, and not the audit."""

from __future__ import annotations

import time

import pytest
import test_readable as T

from jig import audit
from jig.audit import parallel
from jig.audit.checks import modelling, poses
from jig.snapshot.loader import load
from jig.snapshot.models import Joint, RotateDof, SlideDof
from jig.testrobot.recipes import box, cut, cyl_z, union

LIMIT_S = 2.0


def _stuck(task, part: str) -> None:
    while part in task[:2]:  # as a boolean that never ends: it uses CPU, and nothing in its process can stop it
        sum(range(1000))


def stuck_pose_task(ctx, task):
    _stuck(task, "Post:1")
    return poses.pose_task(ctx, task)


def stuck_overlap_task(ctx, task):
    for part in ("Deep:1", "Rail:1"):
        _stuck(task, part)
    return poses.overlap_task(ctx, task)


def stuck_gap_task(ctx, task):
    _stuck(task, "Side:1")
    return modelling.gap_task(ctx, task)


@pytest.fixture(scope="module")
def robot(tmp_path_factory):
    """A slide that comes near one post and 3 mm deep into another, and that runs along a rail drawn 0.05 mm into it, the same
    overlap wherever it stands; and a wheel that turns on its own axis with a block beside it."""
    base = union(box((-60, -60, -10), (160, 60, 0)), box((-60, 24, 0), (60, 30, 5)))
    parts = {"base": base, "car": box((0, -10, 1), (20, 10, 11)), "pin": box((5, -14.95, 3), (9, -9.95, 7)), "post": box((41, -10, 0), (45, -2, 20)), "deep": box((37, 2, 0), (45, 10, 20)),
             "low": box((42, -20, 0.5), (46, -12, 20)), "rail": box((-30, -3, -5), (60, 3, 1.05)), "wheel": cut(cyl_z(1, 9, 120, 0, 12), cyl_z(0, 10, 120, 0, 3)), "axle": cyl_z(0, 12, 120, 0, 2.9), "side": box((134, -5, 0), (138, 5, 9))}
    parts["base"] = cut(base, box((-31, -4, -6), (61, 4, 1)))
    fixed = ("base", "rail", "post", "deep", "low", "axle", "side")
    joints = [Joint(name="S", type="slider", occurrence_one="Car:1", occurrence_two="Base:1", dofs=[SlideDof(axis=(1, 0, 0), value_mm=0.0, min_mm=0.0, max_mm=20.0, limits="both")]),
              Joint(name="W", type="revolute", occurrence_one="Wheel:1", occurrence_two="Base:1", dofs=[RotateDof(axis=(0, 0, 1), origin_mm=(120, 0, 0), value_deg=0.0, min_deg=0.0, max_deg=90.0, limits="both")]),
              Joint(name="P", type="rigid", occurrence_one="Pin:1", occurrence_two="Car:1")]
    return T._robot(tmp_path_factory.mktemp("poses") / "snapshot", parts, [(f"{k.title()}:1", k, T.EYE, None, k in fixed) for k in parts], joints=joints)


def _said(rep):
    return ([(f["check"], f["severity"], f["parts"], f["summary"], f["numbers"], f["pose"]) for f in rep.findings],
            [(u["kind"], u["parts"], u["summary"], u["reason"]) for u in rep.unknowns], rep.checked["given_poses"], rep.checked["clearance"], rep.checked["closest"])


POSES = [{"S": 20.0}, {"S": 12.0}]


def test_workers_give_the_answers_of_the_audit_s_own_process(robot):
    one, two = (audit.run(load(robot), checks=["interference", "clearance"], poses=POSES, workers=n) for n in (1, 2))
    assert _said(one) == _said(two)
    found = {(f["check"], *f["parts"]) for f in one.findings if f["pose"] == POSES[0]}
    assert {("interference", "Car:1", "Deep:1"), ("clearance", "Car:1", "Post:1")} <= found
    assert one.checked["given_poses"][0]["pairs_tested"] >= 4 and one.checked["clearance"]["turning_parts_pairs_measured"] >= 2


@pytest.mark.parametrize("task, stuck, part, kind", [
    ("jig.audit.checks.poses.pose_task", "stuck_pose_task", "Post:1", "pose_pairs_not_measured"),
    ("jig.audit.checks.modelling.gap_task", "stuck_gap_task", "Side:1", "clearances_not_measured")])
def test_a_kernel_call_that_never_ends_costs_only_its_pair(robot, monkeypatch, task, stuck, part, kind):
    snap, args = load(robot), {"checks": ["interference", "clearance"], "poses": POSES, "workers": 2, "exact_cap_s": LIMIT_S}
    want = audit.run(snap, **args)
    assert not [u for u in want.unknowns if u["kind"] == kind] and [f for f in want.findings if part in f["parts"]]
    real = parallel.run_capped
    monkeypatch.setattr(parallel, "run_capped", lambda ctx, fn, tasks, *a, **k: real(ctx, f"test_poses_capped.{stuck}" if fn == task else fn, tasks, *a, **k))
    t = time.perf_counter()
    got = audit.run(snap, **args)
    assert time.perf_counter() - t < 120.0
    (u,) = [u for u in got.unknowns if u["kind"] == kind]
    assert part in u["parts"] and "ran past its 2 s limit" in u["reason"] and "ran past its 2 s limit" in u["summary"]

    def others(rep):
        return [(f["check"], f["summary"], f["numbers"]) for f in rep.findings if part not in f["parts"]]

    assert others(got) == others(want) and len(others(want)) >= 2


def test_a_clash_stays_a_clash_when_its_depth_never_comes(robot, monkeypatch):
    """The overlap is measured, its depth is not: the blocker is there with its volume. Of the rail, whose overlap may be the
    saved pose's own, only that can be told, and it is."""
    snap, args = load(robot), {"checks": ["interference"], "poses": POSES[:1], "workers": 2, "exact_cap_s": LIMIT_S}
    want = audit.run(snap, **args)
    assert want.checked["given_poses"][0]["overlaps_as_in_saved_pose"] == 1 and not [u for u in want.unknowns if u["kind"] == "pose_pairs_not_measured"]
    real, task = parallel.run_capped, "jig.audit.checks.poses.overlap_task"
    monkeypatch.setattr(parallel, "run_capped", lambda ctx, fn, tasks, *a, **k: real(ctx, "test_poses_capped.stuck_overlap_task" if fn == task else fn, tasks, *a, **k))
    got = audit.run(snap, **args)

    def deep(rep):
        (f,) = [f for f in rep.findings if set(f["parts"]) == {"Car:1", "Deep:1"}]
        return f

    a, b = deep(want), deep(got)
    assert b["severity"] == a["severity"] == "blocker" and b["numbers"] == {"overlap_volume_mm3": a["numbers"]["overlap_volume_mm3"]}
    assert "its depth was not measured: the check ran past its 2 s limit" in b["summary"] and a["numbers"]["overlap_depth_mm"] == pytest.approx(3.0, abs=0.01)
    (u,) = [u for u in got.unknowns if u["kind"] == "pose_pairs_not_measured"]
    assert set(u["parts"]) == {"Car:1", "Rail:1"} and "overlap, as they do in the saved pose" in u["summary"]
