"""Every `jig` command and MCP tool ends with coded JSON with a `fix`, never a traceback, and never
prints NaN or Infinity. JIG_DEBUG=1 shows the original exception, so real bugs are not hidden.

The command-line cases are faults found by running every command with bad input (a file that is
not UTF-8, a lock file that is not JSON, a run folder that is a file, a junk .brep, a number that
overflows, a snapshot whose manifest is a list), run through jig.cli.main as a user would."""

from __future__ import annotations

import ast
import json
import shutil
from pathlib import Path

import pytest

import jig
from jig.cli import main
from jig.core import JigError, emit
from jig.errors import as_error, finite, fix_for

ENGINE = Path(__file__).resolve().parents[1]
SRC = Path(jig.__file__).parent
PART = ENGINE / "examples" / "parts" / "spacer.yaml"
BRIEF = ENGINE / "examples" / "briefs" / "rail-sensor-mount"
DYNAMIC = {"fusion/config.py", "fusion/writer.py"}  # codes built at run time (bad_<what>_config) or passed on with their fix


def _codes_without_fix():
    out = {}
    for f in sorted(SRC.rglob("*.py")):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", None)) == "JigError" and n.args:
                if not isinstance(n.args[0], ast.Constant):
                    continue
                kws = {k.arg for k in n.keywords}
                if "fix" not in kws and None not in kws:
                    out.setdefault(n.args[0].value, f"{f.relative_to(SRC)}:{n.lineno}")
    return out


def test_every_code_raised_without_a_fix_has_one_in_a_table():
    missing = {c: where for c, where in _codes_without_fix().items() if not fix_for(c)}
    assert not missing, f"add a fix for these codes to jig.errors.FIXES: {missing}"
    assert fix_for("bad_team_config")  # built at run time


