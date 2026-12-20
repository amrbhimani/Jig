"""Field components in a Fusion import (E11). A Fusion import has no notion of the field, so the
recorded import of the sandbox test robot counted its four floor tiles as robot (starting size
1219.2 mm). prepare now proposes field components by rule and marks them in team.json; the audit
then matches the native snapshot, whose tiles are tagged "field" when it is made."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

RECORDED = Path(__file__).parents[1] / "fusion" / "recorded" / "testrobot-import"
TILE = "Field Tile (24 in)"


def _import(native: Path, root: Path, rename: dict | None = None) -> dict:
    """The recorded scan with the native STEP files; rename: {old name text: new} in the scan."""
    from jig.snapshot import store
    from jig.snapshot.prepare import prepare

    (root / "fusion").mkdir(parents=True)
    (root / "parts").mkdir()
    text = (RECORDED / "scan-rev2.json").read_text(encoding="utf-8")
    scan = json.loads(text)
    nstruct = store.read_structure(native)
    ncomp = {c.id: c for c in nstruct.components}
    nocc = {o.id: o.component for o in nstruct.occurrences}
    comp_id = {c["key"]: c["id"] for c in scan["components"]}
    for o in scan["occurrences"]:
        c = ncomp[nocc[o["id"]]]
        if c.geometry is not None and c.geometry.step:
            shutil.copy(native / c.geometry.step, root / "parts" / f"{comp_id[o['component']]}.step")
    for old, new in (rename or {}).items():
        text = text.replace(old, new)
    (root / "fusion" / "scan.json").write_text(text, encoding="utf-8")
    return prepare(root)


def _rules(path) -> list[str]:
    from jig import audit
    from jig.snapshot.loader import load

    rep = audit.run(load(path), checks=["rules", "mass"])
    return sorted(f["summary"] for f in rep.findings), rep.checked.get("field")


@pytest.fixture(scope="module")
def native(fusion_built_dir) -> Path:
    return fusion_built_dir / "snapshot"


@pytest.fixture
def imported(native, tmp_path) -> tuple[Path, dict]:
    root = tmp_path / "import"
    return root, _import(native, root)


def test_prepare_proposes_the_tiles_by_name_and_the_audit_matches_native(native, imported):
    from jig.snapshot.summary import info

    root, prep = imported
    marked = prep["field"]["marked"]
    assert sorted(m["name"] for m in marked) == [f"{TILE}:{i}" for i in (1, 2, 3, 4)]
    assert all("name says field or tile" in m["rule"] for m in marked)
    assert "Ask the user to confirm" in prep["field"]["say"]
    team = json.loads((root / "team.json").read_text(encoding="utf-8"))
    assert {m["marked_by"] for m in team["field"]} == {"proposed"}

    found, line = _rules(root)
    assert (found, line) == _rules(native)  # same starting height (458.0 mm), motor count, no 1219.2 mm
    assert line.startswith("4 field part(s) left out of the robot's size, mass and rule checks")
    assert not any("1219.2" in f for f in found)

    i = info(root)
    assert len(i["field"]) == 4 and i["field_occurrences"] == 4 and i["not_field"] == []


def test_unmarking_brings_the_tiles_back_into_the_robot_and_a_reprepare_keeps_the_choice(imported):
    from jig.snapshot import field
    from jig.snapshot.prepare import prepare

    root, _ = imported
    out = field.set_field(root, remove=[TILE])  # the base name: every instance
    assert out["field"] == [] and len(out["not_field"]) == 4
    found, line = _rules(root)
    assert line is None
    assert any("1219.2" in f for f in found)  # the tiles' size counted as the robot's again
    assert prepare(root).get("field") is None  # team.json already says something: no new proposal
    assert field.listing(root)["field"] == []

    out = field.set_field(root, add=[f"{TILE}:2"])
    assert [f["occurrence"] for f in out["field"]] == [f"{TILE}:2"] and out["field"][0]["why"] == "by hand"
    assert len(out["not_field"]) == 3


def test_size_rule_when_the_name_says_nothing(native, tmp_path):
    root = tmp_path / "plain"
    prep = _import(native, root, rename={TILE: "Floor Plate"})
    marked = prep["field"]["marked"]
    assert len(marked) == 4 and all("wider than 571.5 mm" in m["rule"] for m in marked)
    assert all(m["width_mm"] == pytest.approx(609.6, abs=1.0) for m in marked)


def test_field_command_and_unknown_names(imported):
    from jig.cli import main
    from jig.core import JigError
    from jig.snapshot import field

    root, _ = imported
    with pytest.raises(JigError) as e:
        field.set_field(root, add=["Field Tyle"])
    assert e.value.code == "unknown_occurrence"
    assert main(["snapshot", "field", str(root), "--remove", f"{TILE}:1"]) == 0
    assert main(["snapshot", "field", str(root), "--propose"]) == 0
    assert [m.occurrence for m in __import__("jig.snapshot.store", fromlist=["x"]).read_team(root).field] == \
        [f"{TILE}:{i}" for i in (2, 3, 4)]
