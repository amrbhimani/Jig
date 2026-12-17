"""Where Jig may write in Fusion (spec 6.6, 6.8, 7): jig-team.json's work folder, robot copy and
never-edit list, pinned to the sandbox by jig-local.json. Every refusal is tested twice where it
can be: in the Python resolver, and in the generated script's guard run against fake Fusion objects.
"""

import json
from pathlib import Path

import pytest

from fusion import fakefusion as ff
from jig.core import JigError
from jig.fusion import config, place, writer
from jig.fusion import target as tg
from jig.part import build

PARTS = Path(__file__).parents[2] / "examples" / "parts"
COPY = "jig-test-robot - Jig copy"

LOCAL = {"fusion": {"sandbox_hub": "HUB_1", "sandbox_project": "PROJECT_2", "sandbox_project_id": "ID_3",
                    "sandbox_folders": ["parts", "test-robot", "export-checks"],
                    "team_hub_read_only": "TEAM_HUB", "team_project_read_only": "TEAM_PROJECT"}}
TEAM = {"jig_team_version": 2, "team": "FTC 00000 Example",
        "fusion": {"project": "RobotCAD", "work_folder": "assemblies/Jig", "work_subfolders": ["parts", "reference"],
                   "robot_copy": "assemblies/Jig/robot copy", "robot_originals": ["competition/robot"],
                   "never_edit": ["competition", "subassemblies"]}}


def _with(base, **fusion):
    d = json.loads(json.dumps(base))
    for k, v in fusion.items():
        if v is None:
            d["fusion"].pop(k, None)
        else:
            d["fusion"][k] = v
    return d


@pytest.fixture
def files(tmp_path, monkeypatch):
    """Config files in a temp folder, which is also the working folder: so this machine's own
    jig-local.json (a parent of the repo) is never found by search."""
    monkeypatch.chdir(tmp_path)

    def make(team=None, local=None):
        d = tmp_path / "cfg"
        d.mkdir(exist_ok=True)
        t = l_ = None
        if team is not None:
            t = d / "jig-team.json"
            t.write_text(json.dumps(team), encoding="utf-8")
        if local is not None:
            l_ = d / "jig-local.json"
            l_.write_text(json.dumps(local), encoding="utf-8")
        return t, l_
    return make


# ---------------------------------------------------------------- resolving

def test_sandbox_pins_writes_even_with_a_team_file():
    t = tg.resolve(TEAM, LOCAL)
    assert t["mode"] == "sandbox" and t["project"] == "PROJECT_2" and t["hub"] == "HUB_1"
    assert t["work_folder"] == [] and t["subfolders"] == ["parts", "export-checks"]
    assert t["robot_folder"] == ["test-robot"]
    assert ["competition"] in t["protected"] and ["competition", "robot"] in t["protected"]


def test_team_target():
    t = tg.resolve(TEAM, None)
    assert t["mode"] == "team" and t["hub"] is None and t["project"] == "RobotCAD"
    assert t["work_folder"] == ["assemblies", "Jig"] and t["subfolders"] == ["parts", "reference"]
    assert t["robot_copy"] == ["assemblies", "Jig", "robot copy"]
    assert tg.new_doc_folder(t, "parts") == ["assemblies", "Jig", "parts"]
    assert tg.robot_copy(t) == (["assemblies", "Jig"], "robot copy")
    assert tg.resolve(_with(TEAM, work_subfolders=None), None)["subfolders"] == tg.DEFAULT_SUBFOLDERS


