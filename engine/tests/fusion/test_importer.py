"""Robot import from Fusion, tested without Fusion.

recorded/testrobot-import/ holds what real Fusion runs wrote for the sandbox test robot (Fusion
2707.1.23, December 2026): the import script's scan of version 2 and, after one part changed, of
version 3 (component and document ids replaced), the re-import's progress log and export state,
and the placements Fusion reported in the motion check. The robot is synthetic (jig.testrobot);
nothing here comes from a team's files.
"""

import ast
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from jig.core import JigError
from jig.fusion.importer import (
    changes,
    convert,
    import_plan,
    is_fusion_import,
    parse_output,
    read_scan,
    script_text,
    to_robot_matrix,
    up_axis,
    write_candidates_script,
    write_import_script,
)

RECORDED = Path(__file__).parent / "recorded" / "testrobot-import"
SECRETS = ["HUB_SECRET_1", "PROJECT_SECRET_2", "ID_3", "TEAM_SECRET_4", "TEAM_SECRET_5"]


@pytest.fixture
def local_config(tmp_path):
    p = tmp_path / "jig-local.json"
    p.write_text(json.dumps({"fusion": {
        "sandbox_hub": "HUB_SECRET_1", "sandbox_project": "PROJECT_SECRET_2", "sandbox_project_id": "ID_3",
        "sandbox_folders": ["parts", "test-robot", "export-checks"],
        "team_hub_read_only": "TEAM_SECRET_4", "team_project_read_only": "TEAM_SECRET_5"}}), encoding="utf-8")
    return p


def import_folder(tmp_path: Path, scan: str = "scan-v2.json") -> Path:
    root = tmp_path / "import"
    (root / "fusion").mkdir(parents=True)
    shutil.copy(RECORDED / scan, root / "fusion" / "scan.json")
    return root


# ---------------------------------------------------------------- the script


def test_import_script_is_valid_python_and_names_only_the_document(tmp_path):
    out = tmp_path / "import.py"
    r = write_import_script(out, tmp_path / "robot", "My Robot")
    text = out.read_text(encoding="utf-8")
    ast.parse(text)
    assert r["read_only"] and r["mode"] == "read"
    assert "PLAN = json.loads(" in text and "Scanner(PLAN).run()" in text
    plan = import_plan(tmp_path / "robot", "My Robot")
    assert plan["doc_name"] == "My Robot" and plan["mode"] == "read" and plan["previous"] is None
    assert plan["out_dir"] == str((tmp_path / "robot").resolve())


def test_hidden_pass_script_says_it_is_not_read_only(tmp_path, local_config):
    r = write_import_script(tmp_path / "hidden.py", tmp_path / "robot", "My Robot", hidden_pass=True,
                            local_config=local_config)
    assert r["read_only"] is False and r["mode"] == "hidden"
    assert "JIG_ROLLBACK" in r["run"]
    text = (tmp_path / "hidden.py").read_text(encoding="utf-8")
    assert '"mode":"hidden"' in text
    # the runtime ends a hidden pass in a deliberate error, never saves, and closes only without saving
    assert "raise Exception('JIG_ROLLBACK" in text
    assert ".save(" not in text and "saveAs" not in text
    assert text.count(".close(") == text.count(".close(False)") == 1


def _sandbox(tmp_path):
    """A jig-local.json whose sandbox is the fake hub and project, with a "robots" folder."""
    p = tmp_path / "jig-local.json"
    p.write_text(json.dumps({"fusion": {"sandbox_hub": "HUB_1", "sandbox_project": "PROJECT_2",
                                        "sandbox_folders": ["robots", "test-robot"],
                                        "team_hub_read_only": "TEAM_4", "team_project_read_only": "TEAM_5"}}), encoding="utf-8")
    return {"team_config": None, "local_config": str(p)}


def _team(tmp_path):
    """A jig-team.json: work folder "jig" with the robot copy in it; "competition" is never edited."""
    p = tmp_path / "jig-team.json"
    p.write_text(json.dumps({"jig_team_version": 2, "fusion": {
        "project": "PROJECT_2", "work_folder": "jig", "robot_copy": "jig/Robot copy",
        "robot_originals": ["competition/Robot"], "never_edit": ["competition"]}}), encoding="utf-8")
    return {"team_config": str(p), "local_config": None}


