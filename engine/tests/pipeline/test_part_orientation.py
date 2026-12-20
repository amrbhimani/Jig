"""A part file's own print_orientation is used by the part checks (bed fit, print orientation)
when the brief part gives none; with neither, those checks are unknown, never passed."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from jig.pipeline.brief import freeze
from jig.pipeline.runner import run

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "briefs" / "rail-sensor-mount"


def _case(tmp_path, part_file_orientation: str | None) -> dict:
    root = tmp_path / "case"
    shutil.copytree(EXAMPLE, root)
    raw = json.loads((root / "brief.json").read_text(encoding="utf-8"))
    part = next(p for p in raw["parts"] if p["id"] == "sensor-bracket")
    part.pop("print_orientation")
    raw["requirements"] = [r for r in raw["requirements"] if r["id"] in ("R6", "R7")]
    raw["interfaces"] = []
    (root / "brief.json").write_text(json.dumps(raw), encoding="utf-8")
    f = root / "parts" / "sensor-bracket.yaml"
    if part_file_orientation:
        f.write_text(f.read_text(encoding="utf-8").replace("material: bambu_petg_basic", f"material: bambu_petg_basic\nprint_orientation: {part_file_orientation}", 1), encoding="utf-8")
    freeze(root / "brief.json", approved_by="user", approved_on="2026-12-15")
    run(root / "brief.json", root / "parts", run_dir=root / "run", stages=("part",))
    checks = json.loads((root / "run" / "stage-part.detail.json").read_text(encoding="utf-8"))["checks"]
    return {c["id"]: c for c in checks}


def test_part_file_orientation_is_used(tmp_path):
    c = _case(tmp_path, "{bed_normal: [0, 0, -1]}")
    assert c["R6"]["status"] == "pass" and c["R6"]["measured"]["orientation_from"] == "part file"
    assert c["R7"]["status"] == "pass" and c["R7"]["measured"]["orientation_from"] == "part file"


def test_no_orientation_anywhere_is_unknown(tmp_path):
    c = _case(tmp_path, None)
    for k in ("R6", "R7"):
        assert c[k]["status"] == "unknown", c[k]
        assert "no print orientation" in c[k]["message"] and "part file" in c[k]["fix"]