@pytest.mark.parametrize("team, local, code", [
    (None, None, "no_team_config"),
    ({"fusion": {}}, {"fusion": {}}, "no_team_config"),
    (None, _with(LOCAL, sandbox_hub=None), "bad_local_config"),
    (None, _with(LOCAL, sandbox_hub="TEAM_HUB"), "bad_local_config"),
    (None, _with(LOCAL, sandbox_project="TEAM_PROJECT"), "bad_local_config"),
    (None, _with(LOCAL, sandbox_folders=[]), "bad_local_config"),
    (_with(TEAM, project=None), None, "bad_team_config"),
    (_with(TEAM, work_folder=None), None, "bad_team_config"),
    (_with(TEAM, work_folder=""), None, "bad_team_config"),
    (_with(TEAM, work_folder="assemblies//Jig"), None, "bad_team_config"),
    (_with(TEAM, work_folder="assemblies/../competition"), None, "bad_team_config"),
    (_with(TEAM, work_folder="competition/Jig"), None, "bad_team_config"),  # inside never-edit
    (_with(TEAM, never_edit=["assemblies/Jig/parts"]), None, "bad_team_config"),  # never-edit inside it
    (_with(TEAM, robot_originals=["assemblies"]), None, "bad_team_config"),  # work folder inside an original
    (_with(TEAM, robot_copy="elsewhere/robot copy"), None, "bad_team_config"),
    (_with(TEAM, robot_copy="robot copy"), None, "bad_team_config"),
    (_with(TEAM, work_subfolders=["parts/deep"]), None, "bad_team_config"),
    (_with(TEAM, never_edit=[""]), None, "bad_team_config"),
])
def test_resolve_refusals(team, local, code):
    with pytest.raises(tg.TargetError) as e:
        tg.resolve(team, local)
    assert e.value.code == code


def test_robot_copy_on_the_never_edit_list_is_refused():
    team = _with(TEAM, never_edit=["assemblies/Jig/robot copy"], work_folder="assemblies/Jig",
                 robot_copy="assemblies/Jig/robot copy")
    with pytest.raises(tg.TargetError) as e:  # the never-edit path is inside the work folder
        tg.resolve(team, None)
    assert e.value.code == "bad_team_config"


@pytest.mark.parametrize("team, local, call, code", [
    (TEAM, None, lambda t: tg.new_doc_folder(t, "tests"), "bad_folder"),
    (TEAM, None, lambda t: tg.new_doc_folder(t, "../x"), "bad_folder"),
    (None, LOCAL, lambda t: tg.new_doc_folder(t, "test-robot"), "bad_folder"),  # robot folder takes no new parts
    (None, LOCAL, lambda t: tg.check_folder(t, ["other"]), "outside_work_folder"),
    (None, LOCAL, lambda t: tg.check_folder(t, []), "outside_work_folder"),
    (TEAM, None, lambda t: tg.check_folder(t, ["assemblies"]), "outside_work_folder"),
    (TEAM, None, lambda t: tg.check_folder(t, ["competition"]), "outside_work_folder"),
    (_with(TEAM, never_edit=["parts"]), LOCAL, lambda t: tg.new_doc_folder(t, "parts"), "never_edit"),
    (_with(TEAM, never_edit=["parts/Locked"]), LOCAL, lambda t: tg.check_document(t, ["parts"], "Locked"), "never_edit"),
    (_with(TEAM, robot_originals=["test-robot/" + COPY]), LOCAL, lambda t: tg.robot_copy(t, COPY), "never_edit"),
    (None, LOCAL, lambda t: tg.robot_copy(t, None), "no_robot_copy"),
    (None, LOCAL, lambda t: tg.robot_copy(t, "jig-test-robot"), "not_a_copy"),
    (None, _with(LOCAL, sandbox_robot_folder="robots"), lambda t: tg.robot_copy(t, COPY), "bad_local_config"),
    (_with(TEAM, robot_copy=None), None, lambda t: tg.robot_copy(t, None), "no_robot_copy"),
    (TEAM, None, lambda t: tg.robot_copy(t, "another copy"), "not_a_copy"),
])
def test_target_refusals(team, local, call, code):
    t = tg.resolve(team, local)
    with pytest.raises(tg.TargetError) as e:
        call(t)
    assert e.value.code == code


# ---------------------------------------------------------------- finding the files