def _hidden_run(monkeypatch, tmp_path, fake_app, steps, doc="Robot", configs=None):
    """The hidden pass's run() against the fake Fusion, its work replaced by `steps`."""
    from fusion import fakefusion as ff
    from jig.fusion import importer

    g = ff.load_runtime(monkeypatch, importer.RUNTIME, fake_app)
    plan = import_plan(tmp_path / "robot", doc, hidden_pass=True, config_paths=configs or _sandbox(tmp_path))
    monkeypatch.setattr(g["Scanner"], "steps", steps)
    return g["Scanner"](plan)


@pytest.mark.parametrize(("folder", "doc", "configs"), [
    ("competition", "Robot", _team),   # the team's own robot: never
    ("elsewhere", "Robot", _team),     # outside the work folder
    ("elsewhere", "Robot", _sandbox),  # outside the sandbox folders
    ("jig", "Robot copy", lambda p: {"team_config": None, "local_config": None}),  # no config at all
])
def test_hidden_pass_refuses_a_document_outside_the_work_folder_and_leaves_it_open(monkeypatch, tmp_path, folder, doc, configs):
    from fusion import fakefusion as ff

    proj = ff.project(tree={folder: [doc]})
    app = ff.app(projects=[proj], active=(proj, folder, doc))
    changed = []

    def steps(self):
        self.guard()
        changed.append(1)  # never reached: the guard refuses first

    with pytest.raises(Exception, match="Refusing to run the hidden pass") as e:
        _hidden_run(monkeypatch, tmp_path, app, steps, doc=doc, configs=configs(tmp_path)).run()
    assert "read pass" in str(e.value)
    assert not changed and not app.closed and [d.name for d in app.documents.items] == [doc]


def test_hidden_pass_runs_on_the_robot_copy_in_the_work_folder(monkeypatch, tmp_path):
    from fusion import fakefusion as ff

    proj = ff.project(tree={"jig": ["Robot copy"]})
    app = ff.app(projects=[proj], active=(proj, "jig", "Robot copy"))
    ran = []

    def steps(self):
        self.guard()
        ran.append(1)

    _hidden_run(monkeypatch, tmp_path, app, steps, doc="Robot copy", configs=_team(tmp_path)).run()
    assert ran


def test_hidden_pass_script_needs_a_config_and_checks_the_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no jig-team.json or jig-local.json above it
    with pytest.raises(JigError) as e:
        write_import_script(tmp_path / "s.py", tmp_path / "robot", "Robot", hidden_pass=True)
    assert e.value.code == "no_team_config"
    team = _team(tmp_path)["team_config"]
    with pytest.raises(JigError) as e:
        write_import_script(tmp_path / "s.py", tmp_path / "robot", "Robot", folder="competition", hidden_pass=True,
                            team_config=team)
    assert e.value.code == "outside_work_folder"
    r = write_import_script(tmp_path / "s.py", tmp_path / "robot", "Robot copy", folder="jig", hidden_pass=True,
                            team_config=team)
    assert r["mode"] == "hidden" and "work folder" in r["run"]
    # the read pass needs no config: it is read-only and may run on the team's own document
    assert write_import_script(tmp_path / "r.py", tmp_path / "robot", "Robot", folder="competition")["read_only"]


def test_hidden_pass_closes_the_document_without_saving(monkeypatch, tmp_path):
    from fusion import fakefusion as ff

    proj = ff.project(tree={"robots": ["Robot"]})
    app = ff.app(projects=[proj], active=(proj, "robots", "Robot"))

    def steps(self):
        self.guard()
        self.doc.isModified = True  # the temporary components Fusion rolls back still mark it modified
        raise Exception("JIG_ROLLBACK: the hidden pass is done; this error undoes its 3 changes. JIG_IMPORT {}")  # noqa: TRY002 (as the runtime raises it)

    with pytest.raises(Exception, match="JIG_ROLLBACK"):
        _hidden_run(monkeypatch, tmp_path, app, steps).run()
    assert app.closed == [("Robot", True)]  # closed, its changes not saved
    assert not app.documents.items and not any(d.saves for d in app.documents.items)


