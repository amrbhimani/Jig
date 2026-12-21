"""`jig snapshot poses` and `jig snapshot differs` answer about a snapshot: on a folder that is
missing, empty, a file or not a snapshot they fail with a fix, never "ok" with an empty list."""

from __future__ import annotations

import json

import pytest

from jig.cli import main


def _run(capsys, *argv):
    code = main([str(a) for a in argv])
    return code, json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("kind", ["missing", "empty", "file", "other"])
@pytest.mark.parametrize("argv", [("poses", "{d}"), ("poses", "{d}", "remove", "Up"), ("differs", "{d}"), ("differs", "{d}", "x:1", "--clear")],
                         ids=["poses", "poses remove", "differs", "differs clear"])
def test_not_a_snapshot_is_an_error(tmp_path, capsys, kind, argv):
    d = tmp_path / "d"
    if kind == "empty":
        d.mkdir()
    elif kind == "file":
        d.write_text("", encoding="utf-8")
    elif kind == "other":
        d.mkdir()
        (d / "notes.txt").write_text("hello", encoding="utf-8")
    args = [a.replace("{d}", str(d)) for a in argv]
    code, r = _run(capsys, "snapshot", *args)
    assert code == 1 and r["ok"] is False, r
    assert r["error"]["code"] in ("snapshot_not_found", "not_a_snapshot") and r["error"]["fix"]
    assert not (tmp_path / "d" / "team.json").exists()


def test_a_snapshot_still_lists(clean_dir, capsys):
    code, r = _run(capsys, "snapshot", "poses", clean_dir / "snapshot")
    assert code == 0 and r["ok"] and isinstance(r["poses"], list)
    code, r = _run(capsys, "snapshot", "differs", clean_dir / "snapshot")
    assert code == 0 and r["ok"] and isinstance(r["differs"], list)