def test_load_finds_files_in_parents_and_reports_fixes(tmp_path, files):
    t_path, _ = files(team=TEAM)
    deep = t_path.parent / "a" / "b"
    deep.mkdir(parents=True)
    t = config.load(None, None, deep)
    assert t.mode == "team" and t.team_config == t_path and t.local_config is None
    assert t.plan_fields() == {"team_config": str(t_path), "local_config": None}
    files(team=TEAM, local=LOCAL)
    assert config.load(None, None, deep).mode == "sandbox"
    with pytest.raises(JigError) as e:
        config.load(None, None, tmp_path)
    assert e.value.code == "no_team_config" and "fix" in e.value.data
    for kw in ({"team_config": tmp_path / "none.json"}, {"local_config": tmp_path / "none.json"}):
        with pytest.raises(JigError) as e:
            config.load(**kw)
        assert e.value.code == "file_not_found"
    (tmp_path / "bad.json").write_text("{", encoding="utf-8")
    with pytest.raises(JigError) as e:
        config.load(team_config=tmp_path / "bad.json")
    assert e.value.code == "bad_team_config"


def test_writer_targets_the_team_work_folder(tmp_path, files):
    t_path, _ = files(team=TEAM)
    plan = writer.make_plan(build(PARTS / "spacer.yaml"), team_config=t_path, local_config=None)
    assert plan["target_mode"] == "team" and plan["folder"] == "parts" and plan["local_config"] is None
    assert writer.make_plan(build(PARTS / "spacer.yaml"), team_config=t_path, folder="reference")["folder"] == "reference"
    for bad in ("export-checks", "tests"):
        with pytest.raises(JigError) as e:
            writer.make_plan(build(PARTS / "spacer.yaml"), team_config=t_path, folder=bad)
        assert e.value.code == "bad_folder"


def test_scripts_carry_config_paths_not_names(tmp_path, files):
    t_path, l_path = files(team=TEAM, local=LOCAL)
    out = tmp_path / "s.py"
    writer.write_script(PARTS / "spacer.yaml", out, team_config=t_path, local_config=l_path)
    text = out.read_text(encoding="utf-8")
    plan_part = text[text.index("PLAN = "):]
    for name in ("RobotCAD", "competition", "subassemblies", "HUB_1", "PROJECT_2", "TEAM_HUB", "TEAM_PROJECT"):
        assert name not in plan_part
    compile(text, str(out), "exec")


def test_params_script_refuses_a_never_edit_document(tmp_path, files):
    t_path, l_path = files(team=_with(TEAM, never_edit=["parts/Locked"]), local=LOCAL)
    with pytest.raises(JigError) as e:
        writer.write_params_script(PARTS / "spacer.yaml", tmp_path / "p.py", {"od": 12}, doc_name="Locked",
                                   folder="parts", team_config=t_path, local_config=l_path)
    assert e.value.code == "never_edit"


def test_copy_script_is_sandbox_only(tmp_path, files):
    t_path, _ = files(team=TEAM)
    with pytest.raises(JigError) as e:
        place.write_copy_script(tmp_path / "c.py", source_name="robot", copy_name="robot copy", team_config=t_path)
    assert e.value.code == "copy_by_team"


# ---------------------------------------------------------------- the generated scripts' guards, on fake Fusion

def sandbox_project(**tree):
    t = {"parts": ["Bench part", "Locked"], "export-checks": [], "test-robot": ["jig-test-robot", COPY, "Turret"]}
    t.update(tree)
    return ff.project("PROJECT_2", "ID_3", t)


def team_project():
    return ff.project("RobotCAD", "T1", {"assemblies/Jig/parts": ["Bench part"], "assemblies/Jig/reference": [],
                                         "assemblies/Jig": ["robot copy"], "competition": ["robot"]})


def _plan(t_path, l_path, **kw):
    return {"team_config": str(t_path) if t_path else None, "local_config": str(l_path) if l_path else None, **kw}


