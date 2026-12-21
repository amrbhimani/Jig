"""The version a save reports is the one that exists after it (plugin Run B: the placement said 1,
the copy then opened as 2). Fusion's save returns before the new version exists; the fake document
changes its version only while the event loop runs, as Fusion's does."""

from __future__ import annotations

import json
from types import SimpleNamespace as NS

import pytest

from fusion import fakefusion as ff
from jig.fusion import place
from jig.fusion.place import _saved_version
from jig.testrobot import fusion as testrobot


class Clock:
    """time, without waiting: sleep moves the clock."""

    def __init__(self):
        self.t = 100.0

    def time(self):
        return self.t

    def sleep(self, s):
        self.t += s


def _open(monkeypatch, runtime=place.RUNTIME):
    proj = ff.project(tree={"test-robot": ["Robot - Jig copy"]})
    app = ff.app(projects=[proj], active=(proj, "test-robot", "Robot - Jig copy"), modified=True)
    g = ff.load_runtime(monkeypatch, runtime, app)
    g["time"] = Clock()
    return g, app.activeDocument


def _place(g, doc, monkeypatch, mode="place"):
    """Placer.run with the work on geometry left out: guard, save, version, close and report."""
    p = g["Placer"]({"copy_name": doc.name, "mode": mode, "interference": {"new": []}, "save_description": "placed"})

    def guard():
        p.doc, p.df = doc, doc.dataFile

    p.guard, p.place, p.remove_occurrences = guard, lambda: None, list
    p.check_placements = p.check_motion = list
    printed = []
    g["print"] = printed.append
    p.run()
    return json.loads(printed[-1].split(" ", 1)[1])


def test_placement_reports_the_version_after_the_save(monkeypatch):
    g, doc = _open(monkeypatch)
    df = doc.dataFile
    out = _place(g, doc, monkeypatch)
    assert df.latestVersionNumber == 2
    assert out["saved"] and out["version"] == 2 and out["version_before_save"] == 1 and "version_note" not in out
    assert out["closed"] and _saved_version(out) == {"saved_version": 2}


def test_placement_says_unknown_when_fusion_gives_no_new_version(monkeypatch):
    g, doc = _open(monkeypatch)
    doc.upload_ticks = None
    out = _place(g, doc, monkeypatch)
    assert out["ok"] and out["saved"] and out["closed"] and out["version"] is None
    assert out["version_note"].startswith("version after save: unknown")
    assert g["time"].t - 100.0 == pytest.approx(g["SAVE_WAIT_S"], abs=0.2)
    assert _saved_version(out) == {"saved_version": None, "saved_version_note": out["version_note"]}


def test_a_number_still_being_processed_is_not_reported(monkeypatch):
    g, _doc = _open(monkeypatch)
    doc = NS(dataFile=NS(latestVersionNumber=2, isComplete=False))
    assert g["version_after_save"](doc, 1, 100.0)["version"] is None


def test_the_wait_stops_short_of_the_call_limit_and_never_raises(monkeypatch):
    g, _doc = _open(monkeypatch)

    class Gone:
        @property
        def dataFile(self):
            raise RuntimeError("no data file")

    out = g["version_after_save"](Gone(), 1, 100.0 - 48.0)  # 48 s of the script already used
    assert out["version"] is None and "no data file" in out["version_note"]
    assert g["time"].t - 100.0 == pytest.approx(g["SCRIPT_LIMIT_S"] - 48.0, abs=0.2)


def test_compare_does_not_repeat_the_wrong_number_of_an_older_script():
    old = _saved_version({"ok": True, "saved": True, "version": 1})
    assert old["saved_version"] is None and "unknown" in old["saved_version_note"]
    assert _saved_version({"ok": True})["saved_version_note"] == "nothing was saved"


@pytest.mark.parametrize("case, before, after", [("changed", 1, 2), ("unchanged", 1, 1), ("new", 0, 1)])
def test_test_robot_build_reports_the_version_after_the_save(monkeypatch, case, before, after):
    g, doc = _open(monkeypatch, testrobot.RUNTIME)
    b = g["Builder"].__new__(g["Builder"])
    b.doc, b.t0, b.saved, b.plan, b.folder = doc, 100.0, None, {"doc_name": "New robot"}, doc.dataFile.parentFolder
    if case == "unchanged":
        doc.isModified = False
    if case == "new":
        doc.dataFile = None
    b.save("stage")
    assert b.saved == {"version": after, "version_before_save": before}


def test_the_written_scripts_carry_the_helper():
    text = testrobot.script_text({"stage": "close"})
    assert "def version_after_save(" in text and text.index("def version_after_save(") < text.index("PLAN = ")
