"""The short results: deciding numbers and the tightest margins."""

from jig.pipeline.results import headline, stage_summary


def _tool(clear, blocked=()):
    return {"id": "R10", "kind": "tool_access", "status": "pass",
            "measured": {"screws": [{"screw": "B1", "clear_length_mm": clear, "blocked_by": list(blocked)}]},
            "limit": {"driver_length_mm": {"B1": 30.0}}}


def test_clear_driver_path_is_not_a_tight_margin():
    h = headline(_tool(30.0))
    assert h["value"] == 30.0 and h["margin_ratio"] is None
    blocked = headline(_tool(24.0, ["Deck"]))
    assert blocked["margin_ratio"] < 0


def test_tightest_ranks_by_room_left():
    clr = {"id": "R2", "kind": "clearance", "status": "pass", "measured": {"closest": {"clearance_mm": 3.3, "parts": ["a", "b"], "pose": {}}},
           "limit": {"min_mm": 3.0}}
    vol = {"id": "R7", "kind": "volume_range", "status": "pass", "measured": {"volume_mm3": 6000}, "limit": {"min_mm3": 5350, "max_mm3": 6550}}
    s = stage_summary("fit", [_tool(30.0), clr, vol], status="pass", counts={"pass": 3}, rerun=[], time_s=1.0)
    assert [t["id"] for t in s["tightest"]] == ["R2", "R7"]
    assert s["tightest"][0]["value"] == 3.3 and "not_passed" not in s  # only when something did not pass