@pytest.mark.parametrize("hub, projects, team, folder, text", [
    ("HUB_1", "sandbox", None, "export-checks", None),
    ("HUB_1", "sandbox", None, "parts", None),
    ("OTHER", "sandbox", None, "parts", "not the sandbox hub"),
    ("HUB_1", "none", None, "parts", "sandbox project is not in the active hub"),
    ("HUB_1", "sandbox", None, "test-robot", "not one of the work subfolders"),
    ("HUB_1", "sandbox", None, "nowhere", "not one of the work subfolders"),
    ("HUB_1", "sandbox", _with(TEAM, never_edit=["parts"]), "parts", "never-edit"),
    ("ANY", "team", TEAM, "parts", None),
    ("ANY", "team", TEAM, "tests", "not one of the work subfolders"),
    ("ANY", "none", TEAM, "parts", "team's project is not in the active hub"),
    ("ANY", "team-no-ref", TEAM, "reference", "does not exist"),
])
def test_new_document_guard(monkeypatch, files, hub, projects, team, folder, text):
    t_path, l_path = files(team=team, local=None if projects.startswith("team") or (team is TEAM) else LOCAL)
    proj = {"sandbox": sandbox_project, "team": team_project, "none": lambda: ff.project("Other", "X"),
            "team-no-ref": lambda: ff.project("RobotCAD", "T1", {"assemblies/Jig/parts": []})}[projects]()
    app = ff.app(hub=hub, projects=[proj])
    g = ff.load_runtime(monkeypatch, writer.RUNTIME, app)
    runner = g["Runner"](_plan(t_path, l_path, folder=folder))
    if text is None:
        p, f = runner.guard()
        assert p is proj and g["path_of"](f)[-1] == folder and app.data.activeProject is proj
    else:
        with pytest.raises(Exception, match=text):
            runner.guard()


@pytest.mark.parametrize("active, team, text", [
    (("parts", "Bench part"), None, None),
    (("export-checks", "Other"), None, None),  # another document is active: the script opens its own
    (("test-robot", "jig-test-robot"), None, None),
    (("parts", "Locked"), _with(TEAM, never_edit=["parts/Locked"]), "never-edit"),
])
def test_params_guard(monkeypatch, files, active, team, text):
    t_path, l_path = files(team=team, local=LOCAL)
    proj = sandbox_project(**{"export-checks": ["Other"]})
    folder, name = active
    doc_name = "Locked" if name == "Locked" else "Bench part"
    app = ff.app(projects=[proj], active=(proj, folder, name))
    g = ff.load_runtime(monkeypatch, writer.RUNTIME, app)
    plan = _plan(t_path, l_path, folder="parts", doc_name=doc_name, set={}, kinds={})
    if text is None:
        r = g["Runner"](plan)
        proj_, f = r.guard()
        doc, df, opened = g["open_doc"](app, proj_, g["path_of"](f), doc_name, g["load_target"](plan))
        assert df.name == "Bench part" and app.activeDocument is doc and opened == (name != "Bench part")
    else:
        with pytest.raises(Exception, match=text):
            g["live_params"](plan)
        assert app.opened == []


def _place_guard(monkeypatch, app, plan):
    g = ff.load_runtime(monkeypatch, place.RUNTIME, app)
    return g["Placer"]({"mode": "place", "parts_folder": "parts", **plan})


@pytest.mark.parametrize("hub, active, copy_name, kw, text", [
    ("HUB_1", ("test-robot", COPY), COPY, {}, None),
    ("HUB_1", ("test-robot", "jig-test-robot"), COPY, {}, None),  # the copy is opened; the original stays as it is
    ("HUB_1", ("test-robot", "Turret"), COPY, {}, None),
    ("TEAM_HUB", ("test-robot", COPY), COPY, {}, "not the sandbox hub"),
    ("HUB_1", ("test-robot", "jig-test-robot"), "jig-test-robot", {}, "not a named robot copy"),
    ("HUB_1", ("test-robot", COPY), COPY, {"modified": True}, "unsaved changes"),
    ("HUB_1", ("test-robot", COPY), COPY, {"self_link": True}, "links to itself"),
])
def test_place_guard_sandbox(monkeypatch, files, hub, active, copy_name, kw, text):
    t_path, l_path = files(local=LOCAL)
    proj = sandbox_project()
    app = ff.app(hub=hub, projects=[proj], active=(proj, *active), **kw)
    placer = _place_guard(monkeypatch, app, _plan(t_path, l_path, copy_name=copy_name))
    if text is None:
        assert placer.guard() is proj and placer.parts_folder.name == "parts"
        assert app.activeDocument.name == COPY and app.opened == ([] if active[1] == COPY else [COPY])
    else:
        with pytest.raises(Exception, match=text):
            placer.guard()
    assert "jig-test-robot" not in app.opened


