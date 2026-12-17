"""`jig audit --since`: an audit that reruns only what an edit can reach gives the report a
full audit gives (same findings, same unknowns, same order), for edits of each kind."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from jig.cli import main

pytestmark = pytest.mark.slow

CHANNEL = "Low-Side U-Channel"


@pytest.fixture(scope="module")
def old(faulty_dir, tmp_path_factory):
    """The faulty robot and its full audit report (with signatures), written by the CLI."""
    root = tmp_path_factory.mktemp("since")
    shutil.copytree(faulty_dir / "snapshot", root / "old")
    assert main(["audit", str(root / "old"), "--out", str(root / "old-report.json"), "--workers", "2"]) == 0
    return root


def _edit(old: Path, name: str, fn) -> Path:
    new = old / f"new-{name}"
    shutil.rmtree(new, ignore_errors=True)
    shutil.copytree(old / "old", new)
    st = json.loads((new / "structure.json").read_text(encoding="utf-8"))
    mo = json.loads((new / "motion.json").read_text(encoding="utf-8"))
    fn(st, mo, new)
    (new / "structure.json").write_text(json.dumps(st), encoding="utf-8")
    (new / "motion.json").write_text(json.dumps(mo), encoding="utf-8")
    return new


def _canon(path: Path):
    r = json.loads(path.read_text(encoding="utf-8"))
    f = [(x["id"], x["check"], x["severity"], sorted(x["parts"]), x["summary"]) for x in r["findings"]]
    u = [(x["id"], x["check"], x["kind"], sorted(x["parts"]), sorted(x["joints"]), x["summary"]) for x in r["unknowns"]]
    return f, u, r["checked"]


def _compare(old: Path, new: Path, capsys, since=None, extra=()):
    capsys.readouterr()
    assert main(["audit", str(new), "--since", str(since or old / "old-report.json"), "--out", str(new.parent / f"{new.name}-inc.json"), "--workers", "2", *extra]) == 0
    out = json.loads(capsys.readouterr().out)
    assert main(["audit", str(new), "--out", str(new.parent / f"{new.name}-full.json"), "--workers", "2", *extra]) == 0
    fi, ui, ci = _canon(new.parent / f"{new.name}-inc.json")
    ff, uf, _ = _canon(new.parent / f"{new.name}-full.json")
    assert fi == ff and ui == uf
    return out["incremental"], ci


def _move_channel(st, mo, root):
    next(o for o in st["occurrences"] if CHANNEL in o["id"] and not o["id"].startswith("Spares Rack"))["placement"][11] += 1.5


def _lift_limit(st, mo, root):
    next(j for j in mo["joints"] if j["name"] == "Lift")["dofs"][0]["max_mm"] = 250.0


def _material(st, mo, root):
    c = next(c for c in st["components"] if "flywheel" in c["id"])
    c["bodies"][0]["material"] = "Steel"
    c["bodies"][0]["density_g_per_cm3"] = 7.85


def _team(st, mo, root):
    (root / "team.json").write_text(json.dumps({"poses": [{"name": "Start", "kind": "starting", "values": {"Lift": 0.0}}]}), encoding="utf-8")


@pytest.mark.parametrize("name, fn", [("move", _move_channel), ("limit", _lift_limit), ("material", _material)])
def test_since_equals_a_full_audit(old, capsys, name, fn):
    new = _edit(old, name, fn)
    inc, checked = _compare(old, new, capsys)
    assert inc["full"] is False and inc["carried_over"]["findings"] > 0
    assert checked["incremental"]["rerun_focus"] < checked["run"]["robot_parts"] / 4  # most of the robot is not rerun
    if name == "move":
        assert len(inc["changed"]) == 1 and CHANNEL in inc["changed"][0]
    if name == "limit":
        assert inc["joints_changed"] == ["Lift"] and inc["changed"] == []
    carried = [f for f in json.loads((new.parent / f"{new.name}-inc.json").read_text(encoding="utf-8"))["findings"] if f.get("carried_over")]
    assert len(carried) == inc["carried_over"]["findings"]


def test_since_an_old_snapshot_folder(old, capsys):
    """--since OLD_SNAPSHOT finds the report beside it (old-report.json is copied there)."""
    shutil.copy(old / "old-report.json", old / "audit-report.json")
    new = _edit(old, "move-dir", _move_channel)
    inc, _ = _compare(old, new, capsys, since=old / "old")
    assert inc["full"] is False


def test_a_changed_team_file_reruns_everything(old, capsys):
    new = _edit(old, "team", _team)
    inc, _ = _compare(old, new, capsys)
    assert inc["full"] is True and "team file" in inc["reason"]


def test_no_signatures_runs_in_full(old, tmp_path, capsys):
    rep = json.loads((old / "old-report.json").read_text(encoding="utf-8"))
    rep["checked"].pop("signatures")
    (tmp_path / "r.json").write_text(json.dumps(rep), encoding="utf-8")
    new = _edit(old, "nosig", _move_channel)
    inc, _ = _compare(old, new, capsys, since=tmp_path / "r.json")
    assert inc["full"] is True and "signatures" in inc["reason"]


def test_since_keeps_findings_that_share_parts_and_wording(tmp_path_factory, capsys):
    """The scale variant with its filler audited: many loose filler parts of one kind give findings
    with the same parts and the same sentence. Each is kept (a set comparison would hide a loss)."""
    root = tmp_path_factory.mktemp("since-scale")
    shutil.copytree(_robot_dir(tmp_path_factory, "scale-small", scale=300, unique=70) / "snapshot", root / "old")
    assert main(["audit", str(root / "old"), "--out", str(root / "old-report.json"), "--include-reference"]) == 0
    rep = json.loads((root / "old-report.json").read_text(encoding="utf-8"))
    keys = [(f["check"], tuple(f["parts"]), f["summary"]) for f in rep["findings"]]
    assert len(keys) > len(set(keys))  # the case this test is for
    new = _edit(root, "move", _move_channel)
    inc, _ = _compare(root, new, capsys, extra=["--include-reference"])
    assert inc["full"] is False


def _robot_dir(factory, name: str, **kwargs):
    """The session's shared test robot folder (the conftest helper of the same name; imported
    here by value because `conftest` resolves to another folder's module in a full run)."""
    from jig.testrobot.write import make_snapshot

    out = factory.getbasetemp() / "robots" / name
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, **kwargs)
    return out