def test_hidden_pass_closes_the_document_on_any_error(monkeypatch, tmp_path):
    from fusion import fakefusion as ff

    proj = ff.project(tree={"robots": ["Robot"]})
    app = ff.app(projects=[proj], active=(proj, "robots", "Robot"))

    def steps(self):
        self.guard()
        raise RuntimeError("export failed")

    with pytest.raises(RuntimeError, match="export failed"):
        _hidden_run(monkeypatch, tmp_path, app, steps).run()
    assert app.closed == [("Robot", False)]


def test_hidden_pass_refuses_while_a_document_has_unsaved_changes(monkeypatch, tmp_path):
    from fusion import fakefusion as ff

    proj = ff.project(tree={"robots": ["Robot", "Scratch"]})
    app = ff.app(projects=[proj], active=(proj, "robots", "Robot"), also_open=[(proj, "robots", "Scratch", True)])
    ran = []
    with pytest.raises(Exception, match="unsaved changes"):
        _hidden_run(monkeypatch, tmp_path, app, lambda self: ran.append(1)).run()
    assert not ran and not app.closed  # nothing done, nothing closed


def test_read_pass_never_closes_the_document(monkeypatch, tmp_path):
    from fusion import fakefusion as ff
    from jig.fusion import importer

    proj = ff.project(tree={"robots": ["Robot"]})
    app = ff.app(projects=[proj], active=(proj, "robots", "Robot"))
    g = ff.load_runtime(monkeypatch, importer.RUNTIME, app)

    def steps(self):
        self.guard()
        raise RuntimeError("stop")

    monkeypatch.setattr(g["Scanner"], "steps", steps)
    with pytest.raises(RuntimeError):
        g["Scanner"](import_plan(tmp_path / "robot", "Robot")).run()
    assert not app.closed


def test_previous_must_be_an_import(tmp_path):
    with pytest.raises(JigError) as e:
        write_import_script(tmp_path / "s.py", tmp_path / "robot", "R", previous=tmp_path)
    assert e.value.code == "previous_not_an_import"
    prev = import_folder(tmp_path)
    r = write_import_script(tmp_path / "s.py", tmp_path / "robot2", "R", previous=prev)
    assert r["previous"] == str(prev.resolve())


def test_script_text_carries_the_plan_verbatim():
    plan = import_plan("/x", "Doc \"quoted\" v'1", budget_s=12.5, read_properties=True)
    text = script_text(plan)
    line = next(ln for ln in text.splitlines() if ln.startswith("PLAN = "))
    call = ast.parse(line).body[0].value
    assert json.loads(call.args[0].value) == plan


def test_parse_output():
    out = parse_output('noise\nJIG_IMPORT {"ok":true,"remaining":0}\n')
    assert out == {"ok": True, "remaining": 0}


def test_candidates_script_reads_names_at_run_time(tmp_path, local_config):
    r = write_candidates_script(tmp_path / "c.py", tmp_path / "robots" / "candidates.json", local_config=local_config)
    text = (tmp_path / "c.py").read_text(encoding="utf-8")
    ast.parse(text)
    assert r["read_only"]
    for s in SECRETS:
        assert s not in text
    assert "finally:" in text and "data.activeHub = home" in text


# ---------------------------------------------------------------- frames


@pytest.mark.parametrize("vec,axis", [((0, 1, 0), "+y"), ((0, 0, 1), "+z"), ((0, 0, -1), "-z"), ((1e-9, 1, 0), "+y")])
def test_up_axis(vec, axis):
    assert up_axis(vec) == axis


def test_up_axis_unclear():
    with pytest.raises(JigError):
        up_axis((0.7, 0.7, 0))


@pytest.mark.parametrize("axis", ["+x", "-x", "+y", "-y", "+z", "-z"])
def test_to_robot_maps_up_to_z(axis):
    m = to_robot_matrix(axis)
    v = np.zeros(3)
    v["xyz".index(axis[1])] = 1.0 if axis[0] == "+" else -1.0
    assert np.allclose(m[:3, :3] @ v, (0, 0, 1))
    assert np.isclose(np.linalg.det(m[:3, :3]), 1.0)


