"""Tool definitions come from argparse, so a command added later becomes a tool with no change here."""

import argparse
import json

import pytest

from jig.core import JigError
from jig.mcp import Engine, discover_tools


def _parser():
    """A stand-in for a later module's commands: nested sub-commands, every kind of argument."""
    p = argparse.ArgumentParser(prog="jig")
    sub = p.add_subparsers(dest="command")
    a = sub.add_parser("audit", help="find clashes and tight clearances in a robot snapshot")
    a.add_argument("snapshot", help="snapshot folder")
    a.add_argument("--floor-mm", type=float, default=3.0, help="clearance floor in mm")
    a.add_argument("--checks", nargs="+", choices=["interference", "motion"], help="which checks")
    a.add_argument("--focus", action="append", metavar="OCC_ID", help="only findings with this part")
    a.add_argument("--pictures", action="store_true", help="write one picture per finding")
    a.add_argument("--limit", type=int, required=True, help="most findings to return")
    a.set_defaults(func=lambda args: {"ok": True, "snapshot": args.snapshot, "floor_mm": args.floor_mm,
                                      "checks": args.checks, "focus": args.focus,
                                      "pictures": args.pictures, "limit": args.limit, "x": 1 / 3})
    s = sub.add_parser("style", help="style profile")
    ss = s.add_subparsers(dest="sub")
    e = ss.add_parser("extract", help="extract the robot's style profile")
    e.add_argument("dir")
    e.set_defaults(func=lambda args: (_ for _ in ()).throw(JigError("no_snapshot", "no snapshot",
                                                                         dir_=args.dir)))
    b = ss.add_parser("boom", help="always crashes")
    b.set_defaults(func=lambda args: 1 / 0)
    sub.add_parser("mcp", help="the server itself").set_defaults(func=lambda a: None)
    return p


def test_tools_follow_argparse():
    tools = {t.name: t for t in discover_tools(_parser())}
    assert set(tools) == {"audit", "style_extract", "style_boom"}  # "mcp" is not a tool
    audit = tools["audit"]
    assert audit.description.startswith("Find clashes")
    assert "compact JSON" in audit.description
    schema = audit.input_schema()
    props = schema["properties"]
    assert schema["required"] == ["snapshot", "limit"]
    assert props["floor_mm"] == {"type": "number", "default": 3.0, "description": "clearance floor in mm"}
    assert props["checks"]["type"] == "array"
    assert props["checks"]["items"]["enum"] == ["interference", "motion"]
    assert props["focus"]["type"] == "array" and "OCC_ID" in props["focus"]["description"]
    assert props["pictures"]["type"] == "boolean"
    assert props["limit"]["type"] == "integer"
    assert props["include_images"]["type"] == "boolean"


def test_argv_round_trip_through_the_real_parser():
    parser = _parser()
    tool = {t.name: t for t in discover_tools(parser)}["audit"]
    engine = Engine(parser)
    engine._installed = True  # no kernel needed for this parser
    out, err = engine.call(tool, {"snapshot": "-odd-name", "floor_mm": -1.5, "checks": ["motion"],
                                  "focus": ["a", "b"], "pictures": True, "limit": 3})
    assert not err
    assert out == {"ok": True, "snapshot": "-odd-name", "floor_mm": -1.5, "checks": ["motion"],
                   "focus": ["a", "b"], "pictures": True, "limit": 3, "x": 0.3333}


def test_errors_are_results_not_crashes():
    parser = _parser()
    tools = {t.name: t for t in discover_tools(parser)}
    engine = Engine(parser)
    engine._installed = True
    out, err = engine.call(tools["style_extract"], {"dir": "x"})
    assert err and out["error"]["code"] == "no_snapshot"
    out, err = engine.call(tools["style_boom"], {})
    assert err and out["error"]["code"] == "internal_error"
    assert "ZeroDivisionError" in out["error"]["message"]
    out, err = engine.call(tools["audit"], {"snapshot": "s"})
    assert err and out["error"]["code"] == "bad_arguments" and out["error"]["missing"] == "limit"
    out, err = engine.call(tools["audit"], {"snapshot": "s", "limit": 1, "checks": ["nope"]})
    assert err and out["error"]["code"] == "bad_arguments" and "invalid choice" in out["error"]["message"]
    out, err = engine.call(tools["audit"], {"snapshot": "s", "limit": 1, "colour": "red"})
    assert err and out["error"]["unknown"] == ["colour"]
    json.dumps(out)
    assert engine.calls == 5 and engine.failed_calls == 5


def test_real_commands_all_have_tools():
    names = {t.name for t in discover_tools()}
    for want in ("build", "measure", "render", "export", "physics_run", "fusion_script",
                 "snapshot_info", "testrobot_make"):
        assert want in names
    assert "mcp" not in names
    for t in discover_tools():
        s = t.input_schema()
        assert s["type"] == "object" and len(t.description) > 40, t.name


def test_unknown_argument_message():
    tool = {t.name: t for t in discover_tools(_parser())}["audit"]
    with pytest.raises(JigError) as e:
        tool.argv({"snapshot": "s", "limit": 1, "nope": 2})
    assert e.value.code == "bad_arguments"
