"""The floating-part check measures the gap to the nearest part under the audit's time limits: a
gap whose exact measurement is cut off is still reported, from the meshes and marked as such, and
the check ends. Gaps below are worked out from the boxes, not by running the audit."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from jig.snapshot import transforms as tf
from jig.snapshot.models import SourceDocument
from jig.testrobot.definition import (
    BodyDef,
    GroundTruth,
    MaterialDef,
    OccurrenceDef,
    PartDef,
    RobotDef,
)
from jig.testrobot.recipes import box

ALU = "Aluminium 5052"
GAP = 12.0  # the block above the plate
FAR = 20.0  # the second post, further from the block than the plate is


@pytest.fixture(scope="module")
def floating_dir(tmp_path_factory) -> Path:
    """A plate with a foot under it, a post standing on it, and a block hanging in the air."""
    from jig.testrobot.write import write_robot

    solids = {"plate": box((0, 0, 0), (200, 100, 5)), "foot": box((0, 0, -10), (20, 20, 0)), "post": box((0, 0, 5), (10, 10, 60)),
              "block": box((10 + FAR, 0, 5 + GAP), (60, 30, 40))}
    robot = RobotDef(
        name="floating",
        documents=[SourceDocument(key="root", name="floating", version=1, saved_at="2026-12-20T09:00:00Z", is_root=True)],
        default_material="Steel",
        materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=[PartDef(id=k, name=k.title(), bodies=[BodyDef(name="Body1", material=ALU, solid=s)]) for k, s in solids.items()],
        occurrences=[OccurrenceDef(id=f"{k.title()}:1", name=f"{k.title()}:1", part=k, placement=tf.to_flat(np.eye(4)), grounded=k == "plate")
                     for k in solids],
    )
    out = tmp_path_factory.mktemp("floating")
    write_robot(robot, out / "snapshot", imported_at="2026-12-20T00:00:00Z")
    truth = GroundTruth(robot="floating", variant="custom", faults_enabled=[], faults=[], rules={}, intended_contacts=[], clean_claims={})
    (out / "ground-truth.json").write_text(truth.model_dump_json(indent=2), encoding="utf-8")
    return out / "snapshot"


def _floating(snapshot, **kw):
    from jig import audit

    rep = audit.run(snapshot, checks=["modelling"], **kw)
    return [f for f in rep.findings if "touches nothing" in f["summary"]], rep.checked["modelling"]["floating"]


def _cut(monkeypatch, tasks: dict) -> list:
    """Make run_capped cut off every task of the functions named, as the time limit would."""
    from jig.audit import parallel

    real, asked = parallel.run_capped, []

    def run_capped(ctx, fn_path, jobs, cap_s, **kw):
        name = fn_path.rsplit(".", 1)[1]
        asked.append((name, cap_s, kw))
        return [tasks[name]() for _ in jobs] if name in tasks else real(ctx, fn_path, jobs, cap_s, **kw)

    monkeypatch.setattr(parallel, "run_capped", run_capped)
    return asked


def test_the_gap_is_exact_when_there_is_time(floating_dir):
    (f,), _ = _floating(floating_dir, workers=1)
    assert f["parts"] == ["Block:1", "Plate:1"] and f["numbers"] == {"gap_mm": pytest.approx(GAP, abs=1e-6)}
    assert f"{GAP:.2f} mm" in f["summary"] and "time limit" not in f["summary"]


@pytest.mark.parametrize("result", ["TimedOut", "NotRun"])
def test_a_gap_cut_off_by_the_time_limit_comes_from_the_meshes(floating_dir, monkeypatch, result):
    from jig.audit import parallel

    asked = _cut(monkeypatch, {"gap_task": {"TimedOut": lambda: parallel.TimedOut(20.0), "NotRun": parallel.NotRun}[result]})
    (f,), rows = _floating(floating_dir, workers=1)
    n = f["numbers"]
    assert f["parts"] == ["Block:1", "Plate:1"] and abs(n["gap_mm"] - GAP) <= n["gap_within_mm"]
    assert "about" in f["summary"] and {"TimedOut": "its exact measurement ran past its 20 s limit", "NotRun": "was not started: the time budget was spent"}[result] in f["summary"]
    assert rows["loose_groups"][0]["within_mm"] == n["gap_within_mm"]
    # every distance of the check goes through the limits, a lone one too
    caps = {name: (cap, kw) for name, cap, kw in asked}
    assert caps["shortlist_task"][0] == caps["gap_task"][0] == 20.0
    assert caps["gap_task"][1]["budget_cpu_s"] > 0 and caps["gap_task"][1]["min_tasks"] == 1


def test_a_floating_part_is_reported_even_with_no_distance_at_all(floating_dir, monkeypatch):
    from jig.audit import parallel

    _cut(monkeypatch, {"shortlist_task": lambda: parallel.TimedOut(20.0)})
    (f,), rows = _floating(floating_dir, workers=1)
    assert f["parts"] == ["Block:1"] and f["numbers"] == {} and "was not measured: the search ran past its 20 s limit" in f["summary"]
    assert rows["loose_groups"][0]["not_measured"] is True


def test_an_exact_gap_is_not_called_exact_while_a_nearer_part_may_be_unmeasured(floating_dir, monkeypatch):
    """One candidate measured, a nearer one cut off: the number is an upper bound and says so."""
    from jig.audit import parallel
    from jig.audit.checks import modelling
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    rows = [(9.0, 13.0, "Block:1", "Post:1", [0, 0, 0], [0, 0, 0], 4.0), (11.0, 12.0, "Block:1", "Plate:1", [0, 0, 0], [0, 0, 0], 1.0)]

    def run_capped(ctx, fn_path, jobs, cap_s, **kw):
        if fn_path.endswith("shortlist_task"):
            return [rows]
        return [{"distance_mm": GAP, "point_a": [0, 0, 0], "point_b": [0, 0, 0]} if o == "Plate:1" else parallel.TimedOut(20.0) for _m, o in jobs]

    monkeypatch.setattr(parallel, "run_capped", run_capped)
    out = modelling._nearest(Ctx(load(floating_dir), Options(workers=1)), [["Block:1"]])[("Block:1",)]
    assert out["nearest"] == "Plate:1" and out["exact"] is False and out["within_mm"] == pytest.approx(GAP - 9.0)


def test_the_limit_stops_a_real_worker(floating_dir):
    """The same with worker processes and a limit no measurement can meet: the check ends and the
    part is still reported, never dropped."""
    (f,), _ = _floating(floating_dir, workers=2, exact_cap_s=1e-6)
    assert "Block:1" in f["parts"]
