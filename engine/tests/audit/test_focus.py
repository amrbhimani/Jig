"""--focus on a subassembly stands for every part under it, and an audit command's errors say what
to do next even when the module that raised them did not."""

from __future__ import annotations

import json

import pytest

from jig import audit
from jig.cli import main
from jig.core import JigError
from jig.snapshot.loader import load


def test_a_subassembly_covers_every_part_under_it(faulty_dir):
    snap = load(faulty_dir / "snapshot")
    under = [o.id for o in snap.structure.occurrences if o.id.startswith("Lift:1+")]
    assert len(under) >= 5 and audit.subtree(snap, ["Lift:1"]) == sorted(["Lift:1", *under])
    r = audit.run(snap, checks=["rules"], focus=["Lift:1"], workers=1)
    assert "Lift:1+Lift Top Block:1" in r.checked["run"]["focus"]
    # the lift top block stands over the starting size: found through the subassembly's id
    assert any("Lift:1+Lift Top Block:1" in f["parts"] for f in r.findings)
    same = audit.run(snap, checks=["rules"], focus=under, workers=1)
    assert [f["summary"] for f in r.findings] == [f["summary"] for f in same.findings]


def test_an_unknown_focus_says_where_to_find_ids(faulty_dir):
    with pytest.raises(JigError) as e:
        audit.run(faulty_dir / "snapshot", checks=["rules"], focus=["Lift"])
    assert "jig snapshot measure" in e.value.data["fix"] and "find" in e.value.data["fix"]


def test_an_audit_command_error_carries_its_next_step(faulty_dir, monkeypatch, capsys):
    """An error from a module the command calls, raised without a fix, gets the table's."""
    from jig.audit.next_step import NEXT
    from jig.snapshot import loader

    def broken(path):
        raise JigError("snapshot_not_prepared", "not prepared")

    monkeypatch.setattr(loader, "load", broken)
    assert main(["audit", str(faulty_dir / "snapshot")]) == 1
    err = json.loads(capsys.readouterr().out)["error"]
    assert err["code"] == "snapshot_not_prepared" and err["fix"] == NEXT["snapshot_not_prepared"]
