"""Every error `jig check`, `jig brief` and `jig audit` can end with says what to do next (`fix`)."""

from __future__ import annotations

import ast
import json
import shutil
from pathlib import Path

import pytest

from jig.cli import main
from pipeline.defects import EXAMPLES

SRC = Path(__file__).parents[2] / "src" / "jig"


def _err(capsys, *argv) -> dict:
    assert main([str(a) for a in argv]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False
    e = out["error"]
    assert isinstance(e.get("fix"), str) and len(e["fix"]) > 10, e
    return e


@pytest.fixture
def example(tmp_path):
    shutil.copytree(EXAMPLES / "rail-sensor-mount", tmp_path / "b")
    return tmp_path / "b"


def test_brief_errors(capsys, example, tmp_path):
    b = example / "brief.json"
    assert _err(capsys, "brief", "validate", tmp_path / "nope.json")["code"] == "file_not_found"
    (tmp_path / "bad.json").write_text("{nope", encoding="utf-8")
    e = _err(capsys, "brief", "validate", tmp_path / "bad.json")
    assert e["code"] == "brief_invalid" and "line 1" in e["fix"]
    (tmp_path / "list.json").write_text("[]", encoding="utf-8")
    assert _err(capsys, "brief", "validate", tmp_path / "list.json")["code"] == "brief_invalid"
    raw = json.loads(b.read_text(encoding="utf-8"))
    raw["requirements"][0]["part"] = "no-such-part"
    (tmp_path / "wrong.json").write_text(json.dumps(raw), encoding="utf-8")
    e = _err(capsys, "brief", "validate", tmp_path / "wrong.json")
    assert e["code"] == "brief_invalid" and all(p.get("fix") for p in e["problems"])
    assert _err(capsys, "brief", "freeze", tmp_path / "wrong.json", "--by", "user")["code"] == "brief_invalid"
    assert _err(capsys, "brief", "diff", b)["code"] == "brief_not_approved"


def test_check_errors(capsys, example, tmp_path, snapshot_dir):
    b, parts = example / "brief.json", example / "parts"
    e = _err(capsys, "check", b, "--parts", parts, "--stage", "part")
    assert e["code"] == "brief_not_approved" and "jig brief freeze" in e["fix"]
    assert main(["brief", "freeze", str(b), "--by", "user"]) == 0
    capsys.readouterr()
    raw = json.loads(b.read_text(encoding="utf-8"))
    raw["requirements"][1]["max_mm3"] = 13000
    b.write_text(json.dumps(raw), encoding="utf-8")
    e = _err(capsys, "check", b, "--parts", parts, "--stage", "part")
    assert e["code"] == "brief_changed_without_approval" and "jig brief diff" in e["fix"]
    assert main(["brief", "freeze", str(b), "--by", "user"]) == 0
    capsys.readouterr()
    e = _err(capsys, "check", b, "--parts", parts, "--stage", "fit", "--snapshot", tmp_path / "no-robot")
    assert e["code"] == "snapshot_not_found"
    (tmp_path / "empty").mkdir()
    assert _err(capsys, "check", b, "--parts", parts, "--stage", "fit", "--snapshot", tmp_path / "empty")["code"] == "not_a_snapshot"
    # a new part attached to an occurrence the robot does not have
    raw = json.loads(b.read_text(encoding="utf-8"))
    raw["parts"][0]["placement"]["attach_to"] = "Chassis:1+Nothing:1"
    for r in raw["requirements"]:
        if r.get("occurrence", "").endswith(":1") and r.get("part") == raw["parts"][0]["id"]:
            r["occurrence"] = "Chassis:1+Nothing:1"
    b.write_text(json.dumps(raw), encoding="utf-8")
    assert main(["brief", "freeze", str(b), "--by", "user"]) == 0
    capsys.readouterr()
    code = main(["check", str(b), "--parts", str(parts), "--stage", "fit", "--snapshot", str(snapshot_dir), "--run-dir", str(tmp_path / "r")])
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"]["code"] == "unknown_occurrence" and "snapshot info" in out["error"]["fix"]


def test_audit_errors(capsys, tmp_path, snapshot_dir):
    assert _err(capsys, "audit", tmp_path / "nope")["code"] == "snapshot_not_found"
    (tmp_path / "empty").mkdir()
    assert _err(capsys, "audit", tmp_path / "empty")["code"] == "not_a_snapshot"
    assert _err(capsys, "audit", snapshot_dir, "extra")["code"] == "bad_arguments"
    assert _err(capsys, "audit", snapshot_dir, "--checks", "bogus")["code"] == "unknown_check"
    assert _err(capsys, "audit", snapshot_dir, "--checks", "interference", "--floor-mm", "-1")["code"] == "bad_option"
    assert _err(capsys, "audit", snapshot_dir, "--checks", "interference", "--focus", "Nothing:1")["code"] == "unknown_occurrence"
    assert _err(capsys, "audit", "score", tmp_path / "a.json", tmp_path / "b.json")["code"] == "file_not_found"
    assert _err(capsys, "audit", "score", tmp_path / "a.json")["code"] == "bad_arguments"


def test_every_error_raised_in_audit_and_pipeline_has_a_fix():
    """Static: each JigError(...) in jig.audit and jig.pipeline names a fix (or problems, each with
    its own fix)."""
    missing = []
    for d in ("audit", "pipeline"):
        for f in sorted((SRC / d).rglob("*.py")):
            tree = ast.parse(f.read_text(encoding="utf-8"))
            for n in ast.walk(tree):
                if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", None)) == "JigError":
                    kws = {k.arg for k in n.keywords}
                    if "fix" not in kws:
                        missing.append(f"{f.relative_to(SRC)}:{n.lineno}")
    assert missing == []