def test_y_up_front_view_faces_minus_y():
    m = to_robot_matrix("+y")
    assert np.allclose(m[:3, :3] @ (0, 0, 1), (0, -1, 0))


# ---------------------------------------------------------------- conversion of a recorded scan


def test_read_scan_rejects_other_files(tmp_path):
    with pytest.raises(JigError):
        read_scan(tmp_path)
    (tmp_path / "fusion").mkdir()
    (tmp_path / "fusion" / "scan.json").write_text('{"format": "other"}', encoding="utf-8")
    with pytest.raises(JigError):
        read_scan(tmp_path)
    assert is_fusion_import(tmp_path)


def test_convert_recorded_scan(tmp_path):
    from jig.snapshot import store

    root = import_folder(tmp_path)
    r = convert(root)
    assert r == {"components": 43, "occurrences": 100, "joints": 22, "rigid_groups": 6, "issues": r["issues"],
                 "source_up_axis": "+y", "team_file_from": None}
    m = store.read_manifest(root)
    assert m.stage == "raw" and m.source_application == "Autodesk Fusion" and m.up_axis == "+z"
    assert m.source_up_axis == "+y" and len(m.source_to_robot) == 16
    assert [d.name for d in m.documents] == ["jig-test-robot", "Turret"]
    assert m.documents[0].is_root and m.documents[1].version == 1
    codes = {}
    for i in m.issues:
        codes.setdefault(i.code, []).append(i)
    # no STEP files here: every part with bodies is reported, hidden ones say so
    missing = {i.component: i.message for i in codes["geometry_not_exported"]}
    assert len(missing) == 34
    assert "hidden in Fusion" in missing["deck-plate"] and "hidden in Fusion" in missing["turret-cover"]
    assert "hidden in Fusion" not in missing["flywheel"]
    assert [i.joint for i in codes["joint_no_limits"]] == ["Turret"]
    assert set(codes) == {"geometry_not_exported", "joint_no_limits"}


def test_converted_structure_and_motion(tmp_path):
    from jig.snapshot import store

    root = import_folder(tmp_path)
    convert(root)
    s, mo = store.read_structure(root), store.read_motion(root)
    occ = {o.id: o for o in s.occurrences}
    assert occ["Chassis:1+Deck Plate:1"].hidden and occ["Turret:1+Turret Cover:1"].hidden
    assert sum(o.hidden for o in s.occurrences) == 2
    comp = {c.id: c for c in s.components}
    assert comp["flywheel"].linked and comp["flywheel"].document == "doc1"
    assert comp["2106-4008-0480-8mm-rex-shaft-48mm"].part_number.sku == "2106-4008-0480"
    assert comp["flywheel"].source_id and comp["flywheel"].fingerprint
    j = {x.name: x for x in mo.joints}
    # a joint inside the linked document, unproxied by Fusion, comes back with full paths
    assert j["Flywheel"].occurrence_one == "Turret:1+Flywheel:1" and j["Flywheel"].as_built
    assert np.allclose(j["Flywheel"].dofs[0].axis, (1, 0, 0))
    assert np.allclose(j["Flywheel"].dofs[0].origin_mm, (0, -40, 266))
    assert np.allclose(j["Lift"].dofs[0].axis, (0, 0, 1)) and j["Lift"].dofs[0].max_mm == pytest.approx(300)
    assert j["Turret"].dofs[0].limits == "none"
    assert np.allclose(j["Drive FL"].dofs[0].axis, (-1, 0, 0)) and j["Drive FL"].dofs[0].min_deg == pytest.approx(-360)
    assert {g.name for g in mo.rigid_groups} >= {"Turret Top"}


def test_changes_between_recorded_imports(tmp_path):
    prev = import_folder(tmp_path)
    cur = tmp_path / "import-v3"
    (cur / "fusion").mkdir(parents=True)
    shutil.copy(RECORDED / "scan-v3.json", cur / "fusion" / "scan.json")
    shutil.copy(RECORDED / "progress-v3.log", cur / "fusion" / "progress.log")
    shutil.copy(RECORDED / "export-state-v3.json", cur / "fusion" / "export-state.json")
    r = changes(prev, cur)
    assert r["parts_changed"] == ["flywheel"]
    assert r["steps_fetched"] == ["flywheel"] and len(r["steps_reused"]) == 33 and r["steps_missing"] == []
    assert {(d["document"], d["from"], d["to"]) for d in r["documents_changed"]} == {("jig-test-robot", 2, 3), ("Turret", 1, 2)}
    assert r["parts_added"] == r["parts_removed"] == r["occurrences_added"] == r["occurrences_removed"] == []