def test_as_error_codes():
    cases = [
        (FileNotFoundError(2, "No such file or directory", "/x/y"), "file_not_found"),
        (IsADirectoryError(21, "Is a directory", "/x"), "is_a_folder"),
        (NotADirectoryError(20, "Not a directory", "/x/f/y"), "not_a_folder"),
        (PermissionError(13, "Permission denied", "/x"), "permission_denied"),
        (FileExistsError(17, "File exists", "/x"), "file_exists"),
        (OSError(28, "No space left on device"), "disk_full"),
        (OSError("odd"), "os_error"),
        (UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"), "not_utf8"),
        (json.JSONDecodeError("Expecting value", "", 0), "bad_json"),
        (OverflowError("Result too large"), "number_out_of_range"),
        (ZeroDivisionError("division by zero"), "number_out_of_range"),
        (MemoryError(), "out_of_memory"),
        (ValueError("Could not import /x/j.brep"), "file_unreadable"),
        (KeyError("zz"), "internal_error"),
        (JigError("bad_option", "nope"), "bad_option"),
    ]
    for exc, code in cases:
        e = as_error(exc, command="x")
        assert e.code == code, (exc, e.code)
        assert e.data["fix"], code
    assert as_error(FileNotFoundError(2, "No such file or directory", "/x/y")).data["path"] == "/x/y"
    kept = as_error(JigError("bad_option", "nope", fix="mine"))
    assert kept.data["fix"] == "mine"


def test_nan_and_infinity_never_printed(capsys):
    emit({"ok": True, "a": float("nan"), "b": [1.0, float("inf")], "c": {"d": -float("inf")}})
    doc = json.loads(capsys.readouterr().out)  # json.loads accepts NaN: check the text too
    assert doc == {"ok": True, "a": None, "b": [1.0, None], "c": {"d": None}, "not_finite": ["a", "b[1]", "c.d"]}
    emit({"x": 1.5})
    assert capsys.readouterr().out.strip() == '{"x":1.5}'
    assert finite([float("nan")]) == [None]


def _run(argv, capsys, code=1):
    assert main([str(a) for a in argv]) == code
    out = capsys.readouterr().out
    assert "NaN" not in out and "Infinity" not in out and "Traceback" not in out
    return json.loads(out)


def _err(doc, code):
    assert doc["ok"] is False and doc["error"]["code"] == code, doc
    assert doc["error"]["fix"], doc
    return doc["error"]


def test_a_file_that_is_not_utf8(tmp_path, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_bytes(b"\xff\xfe\x00")
    _err(_run(["build", bad], capsys), "not_utf8")
    _err(_run(["brief", "validate", bad], capsys), "not_utf8")


def test_a_lock_file_that_is_not_json(tmp_path, capsys):
    case = tmp_path / "case"
    shutil.copytree(BRIEF, case)
    (case / "brief.lock.json").write_text("{x", encoding="utf-8")
    _err(_run(["brief", "freeze", case / "brief.json", "--by", "user", "--on", "2026-12-21"], capsys), "bad_json")


def test_a_run_folder_that_is_a_file(tmp_path, capsys):
    case = tmp_path / "case"
    shutil.copytree(BRIEF, case)
    assert main(["brief", "freeze", str(case / "brief.json"), "--by", "user", "--on", "2026-12-21"]) == 0
    capsys.readouterr()
    run = tmp_path / "run"
    run.write_text("", encoding="utf-8")
    e = _err(_run(["check", case / "brief.json", "--parts", case / "parts", "--run-dir", run], capsys), "file_exists")
    assert e["path"] and e["where"]


def test_a_junk_brep(tmp_path, capsys):
    junk = tmp_path / "j.brep"
    junk.write_text("not a brep", encoding="utf-8")
    _err(_run(["measure", junk], capsys), "file_unreadable")


def test_numbers_too_big(capsys):
    e = _err(_run(["physics", "run", "section_round", "--json", '{"diameter_mm": 1e308}'], capsys), "number_out_of_range")
    assert "Overflow" in e["message"]
    doc = _run(["physics", "run", "section_rectangle", "--json", '{"width_mm": 1e308, "height_mm": 10}'], capsys, code=0)
    assert doc["not_finite"]  # printed as null, and said where


def test_a_snapshot_whose_manifest_is_a_list(tmp_path, capsys):
    snap = tmp_path / "snap"
    snap.mkdir()
    (snap / "manifest.json").write_text("[]", encoding="utf-8")
    e = _err(_run(["snapshot", "info", snap], capsys), "internal_error")
    assert e["where"] and "JIG_DEBUG" in e["fix"]


def test_debug_shows_the_original(tmp_path, monkeypatch, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_bytes(b"\xff\xfe\x00")
    monkeypatch.setenv("JIG_DEBUG", "1")
    with pytest.raises(UnicodeDecodeError):
        main(["build", str(bad)])
    monkeypatch.setenv("JIG_DEBUG", "0")
    _err(_run(["build", bad], capsys), "not_utf8")


def test_the_mcp_engine_does_the_same(tmp_path, monkeypatch):
    from jig.cli import _build_parser
    from jig.mcp.engine import Engine
    from jig.mcp.tools import discover_tools

    parser = _build_parser()
    tools = {t.name: t for t in discover_tools(parser)}
    engine = Engine(parser)
    bad = tmp_path / "bad.yaml"
    bad.write_bytes(b"\xff\xfe\x00")
    out, is_err = engine.call(tools["build"], {"part": str(bad)})
    assert is_err and out["error"]["code"] == "not_utf8" and out["error"]["fix"] and "traceback" not in out["error"]
    out, is_err = engine.call(tools["physics_run"], {"calc": "section_rectangle", "json": '{"width_mm": 1e308, "height_mm": 10}'})
    assert not is_err and out["not_finite"] and "NaN" not in json.dumps(out) and "Infinity" not in json.dumps(out)
    out, is_err = engine.call(tools["measure"], {"file": str(PART), "density": "x"})
    assert is_err and out["error"]["fix"]
    monkeypatch.setenv("JIG_DEBUG", "1")
    out, is_err = engine.call(tools["build"], {"part": str(bad)})
    assert is_err and out["error"]["code"] == "not_utf8" and "UnicodeDecodeError" in "".join(out["error"]["traceback"])


def _subcommands(parser):
    import argparse

    for a in parser._actions:
        if isinstance(a, argparse._SubParsersAction):
            return a.choices
    return {}


def test_every_fix_names_files_and_commands_that_exist():
    """A wrong fix line is worse than none: every docs/ or plugin/ path a fix names exists, and every
    `jig ...` it names is a real command (and sub-command)."""
    import re

    from jig.audit.next_step import NEXT
    from jig.cli import _build_parser
    from jig.errors import FIXES

    repo = ENGINE.parent
    top = _subcommands(_build_parser())
    bad = []
    for table, fixes in (("FIXES", FIXES), ("NEXT", NEXT)):
        for code, fix in fixes.items():
            for path in re.findall(r"\b((?:docs|plugin)/[\w./-]*\w)", fix):
                if not (repo / path).exists():
                    bad.append(f"{table}[{code}]: no file {path}")
            for cmd in re.findall(r"`jig ([^`]*)`", fix):
                words = cmd.split()
                if not words or words[0].startswith("<"):
                    continue
                sub = top.get(words[0])
                if sub is None:
                    bad.append(f"{table}[{code}]: no command jig {words[0]}")
                    continue
                inner = _subcommands(sub)
                if inner and len(words) > 1 and not words[1].startswith(("-", "<")) and words[1] not in inner:
                    bad.append(f"{table}[{code}]: no command jig {words[0]} {words[1]}")
    assert not bad, bad


def test_the_part_file_fixes_name_the_real_field():
    from jig.errors import FIXES
    from jig.part.schema import FORMAT_VERSION

    assert f"jig_part to {FORMAT_VERSION}" in FIXES["bad_version"]
    assert f"jig_part: {FORMAT_VERSION}" in FIXES["bad_part"] and "name, params and features" in FIXES["bad_part"]