def test_place_guard_sandbox_copy_on_never_edit(monkeypatch, files):
    t_path, l_path = files(team=_with(TEAM, never_edit=["test-robot"]), local=LOCAL)
    proj = sandbox_project()
    app = ff.app(projects=[proj], active=(proj, "test-robot", COPY))
    with pytest.raises(Exception, match="never-edit"):
        _place_guard(monkeypatch, app, _plan(t_path, l_path, copy_name=COPY)).guard()


def test_place_guard_sandbox_needs_parts_folder(monkeypatch, files):
    t_path, l_path = files(local=LOCAL)
    proj = ff.project("PROJECT_2", "ID_3", {"test-robot": [COPY]})
    app = ff.app(projects=[proj], active=(proj, "test-robot", COPY))
    with pytest.raises(Exception, match="does not exist"):
        _place_guard(monkeypatch, app, _plan(t_path, l_path, copy_name=COPY)).guard()


@pytest.mark.parametrize("active, copy_name, text", [
    (("assemblies/Jig", "robot copy"), None, None),
    (("assemblies/Jig", "robot copy"), "robot copy", None),
    (("competition", "robot"), None, None),  # the team's original is active: left alone, the copy is opened
    (("assemblies/Jig/parts", "Bench part"), None, None),
    (("assemblies/Jig", "robot copy"), "other copy", "not the robot copy named in jig-team.json"),
])
def test_place_guard_team(monkeypatch, files, active, copy_name, text):
    t_path, _ = files(team=TEAM)
    proj = team_project()
    app = ff.app(hub="ANY", projects=[proj], active=(proj, *active))
    placer = _place_guard(monkeypatch, app, _plan(t_path, None, copy_name=copy_name))
    if text is None:
        assert placer.guard() is proj and placer.parts_folder.name == "parts"
        assert app.activeDocument.name == "robot copy"
    else:
        with pytest.raises(Exception, match=text):
            placer.guard()
    assert "robot" not in app.opened


def test_place_guard_team_copy_on_never_edit_is_refused_in_fusion(monkeypatch, files):
    # jig-team.json edited after the script was written: the guard reads it again in Fusion
    t_path, _ = files(team=TEAM)
    proj = team_project()
    app = ff.app(hub="ANY", projects=[proj], active=(proj, "assemblies/Jig", "robot copy"))
    placer = _place_guard(monkeypatch, app, _plan(t_path, None, copy_name=None))
    t_path.write_text(json.dumps(_with(TEAM, robot_originals=["competition/robot", "assemblies/Jig/robot copy"],
                                       work_folder="assemblies/Jig")), encoding="utf-8")
    with pytest.raises(Exception, match="Refusing to run"):
        placer.guard()


@pytest.mark.parametrize("team, source, copy_name, text", [
    (None, "jig-test-robot", COPY, None),
    (None, "jig-test-robot", "jig-test-robot copy", "not a named robot copy"),
    (None, "old - Jig copy", "new - Jig copy", "already carries the copy mark"),
    (None, "missing", COPY + " 2", "0 found"),
    (None, "jig-test-robot", COPY, "already exists"),
    (TEAM, "robot", "robot copy", "only in the sandbox"),
])
def test_copy_robot_guard(monkeypatch, files, team, source, copy_name, text):
    t_path, l_path = files(team=team, local=None if team else LOCAL)
    proj = team_project() if team else sandbox_project(**{"test-robot": ["jig-test-robot", "old - Jig copy"]
                                                        + ([COPY] if text == "already exists" else [])})
    app = ff.app(hub="ANY" if team else "HUB_1", projects=[proj])
    g = ff.load_runtime(monkeypatch, place.RUNTIME, app)
    plan = _plan(t_path, l_path, source_name=source, copy_name=copy_name)
    if text is None:
        g["copy_robot"](plan)
        assert ff.find_file(proj, "test-robot", COPY) is not None
    else:
        with pytest.raises(Exception, match=text):
            g["copy_robot"](plan)


