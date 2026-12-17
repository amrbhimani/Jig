"""The test-robot builder never leaves a modified document open (Fusion's autosave would write a
recovery file, and its dialog blocks every MCP call): it refuses to start while one is open, opens
the document a later stage needs, and closes what it made or opened, unsaved on any error."""

from __future__ import annotations

import sys
import types
from types import SimpleNamespace as NS

import pytest

from fusion import fakefusion as ff
from jig.testrobot import fusion as tfusion


def _builder(monkeypatch, app, plan):
    adsk = types.ModuleType("adsk")
    adsk.core = types.ModuleType("adsk.core")
    adsk.fusion = types.ModuleType("adsk.fusion")
    adsk.core.Application = NS(get=lambda: app)
    adsk.core.DocumentTypes = NS(FusionDesignDocumentType=1)
    adsk.fusion.TemporaryBRepManager = NS(get=lambda: None)
    adsk.fusion.Design = NS(cast=lambda x: x)
    for k, v in (("adsk", adsk), ("adsk.core", adsk.core), ("adsk.fusion", adsk.fusion)):
        monkeypatch.setitem(sys.modules, k, v)
    g = {"__name__": "testrobot_script"}
    exec(compile(tfusion.RUNTIME.read_text(), str(tfusion.RUNTIME), "exec"), g)  # noqa: S102 - the Fusion runtime, against fakes
    b = g["Builder"](plan)
    proj = app.data.activeHub.dataProjects.item(0)
    folder = proj.rootFolder.dataFolders.itemByName("test-robot")

    def guard():
        b.proj, b.folder = proj, folder
        return proj, folder

    b.guard = guard
    return b


def _app(**kw):
    proj = ff.project("PROJECT_2", "ID_3", {"test-robot": ["jig-test-robot", "Turret"], "parts": ["Other"]})
    return proj, ff.app(projects=[proj], **kw)


def test_failed_new_stage_closes_the_new_document_unsaved(monkeypatch):
    _, app = _app()
    b = _builder(monkeypatch, app, {"stage": "new", "doc_name": "jig-test-robot"})

    def stage(t0):
        b.doc = app.documents.add(1)
        raise RuntimeError("recipe failed")

    b.stage = stage
    with pytest.raises(RuntimeError, match="recipe failed"):
        b.build()
    assert app.documents.count == 0 and app.closed == [("Untitled", True)]


def test_later_stage_opens_its_document_and_closes_it_saved(monkeypatch):
    _proj, app = _app(active=None)
    b = _builder(monkeypatch, app, {"stage": "continue", "doc_name": "jig-test-robot"})

    def stage(t0):
        b.existing_doc()
        b.doc.isModified = True
        b.doc.save("links")

    b.stage = stage
    b.build()
    assert app.opened == ["jig-test-robot"] and app.documents.count == 0 and app.closed == [("jig-test-robot", False)]


def test_refuses_while_a_modified_document_is_open(monkeypatch):
    _proj, app = _app()
    app.documents.add(1)  # an unsaved new document a failed script left behind
    b = _builder(monkeypatch, app, {"stage": "continue", "doc_name": "jig-test-robot"})
    with pytest.raises(Exception, match="unsaved changes"):
        b.build()
    assert app.opened == [] and app.closed == []


def test_existing_doc_never_opens_outside_the_folder(monkeypatch):
    _proj, app = _app(active=None)
    b = _builder(monkeypatch, app, {"stage": "continue", "doc_name": "Other"})
    with pytest.raises(Exception, match="0 found in the sandbox test-robot folder"):
        b.build()
    assert app.opened == []


@pytest.mark.parametrize("modified", [False, True])
def test_open_and_close_around_a_read_only_import(monkeypatch, tmp_path, modified):
    """Stage 'open' leaves the robot open, active and unchanged for the importer; stage 'close'
    closes it again (unsaved if anything modified it, and says so)."""
    _proj, app = _app(active=None)
    _builder(monkeypatch, app, {"stage": "open", "doc_name": "jig-test-robot"}).build()
    assert app.opened == ["jig-test-robot"] and app.documents.count == 1 and app.closed == []
    assert app.activeDocument.name == "jig-test-robot" and not app.activeDocument.isModified
    app.activeDocument.isModified = modified
    _builder(monkeypatch, app, {"stage": "close", "doc_name": "jig-test-robot"}).build()
    assert app.documents.count == 0 and app.closed == [("jig-test-robot", modified)]
    plan = tfusion.doc_plan("jig-test-robot", "open", local_config=tmp_path / "jig-local.json")
    assert plan["stage"] == "open" and "Builder(PLAN).build()" in tfusion.script_text(plan)
    with pytest.raises(Exception, match="open or close"):
        tfusion.doc_plan("jig-test-robot", "save", local_config=tmp_path / "jig-local.json")


def test_open_refuses_while_a_modified_document_is_open(monkeypatch):
    _proj, app = _app()
    app.documents.add(1)
    with pytest.raises(Exception, match="unsaved changes"):
        _builder(monkeypatch, app, {"stage": "open", "doc_name": "jig-test-robot"}).build()
    assert app.opened == []
