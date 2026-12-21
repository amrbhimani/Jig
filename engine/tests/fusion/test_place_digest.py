"""One digest per build, over values, not their spelling (plugin Run B, fault P1): a brief's params
are floats (72.0) where the part file writes 72, so the placement built a different digest from
the export and never found its record. make_plan writes every plain number one way."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from jig.fusion.place import make_place_plan
from jig.fusion.writer import make_plan, number_text, write_script
from jig.part import build

FIN_DIR = Path(__file__).parents[2] / "examples" / "briefs" / "transfer-fin"
COPY = "jig-test-robot - Jig copy"


@pytest.mark.parametrize("a, b", [(72, "72"), (72.0, "72"), ("72.00", "72"), (-30.0, "-30"), ("8.15", "8.15"),
                                  (8.15, "8.15"), (0.5, "0.5"), (" 6 ", "6"), ("hub_side / 2", "hub_side / 2"),
                                  (1e-7, "1e-07")])
def test_number_text(a, b):
    assert number_text(a) == b


@pytest.fixture(scope="module")
def snapshot_dir(tmp_path_factory) -> Path:
    from jig.testrobot.write import make_snapshot

    out = tmp_path_factory.getbasetemp() / "robots" / "clean"
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, faults=set())
    return out / "snapshot"


@pytest.fixture
def local_config(tmp_path):
    p = tmp_path / "jig-local.json"
    p.write_text(json.dumps({"fusion": {
        "sandbox_hub": "HUB_1", "sandbox_project": "PROJECT_2", "sandbox_project_id": "ID_3",
        "sandbox_folders": ["parts", "test-robot", "export-checks"],
        "team_hub_read_only": "TEAM_4", "team_project_read_only": "TEAM_5"}}), encoding="utf-8")
    return p


def _brief(tmp_path, params: dict) -> Path:
    d = tmp_path / "brief"
    shutil.copytree(FIN_DIR, d)
    b = json.loads((d / "brief.json").read_text(encoding="utf-8"))
    next(p for p in b["parts"] if p["id"] == "fin")["params"] = params
    (d / "brief.json").write_text(json.dumps(b), encoding="utf-8")
    return d / "brief.json"


def _doc(brief, snapshot_dir, local_config, exports):
    plan, _ = make_place_plan(brief, snapshot_dir, copy_name=COPY, source_up="+y", local_config=local_config,
                              parts=["fin"], audit=False, mode="check", exports=exports)
    (p,) = plan["parts"]
    return p["document"], p["document_from"]


def test_brief_floats_find_the_export_of_the_part_file(tmp_path, snapshot_dir, local_config):
    exp = tmp_path / "exports"
    exp.mkdir()
    res = write_script(FIN_DIR / "parts" / "fin.yaml", exp / "fin.py", local_config=local_config)  # fin_w 6, fin_t 3
    brief = _brief(tmp_path, {"fin_len": 36.5, "fin_w": 6.0, "fin_t": 3.0})
    doc, src = _doc(brief, snapshot_dir, local_config, exp)
    assert doc == res["document"] and src.startswith("export record")


def test_part_file_spelling_finds_the_export_made_with_floats(tmp_path, snapshot_dir, local_config):
    exp = tmp_path / "exports"
    exp.mkdir()
    res = write_script(FIN_DIR / "parts" / "fin.yaml", exp / "fin.py", overrides={"fin_w": 6.0, "fin_t": 3.00},
                       local_config=local_config)
    brief = _brief(tmp_path, {"fin_len": 36.5, "fin_w": 6, "fin_t": 3})
    doc, src = _doc(brief, snapshot_dir, local_config, exp)
    assert doc == res["document"] and src.startswith("export record")


def test_a_real_value_change_is_another_build(tmp_path, snapshot_dir, local_config):
    exp = tmp_path / "exports"
    exp.mkdir()
    write_script(FIN_DIR / "parts" / "fin.yaml", exp / "fin.py", local_config=local_config)
    brief = _brief(tmp_path, {"fin_len": 36.5, "fin_w": 6.5})
    _, src = _doc(brief, snapshot_dir, local_config, exp)
    assert "default name" in src


class _T:
    mode = "sandbox"

    def folder(self, f):
        return f

    def plan_fields(self):
        return {}


def test_unchanged_parts_keep_their_digest():
    """The digests recorded before the change (the transfer fin's export record from the sandbox run,
    and finger rotor A's) are what the part files still give."""
    fin = make_plan(build(FIN_DIR / "parts" / "fin.yaml", {"fin_len": 36.5}), overrides={"fin_len": 36.5}, target=_T())
    assert fin["digest"] == "1ab0b7ad"
    rotor = Path(__file__).parents[3] / "bench" / "rehearsal" / "runs" / "run2e" / "brief" / "parts" / "finger-rotor-a.yaml"
    if rotor.is_file():
        assert make_plan(build(rotor), target=_T())["digest"] == "d1e04af5"
        floats = {"hub_len": 72.0, "hub_side": 15.0, "hex_af": 8.15, "finger_reach": 46.3, "finger_thick": 6.0,
                  "finger_width": 10.0, "finger_1_x": -30.0, "finger_2_x": 6.0}
        assert make_plan(build(rotor, floats), overrides=floats, target=_T())["digest"] == "d1e04af5"