# ---------- never leave a modified document open ----------
# Fusion's autosave writes a recovery file for a modified open document, and the recovery dialog
# that follows blocks every MCP call. Every write script refuses to start while one is open,
# opens what it needs, and closes it at the end: saved, or on any error without saving.

def _boom(*_a, **_k):
    raise RuntimeError("feature failed")


def test_export_closes_its_new_document(monkeypatch, files):
    t_path, l_path = files(local=LOCAL)
    proj = sandbox_project()
    app = ff.app(projects=[proj])
    g = ff.load_runtime(monkeypatch, writer.RUNTIME, app)

    def build(self, doc, folder, t0):
        doc.saveAs("Bench check", folder, "", "")
        return {"ok": True}

    monkeypatch.setattr(g["Runner"], "build", build)
    g["Runner"](_plan(t_path, l_path, folder="export-checks")).run()
    assert app.documents.count == 0 and app.closed == [("Bench check", False)]
    assert ff.find_file(proj, "export-checks", "Bench check") is not None


def test_export_failure_closes_without_saving(monkeypatch, files):
    t_path, l_path = files(local=LOCAL)
    proj = sandbox_project()
    app = ff.app(projects=[proj])
    g = ff.load_runtime(monkeypatch, writer.RUNTIME, app)
    monkeypatch.setattr(g["Runner"], "build", _boom)
    with pytest.raises(RuntimeError, match="feature failed"):
        g["Runner"](_plan(t_path, l_path, folder="export-checks")).run()
    assert app.documents.count == 0 and app.closed == [("Untitled", True)]


def test_export_unsaved_at_end_is_closed_and_fails(monkeypatch, files):
    t_path, l_path = files(local=LOCAL)
    app = ff.app(projects=[sandbox_project()])
    g = ff.load_runtime(monkeypatch, writer.RUNTIME, app)
    monkeypatch.setattr(g["Runner"], "build", lambda self, doc, folder, t0: {"ok": True})
    with pytest.raises(Exception, match="unsaved changes at the end"):
        g["Runner"](_plan(t_path, l_path, folder="export-checks")).run()
    assert app.documents.count == 0


@pytest.mark.parametrize("runtime", ["export", "params", "place"])
def test_write_scripts_refuse_while_a_modified_document_is_open(monkeypatch, files, runtime):
    t_path, l_path = files(local=LOCAL)
    proj = sandbox_project()
    app = ff.app(projects=[proj], also_open=[(proj, "parts", "Locked", True)])
    if runtime == "export":
        g = ff.load_runtime(monkeypatch, writer.RUNTIME, app)
        run = lambda: g["Runner"](_plan(t_path, l_path, folder="export-checks")).run()
    elif runtime == "params":
        g = ff.load_runtime(monkeypatch, writer.RUNTIME, app)
        run = lambda: g["live_params"](_plan(t_path, l_path, folder="parts", doc_name="Bench part", set={}, kinds={}))
    else:
        run = _place_guard(monkeypatch, app, _plan(t_path, l_path, copy_name=COPY)).run
    with pytest.raises(Exception, match=r"unsaved changes \['Locked'\]"):
        run()
    assert app.opened == [] and app.closed == [] and app.documents.count == 1


@pytest.mark.parametrize("fail", [False, True])
def test_params_opens_and_closes_its_document(monkeypatch, files, fail):
    t_path, l_path = files(local=LOCAL)
    proj = sandbox_project()
    app = ff.app(projects=[proj])
    g = ff.load_runtime(monkeypatch, writer.RUNTIME, app)
    if fail:
        monkeypatch.setitem(g, "_live_params", _boom)
    else:
        monkeypatch.setitem(g, "_live_params", lambda r, plan, doc, df, t0: (doc.save("x"), {"ok": True})[1])
    plan = _plan(t_path, l_path, folder="parts", doc_name="Bench part", set={}, kinds={})
    if fail:
        with pytest.raises(RuntimeError):
            g["live_params"](plan)
    else:
        g["live_params"](plan)
    assert app.opened == ["Bench part"] and app.documents.count == 0 and app.closed == [("Bench part", False)]


