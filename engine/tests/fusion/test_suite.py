"""The export suite: writing it, and scoring Fusion's outputs (recorded runs and made-up ones)."""

import json
import shutil
from pathlib import Path

import pytest

from jig.fusion import suite

RECORDED = Path(__file__).parent / "recorded"


@pytest.fixture
def local_config(tmp_path):
    p = tmp_path / "jig-local.json"
    p.write_text(json.dumps({"fusion": {
        "sandbox_hub": "HUB_SECRET_1", "sandbox_project": "PROJECT_SECRET_2", "sandbox_project_id": "ID_3",
        "sandbox_folders": ["parts", "test-robot", "export-checks"],
        "team_hub_read_only": "TEAM_SECRET_4", "team_project_read_only": "TEAM_SECRET_5"}}))
    return p


def test_every_part_is_in_the_suite():
    ids = [i for i, _ in suite.suite_parts()]
    assert len(ids) == len(set(ids)) == 24
    assert {"examples/motor-bracket", "format-trial/10-two-tab-clamp", "briefs/transfer-fin/fin",
            "briefs/rail-sensor-mount/sensor-bracket", "fusion-cases/yz-polygons-off-centre"} <= set(ids)


@pytest.fixture
def small(tmp_path, local_config):
    out = tmp_path / "suite"
    r = suite.write_suite(out, only=["examples/motor-bracket", "format-trial/05-fence-wall", "briefs/transfer-fin/fin"],
                          tag="t", local_config=local_config)
    return out, r


def test_write_suite(small):
    out, r = small
    assert r["parts"] == 3 and r["no_parameters"] == ["format-trial/05-fence-wall"] and r["fallbacks"] == []
    data = json.loads((out / "suite.json").read_text())
    mb = next(e for e in data["parts"] if e["id"] == "examples/motor-bracket")
    assert mb["document"] == "Jig suite - examples--motor-bracket - t" and mb["folder"] == "export-checks"
    assert mb["change"]["name"] == "plate_w" and mb["change"]["features"] == ["Plate profile", "Tab profile"]
    assert mb["change"]["native"]["volume_mm3"] != mb["native"]["volume_mm3"]
    for f in (out / "scripts").glob("*.py"):
        text = f.read_text()
        assert "SECRET" not in text
        if not f.name.endswith(".import.py"):  # the import is read-only; the others never leave a modified document
            assert "no_modified_open(" in text
    assert {p.name.split(".", 1)[1] for p in (out / "scripts").glob("examples--motor-bracket.*.py")} == {
        "export.py", "params.py", "open.py", "import.py", "close.py"}
    assert not (out / "scripts" / "format-trial--05-fence-wall.params.py").exists()
    assert (out / "scripts" / "examples--motor-bracket.params.py").exists()


def _live(changed, restored):
    return "JIG_LIVE_PARAMS " + json.dumps({"ok": True, "changed": changed, "restored": restored,
                                            "unhealthy_after_change": [], "time_s": {"total": 1.0}})


@pytest.mark.parametrize("params_right", [True, False])
def test_score(small, params_right):
    out, _ = small
    res = out / "results"
    shutil.copy(RECORDED / "motor-bracket.txt", res / "examples--motor-bracket.export.txt")
    mb = next(e for e in json.loads((out / "suite.json").read_text())["parts"] if e["id"] == "examples/motor-bracket")
    changed = dict(mb["change"]["native"])
    if not params_right:  # Fusion ignored the parameter: the body did not change
        changed = dict(mb["native"])
    (res / "examples--motor-bracket.params.txt").write_text(_live(changed, mb["native"]))
    (res / "timings.jsonl").write_text(json.dumps({"id": "examples/motor-bracket", "step": "export", "wall_s": 18.2}) + "\n")
    s = suite.score(out)
    row = next(r for r in s["parts"] if r["id"] == "examples/motor-bracket")
    assert row["export"]["ok"] and row["wall_s"] == {"export": 18.2}
    assert row["status"] == ("pass" if params_right else "fail")
    assert s["summary"]["not_run"] == ["format-trial/05-fence-wall", "briefs/transfer-fin/fin"]
    assert not s["ok"]
    md = suite.markdown(s)
    assert "| examples/motor-bracket | " + ("pass" if params_right else "fail") in md
    assert "plate_w = " in md and "not run" in md


def test_score_part_without_parameters_passes_on_its_export(small, tmp_path):
    out, _ = small
    e = next(e for e in json.loads((out / "suite.json").read_text())["parts"] if e["id"] == "format-trial/05-fence-wall")
    from jig.part import build

    r = build(suite.REPO / e["part"])
    report = {"ok": True, "saved": True, "unhealthy": [], "time_s": {"total": 3.0},
              "features": [{"name": f.name, "kind": "x", **f.metrics} for f in r.features]}
    (out / "results" / "format-trial--05-fence-wall.export.txt").write_text("JIG_SELF_CHECK " + json.dumps(report))
    row = next(x for x in suite.score(out)["parts"] if x["id"] == "format-trial/05-fence-wall")
    assert row["status"] == "pass" and row["params"]["ok"] is None


def test_score_an_empty_reimport_fails_the_part(small, tmp_path):
    """A re-import that ran but wrote no STEP (single-part documents before the importer took root
    bodies) is a fail, not a skipped check."""
    out, _ = small
    e = next(e for e in json.loads((out / "suite.json").read_text())["parts"] if e["id"] == "format-trial/05-fence-wall")
    from jig.part import build

    r = build(suite.REPO / e["part"])
    report = {"ok": True, "saved": True, "unhealthy": [], "time_s": {"total": 3.0},
              "features": [{"name": f.name, "kind": "x", **f.metrics} for f in r.features]}
    res = out / "results"
    (res / "format-trial--05-fence-wall.export.txt").write_text("JIG_SELF_CHECK " + json.dumps(report))
    (res / "format-trial--05-fence-wall.import.txt").write_text('JIG_IMPORT {"ok":true,"components":0,"remaining":0}')
    (res / "format-trial--05-fence-wall.import" / "fusion").mkdir(parents=True)
    row = next(x for x in suite.score(out)["parts"] if x["id"] == "format-trial/05-fence-wall")
    assert row["status"] == "fail" and row["reimport"]["ok"] is False
