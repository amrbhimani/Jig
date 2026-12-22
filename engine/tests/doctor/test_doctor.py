"""`jig doctor` in the engine, and the standalone copy in scripts/ kept identical."""

import json
from pathlib import Path

from jig.cli import main

ROOT = Path(__file__).resolve().parents[3]


def test_the_standalone_copy_is_the_same_file():
    engine = ROOT / "engine" / "src" / "jig" / "doctor" / "checks.py"
    assert (ROOT / "scripts" / "jig_doctor.py").read_text(encoding="utf-8") == engine.read_text(encoding="utf-8"), \
        "copy engine/src/jig/doctor/checks.py over scripts/jig_doctor.py"


def test_jig_doctor_reports_every_check(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    try:
        code = main(["doctor", "--skip-mcp"])
    except SystemExit as e:  # a failing check (say, too little memory on this machine): JSON printed, exit 1
        code = e.code
    doc = json.loads(capsys.readouterr().out)
    names = [c["check"] for c in doc["checks"]]
    assert {"system", "uv", "engine", "kernel", "memory", "disk"} <= set(names), names
    assert all(c["status"] in ("ok", "warn", "fail") for c in doc["checks"])
    assert all(c.get("fix") for c in doc["checks"] if c["status"] == "fail")
    assert code == (0 if doc["ok"] else 1)