@pytest.mark.parametrize("how", ["saved", "failed", "rollback"])
def test_place_closes_the_copy(monkeypatch, files, how):
    t_path, l_path = files(local=LOCAL)
    proj = sandbox_project()
    app = ff.app(projects=[proj])
    placer = _place_guard(monkeypatch, app, _plan(t_path, l_path, copy_name=COPY))

    def steps():
        placer.guard()
        placer.doc.isModified = True  # placing parts or moving joints
        if how == "failed":
            raise RuntimeError("JIG_PLACE_FAILED: test")
        if how == "rollback":
            raise RuntimeError("JIG_ROLLBACK: test")
        placer.doc.save("placed")

    placer.steps = steps
    if how == "saved":
        placer.run()
        assert placer.out["closed"] is True
    else:
        with pytest.raises(Exception, match="JIG_"):
            placer.run()
    assert app.opened == [COPY] and app.documents.count == 0
    assert app.closed == [(COPY, how != "saved")]  # closed with its changes discarded unless saved


@pytest.mark.parametrize("modified", [False, True])
def test_open_and_close_around_a_reimport(monkeypatch, files, modified):
    t_path, l_path = files(local=LOCAL)
    proj = sandbox_project(**{"export-checks": ["Jig suite - x"]})
    app = ff.app(projects=[proj])
    g = ff.load_runtime(monkeypatch, writer.RUNTIME, app)
    plan = _plan(t_path, l_path, folder="export-checks", doc_name="Jig suite - x")
    g["open_saved"](plan)
    assert app.opened == ["Jig suite - x"] and not app.activeDocument.isModified
    app.activeDocument.isModified = modified
    g["close_saved"](plan)
    assert app.documents.count == 0 and app.closed == [("Jig suite - x", modified)]
    with pytest.raises(Exception, match="0 found"):
        g["open_saved"](_plan(t_path, l_path, folder="export-checks", doc_name="missing"))


@pytest.mark.parametrize("modified", [False, True])
def test_open_and_close_the_robot_copy_around_a_reimport(monkeypatch, files, tmp_path, modified):
    """The copy is opened unchanged for a read-only import, then closed; the original is never opened."""
    t_path, l_path = files(local=LOCAL)
    proj = sandbox_project()
    app = ff.app(projects=[proj])
    g = ff.load_runtime(monkeypatch, place.RUNTIME, app)
    g["open_copy"](_plan(t_path, l_path, copy_name=COPY))
    assert app.opened == [COPY] and not app.activeDocument.isModified
    app.activeDocument.isModified = modified
    g["close_copy"](_plan(t_path, l_path, copy_name=COPY))
    assert app.documents.count == 0 and app.closed == [(COPY, modified)]
    assert "jig-test-robot" not in app.opened
    with pytest.raises(Exception, match="not a named robot copy"):
        g["open_copy"](_plan(t_path, l_path, copy_name="jig-test-robot"))
    for action in ("open", "close"):
        out = place.write_copy_doc_script(tmp_path / f"{action}.py", action, copy_name=COPY, local_config=l_path)
        text = (tmp_path / f"{action}.py").read_text(encoding="utf-8")
        assert out["folder"] == "test-robot" and f"{action}_copy(PLAN)" in text


def test_open_copy_refuses_while_a_modified_document_is_open(monkeypatch, files):
    t_path, l_path = files(local=LOCAL)
    proj = sandbox_project()
    app = ff.app(projects=[proj], also_open=[(proj, "parts", "Bench part", True)])
    g = ff.load_runtime(monkeypatch, place.RUNTIME, app)
    with pytest.raises(Exception, match="unsaved changes"):
        g["open_copy"](_plan(t_path, l_path, copy_name=COPY))
    assert COPY not in app.opened