def _scan(name: str) -> dict:
    return json.loads((RECORDED / name).read_text(encoding="utf-8"))


def _renamed(scan: dict) -> dict:
    """The scan after the sandbox's documents were renamed in Fusion at the same versions: the
    data files keep their ids; the linked document's root component and its occurrence take the
    new name, so the occurrence ids under it change."""
    s = json.loads(json.dumps(scan))
    names = {"jig-test-robot": "jig-test-robot (rev 1)", "Turret": "Turret (rev 1)"}
    for d in s["documents"]:
        d["name"] = names[d["name"]]
    for c in s["components"]:
        if c["document"] != "root" and c["name"] == "Turret":
            c["name"], c["id"] = "Turret (rev 1)", "turret-rev-1"

    def seg(oid):
        return None if oid is None else "+".join("Turret (rev 1):1" if x == "Turret:1" else x for x in oid.split("+"))

    for o in s["occurrences"]:
        o["id"], o["parent"] = seg(o["id"]), seg(o["parent"])
        if o["name"] == "Turret:1":
            o["name"] = o["fusion_name"] = "Turret (rev 1):1"
    return s


def _folder(tmp_path: Path, name: str, scan: dict) -> Path:
    root = tmp_path / name
    (root / "fusion").mkdir(parents=True)
    (root / "fusion" / "scan.json").write_text(json.dumps(scan), encoding="utf-8")
    return root


def _turret_occurrences(scan: dict) -> list[str]:
    return [o["id"] for o in scan["occurrences"] if o["id"].split("+")[0] == "Turret:1"]


def test_renamed_documents_are_renames_not_new_documents(tmp_path):
    """Both sandbox documents renamed at the same versions: matched by their Fusion ids, every
    part and occurrence is the same one, and the two renames are reported as renames."""
    v3 = _scan("scan-v3.json")
    r = changes(_folder(tmp_path, "a", v3), _folder(tmp_path, "b", _renamed(v3)))
    assert r["documents_matched_by"] == "fusion_id"
    assert r["documents_changed"] == [
        {"document": "jig-test-robot (rev 1)", "change": "renamed", "from_name": "jig-test-robot", "to_name": "jig-test-robot (rev 1)"},
        {"document": "Turret (rev 1)", "change": "renamed", "from_name": "Turret", "to_name": "Turret (rev 1)"}]
    assert r["parts_added"] == r["parts_removed"] == r["parts_changed"] == []
    assert r["parts_renamed"] == [{"from": "turret", "to": "turret-rev-1"}]
    assert r["occurrences_added"] == r["occurrences_removed"] == []
    moved = {x["from"]: x["to"] for x in r["occurrences_renamed"]}
    assert set(moved) == set(_turret_occurrences(v3)) and len(moved) > 5
    assert moved["Turret:1+Flywheel:1"] == "Turret (rev 1):1+Flywheel:1"


def test_a_rename_with_a_new_version_reports_both(tmp_path):
    r = changes(_folder(tmp_path, "a", _scan("scan-v2.json")), _folder(tmp_path, "b", _renamed(_scan("scan-v3.json"))))
    assert {(d["from_name"], d["to_name"], d["from"], d["to"]) for d in r["documents_changed"]} == {
        ("jig-test-robot", "jig-test-robot (rev 1)", 2, 3), ("Turret", "Turret (rev 1)", 1, 2)}
    assert r["parts_changed"] == ["flywheel"]
    assert r["parts_added"] == r["parts_removed"] == r["occurrences_added"] == r["occurrences_removed"] == []


