"""The worked example in docs/brief-format.md is a valid brief, and what the doc says about its
edit is what diff_briefs computes."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from jig.pipeline.brief import validate_data
from jig.pipeline.impact import diff_briefs

DOC = Path(__file__).resolve().parents[3] / "docs" / "brief-format.md"


def _example() -> dict:
    blocks = re.findall(r"```json\n(.*?)```", DOC.read_text(encoding="utf-8"), re.DOTALL)
    assert len(blocks) == 1
    return json.loads(blocks[0])


def test_worked_example_validates():
    b = validate_data(_example())
    assert [p.id for p in b.parts] == ["pulley-a", "pulley-b", "belt-ab", "trim-gauge"]
    assert len(b.requirements) == 18


def test_worked_example_edit_reaches_only_the_belt():
    old = _example()
    new = copy.deepcopy(old)
    next(p for p in new["parts"] if p["id"] == "belt-ab")["params"]["fin_len"] = 35
    d = diff_briefs(old, new)
    assert d["rerun"] == ["R11", "R12", "R13", "R14", "R15", "R16", "style:belt-ab"]
    assert d["rebuild_parts"] == ["belt-ab"]
