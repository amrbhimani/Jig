"""`jig brief validate|freeze|diff`, `jig check`, `jig style`: one compact JSON document each."""

from __future__ import annotations

import json
import shutil

from jig.cli import main
from pipeline.defects import EXAMPLES


def _run(capsys, *argv) -> tuple[int, dict]:
    try:
        code = main(list(argv))
    except SystemExit as e:  # `jig check` with a failing result: JSON printed, exit status 1
        code = e.code
    out = capsys.readouterr().out.strip()
    assert "\n" not in out  # one compact document
    return code, json.loads(out)


def test_brief_commands(tmp_path, capsys):
    shutil.copytree(EXAMPLES / "transfer-fin", tmp_path / "tf")
    bp = tmp_path / "tf" / "brief.json"
    code, doc = _run(capsys, "brief", "validate", str(bp))
    assert code == 0 and doc["requirements"] == 11 and doc["by_stage"] == {"part": 7, "fit": 1, "physics": 3}

    code, doc = _run(capsys, "brief", "freeze", str(bp), "--by", "user", "--on", "2026-12-15")
    assert code == 0 and doc["version"] == 1 and doc["changed"]

    raw = json.loads(bp.read_text(encoding="utf-8"))
    raw["requirements"][0]["size_mm"] = [6, 3, 40]
    bp.write_text(json.dumps(raw), encoding="utf-8")
    code, doc = _run(capsys, "brief", "diff", str(bp))  # against the last approved version
    assert code == 0 and doc["rerun"] == ["R1"] and doc["stages"] == ["part"]

    code, doc = _run(capsys, "check", str(bp), "--parts", str(bp.parent / "parts"), "--stage", "part")
    assert code == 1 and doc["error"]["code"] == "brief_changed_without_approval"

    raw["requirements"][0]["text"] = 42
    bp.write_text(json.dumps(raw), encoding="utf-8")
    code, doc = _run(capsys, "brief", "validate", str(bp))
    assert code == 1 and doc["error"]["code"] == "brief_invalid"
    assert doc["error"]["problems"][0]["where"].startswith("requirements[0] (R1, bounding_box)")


def test_check_part_and_fit_stages(tmp_path, capsys, snapshot_dir):
    shutil.copytree(EXAMPLES / "transfer-fin", tmp_path / "tf")
    bp = tmp_path / "tf" / "brief.json"
    _run(capsys, "brief", "freeze", str(bp), "--by", "user")
    parts = str(bp.parent / "parts")
    code, doc = _run(capsys, "check", str(bp), "--parts", parts, "--stage", "part", "--run-dir", str(tmp_path / "run"))
    assert code == 0 and doc["ok"] and doc["status"] == "pass" and doc["stages"]["part"]["counts"]["pass"] == 7
    assert (tmp_path / "run" / "stage-part.json").is_file()

    # the fit stage on the real audit, then the short result an agent reads
    code, doc = _run(capsys, "check", str(bp), "--parts", parts, "--stage", "fit", "--snapshot", str(snapshot_dir),
                     "--run-dir", str(tmp_path / "run"))
    assert code == 0 and doc["status"] == "pass"
    short = json.loads((tmp_path / "run" / "stage-fit.json").read_text(encoding="utf-8"))
    assert short["checks"]["R2"] == "pass" and short["detail"] == "stage-fit.detail.json"
    (t,) = [t for t in short["tightest"] if t["id"] == "R2"]
    assert t["what"] == "closest clearance to a part that moves against it" and t["value"] > t["limit"] == 3.0
    full = json.loads((tmp_path / "run" / "stage-fit.detail.json").read_text(encoding="utf-8"))
    r2 = next(c for c in full["checks"] if c["id"] == "R2")
    assert r2["measured"]["closest"]["clearance_mm"] == t["value"]


def test_style_command(capsys, snapshot_dir, tmp_path):
    code, doc = _run(capsys, "style", str(snapshot_dir))
    assert code == 0 and doc["profile"]["hole_grid"]["pitch_mm"] == 8.0


def test_a_failing_check_exits_1_with_its_short_json(tmp_path, capsys):
    from jig.mcp.engine import Engine
    from jig.mcp.tools import discover_tools
    from pipeline.defects import BY_NAME, make_case

    bp = make_case("rail-sensor-mount", tmp_path / "c", BY_NAME["param_not_driving"])
    _run(capsys, "brief", "freeze", str(bp), "--by", "user")
    args = ("check", str(bp), "--parts", str(bp.parent / "parts"), "--stage", "part")
    code, doc = _run(capsys, *args, "--run-dir", str(tmp_path / "r1"))
    assert code == 1 and doc["ok"] is False and doc["status"] == "fail"
    assert [f["id"] for f in doc["failures"]] == ["R4"] and "hole_d" in doc["next_failure"]
    # the short reply: counts, not lists; the whole summary is a file away (or --full)
    assert "rerun" not in doc and doc["rerun_count"] > 0 and doc["summary"].endswith("summary.json")
    assert len(json.dumps(doc)) < 1500
    code, full = _run(capsys, *args, "--run-dir", str(tmp_path / "r2"), "--full")
    assert code == 1 and "rerun" in full and "loops" in full
    # through MCP: the same failure is a result (not a tool error), and nothing reaches stdout
    engine = Engine()
    tool = {t.name: t for t in discover_tools(engine.parser)}["check"]
    out, is_error = engine.call(tool, {"brief": str(bp), "parts": str(bp.parent / "parts"), "stage": "part",
                                       "run_dir": str(tmp_path / "r3")})
    assert not is_error and out["status"] == "fail" and out["ok"] is False
    assert capsys.readouterr().out == ""