def test_component_keys_recorded_in_another_form_still_match(tmp_path):
    """An import from before components were keyed by document holds bare component ids; within
    the documents matched by id, the parts are matched by their own ids."""
    rev2 = _scan("scan-rev2.json")
    old = json.loads(json.dumps(rev2))
    for c in old["components"]:
        c["key"] = c["key"].rpartition("#")[2]
    for o in old["occurrences"]:
        o["component"] = o["component"].rpartition("#")[2]
    r = changes(_folder(tmp_path, "a", old), _folder(tmp_path, "b", _renamed(rev2)))
    assert r["parts_added"] == r["parts_removed"] == r["occurrences_added"] == r["occurrences_removed"] == []
    assert r["parts_renamed"] == [{"from": "turret", "to": "turret-rev-1"}]


def test_a_copy_with_the_same_name_is_a_new_document(tmp_path):
    """Another data file that happens to share the name is not the same document."""
    rev2 = _scan("scan-rev2.json")
    copy = json.loads(json.dumps(rev2))
    copy["documents"][1]["fusion_id"] = "urn:recorded:copy"
    for c in copy["components"]:
        c["key"] = c["key"].replace("urn:recorded:doc1#", "urn:recorded:copy#")
    for o in copy["occurrences"]:
        o["component"] = o["component"].replace("urn:recorded:doc1#", "urn:recorded:copy#")
    r = changes(_folder(tmp_path, "a", rev2), _folder(tmp_path, "b", copy))
    assert {(d["document"], d["change"]) for d in r["documents_changed"]} == {("Turret", "new"), ("Turret", "removed")}
    turret = sorted(c["id"] for c in rev2["components"] if c["document"] == "doc1")
    assert sorted(r["parts_added"]) == sorted(r["parts_removed"]) == turret


def test_documents_fall_back_to_names_without_ids(tmp_path):
    v3 = _scan("scan-v3.json")
    a, b = json.loads(json.dumps(v3)), _scan("scan-v3.json")
    for d in a["documents"] + b["documents"]:
        d.pop("fusion_id")
    r = changes(_folder(tmp_path, "a", a), _folder(tmp_path, "b", b))
    assert r["documents_matched_by"] == "name" and r["documents_changed"] == []
    b = _renamed(b)
    r = changes(_folder(tmp_path, "a2", a), _folder(tmp_path, "b2", b))
    assert {(d["document"], d["change"]) for d in r["documents_changed"]} == {
        ("jig-test-robot (rev 1)", "new"), ("Turret (rev 1)", "new"), ("jig-test-robot", "removed"), ("Turret", "removed")}
    assert r["parts_added"] == r["parts_removed"] == []  # the parts' keys still match


def test_recorded_scan_numbers_for_the_change():
    a, b = (json.loads((RECORDED / n).read_text(encoding="utf-8")) for n in ("scan-v2.json", "scan-v3.json"))
    fa = next(c for c in a["components"] if c["id"] == "flywheel")
    fb = next(c for c in b["components"] if c["id"] == "flywheel")
    assert fa["source"]["volume_mm3"] - fb["source"]["volume_mm3"] == pytest.approx(np.pi * 4**2 * 20, rel=1e-9)
    assert fb["source"]["face_count"] == fa["source"]["face_count"] + 1


# ---------------------------------------------------------------- CLI


def test_cli_import_script_defaults_to_the_ignored_robots_folder(tmp_path, local_config):
    from jig.cli import main

    out = tmp_path / "s.py"
    r = main(["fusion-import-script", "-o", str(out), "--doc-name", "Team Robot v2", "--local-config", str(local_config)])
    assert r == 0
    text = out.read_text(encoding="utf-8")
    # The path sits inside a JSON string inside Python source, so Windows backslashes are escaped there.
    assert str(tmp_path / "robots" / "Team-Robot-v2").replace("\\", "") in text.replace("\\", "")


