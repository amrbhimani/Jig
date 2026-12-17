"""The jig.fusion fixes from the integration list: a missing output folder is a JigError, results say
which config file decided the target, the candidates listing carries the no-active-document marker
and runs on a team machine, a re-import keeps team.json, and a team machine can import."""

import json
import shutil
from pathlib import Path

import pytest

from fusion import fakefusion as ff
from jig.cli import main
from jig.core import JigError
from jig.fusion import config
from jig.fusion.importer import LIST_RUNTIME, carry_team_file, write_candidates_script

PARTS = Path(__file__).parents[2] / "examples" / "parts"
LOCAL = {"fusion": {"sandbox_hub": "HUB_1", "sandbox_project": "PROJECT_2", "sandbox_project_id": "ID_3",
                    "sandbox_folders": ["parts", "test-robot", "export-checks"],
                    "team_hub_read_only": "TEAM_HUB", "team_project_read_only": "RobotCAD"}}
TEAM = {"jig_team_version": 2, "team": "FTC 00000 Example",
        "fusion": {"project": "RobotCAD", "work_folder": "assemblies/Jig", "work_subfolders": ["parts", "reference"]}}


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A working folder holding the given config files (so this machine's own files are never found)."""
    monkeypatch.chdir(tmp_path)

    def make(team=True, local=False):
        if team:
            (tmp_path / "jig-team.json").write_text(json.dumps(TEAM), encoding="utf-8")
        if local:
            (tmp_path / "jig-local.json").write_text(json.dumps(LOCAL), encoding="utf-8")
        return tmp_path
    return make


def _part(root):
    """A copy of an example part inside the working folder: the config search also starts at the
    part's folder, and the repository's parents may hold this machine's own jig-local.json."""
    shutil.copy(PARTS / "spacer.yaml", root / "spacer.yaml")
    return root / "spacer.yaml"


def _run(argv, capsys):
    main(argv)
    return json.loads(capsys.readouterr().out)


def test_missing_output_folder_is_a_jig_error(machine, capsys):
    root = machine(local=True)
    assert main(["fusion-script", str(_part(root)), "-o", str(root / "nowhere" / "x.py")]) == 1
    err = json.loads(capsys.readouterr().out)
    assert err["error"]["code"] == "output_folder_missing" and err["error"]["folder"].endswith("nowhere")
    for argv in (["fusion-import-script", "--doc-name", "R"], ["fusion-candidates-script"]):
        assert main([*argv, "-o", str(root / "nowhere" / "x.py")]) == 1
        assert json.loads(capsys.readouterr().out)["error"]["code"] == "output_folder_missing"


@pytest.mark.parametrize("local, decided", [(True, "jig-local.json"), (False, "jig-team.json")])
def test_results_say_which_config_decided(machine, capsys, local, decided):
    root = machine(team=True, local=local)
    out = _run(["fusion-script", str(_part(root)), "-o", str(root / "s.py")], capsys)
    assert Path(out["config"]["decided_by"]).name == decided
    assert out["target"] == ("sandbox" if local else "team") and out["config"]["why"]
    t = config.load(None, None, root)
    assert t.source()["decided_by"] == out["config"]["decided_by"]


def test_candidates_script_carries_the_marker(machine, tmp_path):
    root = machine(team=False, local=True)
    write_candidates_script(tmp_path / "c.py", tmp_path / "c.json", local_config=root / "jig-local.json")
    assert (tmp_path / "c.py").read_text(encoding="utf-8").startswith("# jig: no-active-document\n")
    with pytest.raises(JigError) as e:
        write_candidates_script(tmp_path / "c.py", tmp_path / "c.json")
    assert e.value.code == "no_config"


def _listing_app(hub):
    proj = ff.project("RobotCAD", "T1", {"robot": ["Robot", "Bracket"]})
    for f in proj.rootFolder.dataFolders.items[0].dataFiles.items:
        f.versionNumber, f.fileExtension, f.dateModified = 3, "f3d", 1.8e9
        f.hasChildReferences = f.name == "Robot"
    return ff.app(hub=hub, projects=[proj])


def test_team_machine_lists_and_imports(machine, capsys, monkeypatch):
    """jig-team.json only: the import and candidate commands work (reading needs no write target),
    the listing reads the project jig-team.json names on the active hub and switches no hub."""
    root = machine(team=True, local=False)
    out = _run(["fusion-import-script", "-o", str(root / "i.py"), "--doc-name", "Robot"], capsys)
    assert out["ok"] and out["out_dir"] == str(root.resolve() / "robots" / "Robot")
    out = _run(["fusion-candidates-script", "-o", str(root / "c.py")], capsys)
    assert out["machine"] == "team" and Path(out["config"]).name == "jig-team.json"
    plan = {"local_config": None, "team_config": str(root / "jig-team.json"), "out": str(root / "c.json"),
            "budget_s": 30.0}
    app = _listing_app("TEAM_HUB")
    hub = app.data.activeHub
    g = ff.load_runtime(monkeypatch, LIST_RUNTIME, app)
    g["run_listing"](plan)
    printed = capsys.readouterr().out
    assert "JIG_CANDIDATES" in printed and app.data.activeHub is hub
    listing = json.loads((root / "c.json").read_text(encoding="utf-8"))
    assert listing["complete"] and [c["name"] for c in listing["candidates"]] == ["Robot"]


def test_developer_machine_listing_still_returns_to_the_sandbox(machine, capsys, monkeypatch):
    root = machine(team=False, local=True)
    team_app = _listing_app("TEAM_HUB")
    team_hub = team_app.data.activeHub
    sandbox_hub = ff.NS(name="HUB_1", dataProjects=ff.Coll())
    team_app.data.activeHub = sandbox_hub
    team_app.data.dataHubs = ff.Coll([sandbox_hub, team_hub])
    g = ff.load_runtime(monkeypatch, LIST_RUNTIME, team_app)
    g["run_listing"]({"local_config": str(root / "jig-local.json"), "team_config": None,
                      "out": str(root / "c.json"), "budget_s": 30.0})
    assert '"back_on_sandbox_hub":true' in capsys.readouterr().out and team_app.data.activeHub is sandbox_hub


def test_reimport_keeps_team_file(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    (old / "fusion").mkdir(parents=True)
    (new / "fusion").mkdir(parents=True)
    team = {"format": "1.1", "named_poses": {"stowed": {"lift": 0}}}
    (old / "team.json").write_text(json.dumps(team), encoding="utf-8")
    (new / "fusion" / "plan.json").write_text(json.dumps({"previous": str(old)}), encoding="utf-8")
    assert carry_team_file(new) == str(old)
    assert json.loads((new / "team.json").read_text(encoding="utf-8")) == team
    # Never over what the new folder already holds, and nothing without a previous import.
    (new / "team.json").write_text("{}", encoding="utf-8")
    assert carry_team_file(new) is None and (new / "team.json").read_text(encoding="utf-8") == "{}"
    shutil.rmtree(new / "fusion")
    (new / "team.json").unlink()
    assert carry_team_file(new) is None and not (new / "team.json").exists()