def test_cli_import_changes(tmp_path, capsys):
    from jig.cli import main

    prev = import_folder(tmp_path)
    cur = tmp_path / "v3"
    (cur / "fusion").mkdir(parents=True)
    shutil.copy(RECORDED / "scan-v3.json", cur / "fusion" / "scan.json")
    assert main(["fusion-import-changes", str(prev), str(cur)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["parts_changed"] == ["flywheel"]


def test_folder_check_in_the_plan_and_runtime(tmp_path):
    plan = import_plan(tmp_path, "Robot", folder="/robot/assemblies/")
    assert plan["folder"] == "robot/assemblies"
    text = script_text(plan)
    assert "is in folder %r, not %r" in text
    # a link inside a linked document has no readable documentReference; the scan falls back
    assert "def linked_document(occ)" in text and "parentDesign.parentDocument.dataFile" in text


def runtime_functions(*names):
    """Pure helper functions from the Fusion-side runtime, without Fusion."""
    from jig.fusion.importer import RUNTIME

    tree = ast.parse(RUNTIME.read_text(encoding="utf-8"))
    ns: dict = {"re": __import__("re")}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            code = compile(ast.Module(body=[node], type_ignores=[]), "import_runtime", "exec")
            eval(code, ns)
    return [ns[n] for n in names]


def test_component_ids_never_collide():
    _, unique_ids = runtime_functions("slug", "unique_ids")
    assert unique_ids(["Roller", "Roller", "Roller 2", "roller-2", "Roller"]) == ["roller", "roller-2", "roller-2-2", "roller-2-3", "roller-3"]
    ids = unique_ids(["A b", "a-b", "A B", "", "?"])
    assert len(set(ids)) == 5 and ids[3] == "part" and ids[4] == "part-2"


def test_convert_refuses_colliding_ids(tmp_path):
    root = import_folder(tmp_path)
    scan = json.loads((root / "fusion" / "scan.json").read_text(encoding="utf-8"))
    scan["components"][1]["id"] = scan["components"][0]["id"]
    (root / "fusion" / "scan.json").write_text(json.dumps(scan), encoding="utf-8")
    with pytest.raises(JigError) as e:
        convert(root)
    assert e.value.code == "duplicate_component_ids"


def test_runtime_files_are_utf8():
    """Part names carry characters such as the degree sign; Fusion's Python may default to ASCII."""
    import re

    from jig.fusion.importer import RUNTIME

    opens = re.findall(r"\bopen\([^\n]*", RUNTIME.read_text(encoding="utf-8"))
    assert opens and all("encoding='utf-8'" in o for o in opens if "'rb'" not in o)


def test_component_key_includes_the_document():
    """Fusion keeps Component.id when a document is copied; a robot linking a document and its copies
    must not merge their components."""
    from jig.fusion.importer import RUNTIME

    text = RUNTIME.read_text(encoding="utf-8")
    assert "def component_key(comp)" in text and "comp_key = component_key" in text
    assert "out[component_key(c)] = c" in text and "out[c.id] = c" not in text


def test_mesh_fallback_counts_as_done():
    text = script_text(import_plan("/x", "Robot"))
    assert "an earlier run fell back to a mesh" in text


def test_body_with_failed_physical_properties_is_flagged(tmp_path):
    """Fusion can report volume and mass 0 for a closed solid (seen in a real robot); the scan
    falls back to BRepBody.volume and marks the body, and the import says Fusion's mass leaves it out."""
    from jig.snapshot import store

    root = import_folder(tmp_path)
    p = root / "fusion" / "scan.json"
    scan = json.loads(p.read_text(encoding="utf-8"))
    c = next(c for c in scan["components"] if c["bodies"])
    c["bodies"][0].update({"physical_properties_failed": True, "com_mm": None})
    p.write_text(json.dumps(scan), encoding="utf-8")
    convert(root)
    issues = [i for i in store.read_manifest(root).issues if i.code == "source_mass_missing"]
    assert [i.component for i in issues] == [c["id"]] and "mass totals leave it out" in issues[0].message
    body = next(x for x in store.read_structure(root).components if x.id == c["id"]).bodies[0]
    assert body.com_mm is None
    text = script_text(import_plan("/x", "Robot"))
    assert "if pp.volume <= 0 and b.volume > 0:" in text and "'physical_properties_failed': True" in text


def test_out_of_date_message_when_only_a_nested_link_is_behind():
    (msg,) = runtime_functions("out_of_date_message")
    assert msg("Arm", 4, 6) == "linked document 'Arm': v4 used, v6 is the latest"
    assert "is at its latest version (v6)" in msg("Arm", 6, 6) and "a document it links is out of date" in msg("Arm", 6, 6)
