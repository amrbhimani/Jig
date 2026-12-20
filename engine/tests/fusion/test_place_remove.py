"""Parts a new part replaces (plugin Run B, fault P3): the brief's `replaces` (and `remove`) list
robot occurrences that will not be there with the new part. The placement plan deletes them from
the robot copy before the parts go in, so neither Fusion's interference check nor jig.audit sees
them; the result lists them, fusion-place-compare checks they went, and verify checks a fresh import
no longer has them. With no `replaces`, clashes with existing parts are reported as before."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from fusion import fakefusion as ff
from jig.core import JigError
from jig.fusion import place
from jig.fusion.place import compare, make_place_plan, verify_import

FIN_DIR = Path(__file__).parents[2] / "examples" / "briefs" / "transfer-fin"
COPY = "jig-test-robot - Jig copy"
WHIPS = ["Transfer:1+Surgical Tubing Whip (36.5mm):1", "Transfer:1+Surgical Tubing Whip (36.5mm):2"]


@pytest.fixture(scope="module")
def snapshot_dir(tmp_path_factory) -> Path:
    from jig.testrobot.write import make_snapshot

    out = tmp_path_factory.getbasetemp() / "robots" / "clean"
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, faults=set())
    return out / "snapshot"


@pytest.fixture(scope="module")
def local_config(tmp_path_factory):
    p = tmp_path_factory.mktemp("cfg") / "jig-local.json"
    p.write_text(json.dumps({"fusion": {
        "sandbox_hub": "HUB_1", "sandbox_project": "PROJECT_2", "sandbox_project_id": "ID_3",
        "sandbox_folders": ["parts", "test-robot", "export-checks"],
        "team_hub_read_only": "TEAM_4", "team_project_read_only": "TEAM_5"}}), encoding="utf-8")
    return p


def _brief(tmp_path, replaces=(), remove=()) -> Path:
    d = tmp_path / "brief"
    shutil.copytree(FIN_DIR, d)
    b = json.loads((d / "brief.json").read_text(encoding="utf-8"))
    next(p for p in b["parts"] if p["id"] == "fin")["replaces"] = list(replaces)
    if remove:
        b["remove"] = [{"occurrence": o, "reason": "taken off", "source": "S1"} for o in remove]
    (d / "brief.json").write_text(json.dumps(b), encoding="utf-8")
    return d / "brief.json"


def _plan(brief, snapshot_dir, local_config, **kw):
    return make_place_plan(brief, snapshot_dir, copy_name=COPY, source_up="+y", local_config=local_config,
                           parts=["fin"], **kw)


@pytest.fixture(scope="module")
def replaced(tmp_path_factory, snapshot_dir, local_config):
    return _plan(_brief(tmp_path_factory.mktemp("r"), WHIPS), snapshot_dir, local_config)


def test_the_plan_removes_what_the_part_replaces(replaced):
    plan, expect = replaced
    assert [r["occurrence"] for r in plan["remove"]] == WHIPS
    assert all(r["reason"] == "replaced by the new part 'Transfer fin'" and r["with"] == [] for r in plan["remove"])
    assert expect["remove"] == plan["remove"]
    assert not set(WHIPS) & set(plan["interference"]["neighbours"])
    assert not any(set(WHIPS) & set(c) for c in expect["audit"]["clashes"])
    assert not any(set(WHIPS) & set(c["parts"]) for c in expect["audit"]["contacts"])


def test_no_replaces_removes_nothing(tmp_path, snapshot_dir, local_config):
    plan, expect = _plan(_brief(tmp_path), snapshot_dir, local_config, audit=False)
    assert plan["remove"] == [] and expect["remove"] == []


def test_brief_remove_list_is_removed_with_children(tmp_path, snapshot_dir, local_config):
    plan, _ = _plan(_brief(tmp_path, remove=["Intake:1"]), snapshot_dir, local_config, audit=False)
    (r,) = plan["remove"]
    assert r["occurrence"] == "Intake:1" and r["reason"] == "taken off" and r["with"]
    assert all(w.startswith("Intake:1+") for w in r["with"])


@pytest.mark.parametrize("replaces, code", [
    (["Transfer:1+Whip Hub:1"], "brief_invalid"),          # the fin mounts on it: the brief itself refuses
    (["Turret:1+Turret Plate:1"], "removed_in_linked"),    # inside a linked document
    (["Transfer:1+No Such Part:1"], "unknown_occurrence"),
])
def test_removal_refusals(tmp_path, snapshot_dir, local_config, replaces, code):
    with pytest.raises(JigError) as e:
        _plan(_brief(tmp_path, replaces), snapshot_dir, local_config, audit=False)
    assert e.value.code == code


def _report(plan, expect, gone=True):
    return {"ok": True, "version": 2,
            "removed": [{"occurrence": r["occurrence"], "reason": r["reason"], "with": len(r["with"]), "gone": gone}
                        for r in plan["remove"]],
            "placements": [{"occurrence": p["occurrence"], "placement_fusion_mm": p["placement_fusion_mm"], "linked": True}
                           for p in plan["parts"]],
            "motion": [{"part": m["part"], "joint": m["joint"], "part_moved_mm": 7.5, "part_turned_deg": 90.0,
                        "relative_to_mount_diff_mm": 0.0, "vs_snapshot_diff_mm": 0.0, "vs_snapshot_diff_deg": 0.0,
                        "restored_diff_mm": 0.0, "ok": True} for m in plan["motion_tests"]],
            "interference": {"bodies": 3, "results": 0, "pairs": [], "time_s": 0.1}}


def test_compare_checks_the_removed_parts_went(replaced):
    plan, expect = replaced
    ok = compare(expect, _report(plan, expect))
    rows = [r for r in ok["rows"] if r["check"] == "removed from the copy"]
    assert [r["part"] for r in rows] == WHIPS and all(r["ok"] for r in rows)
    bad = compare(expect, _report(plan, expect, gone=False))
    assert not bad["ok"]
    missing = compare(expect, {k: v for k, v in _report(plan, expect).items() if k != "removed"})
    assert not missing["ok"]


def test_verify_wants_them_gone(replaced, snapshot_dir):
    from jig.snapshot.loader import load
    from jig.snapshot.overlay import NewPart, Overlay

    _, expect = replaced
    snap = load(snapshot_dir)
    rows_of = lambda r: [x for x in r["rows"] if x.get("check") == "removed"]
    still = verify_import(expect, snap)  # the robot as it was: the whips are still there
    assert not still["ok"] and all(x["still_there"] for x in rows_of(still))

    class Gone:  # the snapshot after the copy lost the whips
        def __init__(self, s):
            self.s = s
            self.occurrences = {k: v for k, v in s.occurrences.items() if k not in WHIPS}

        def __getattr__(self, n):
            return getattr(self.s, n)

    assert all(x["ok"] for x in rows_of(verify_import(expect, Gone(snap))))
    assert NewPart and Overlay  # imported for the reader: verify's other rows are covered in test_place


# ---------------------------------------------------------------- the runtime


class Occ:
    def __init__(self, path, store, ctx=None, referenced=False, comp=None, on_delete=None):
        self.fullPathName, self.store, self.assemblyContext, self.isReferencedComponent = path, store, ctx, referenced
        self.component = NS(name=comp or path.split("+")[-1].rsplit(":", 1)[0])
        self.on_delete = on_delete
        self.rigidGroups = []
        self.name = path.split("+")[-1]

    def deleteMe(self):
        for k in [k for k in self.store if k == self.fullPathName or k.startswith(self.fullPathName + "+")]:
            del self.store[k]
        if self.on_delete:
            self.on_delete()


def _transfer(store=None, **kw):
    store = {} if store is None else store
    t = Occ("Transfer:1", store)
    store["Transfer:1"] = t
    for path in [*WHIPS, "Transfer:1+Whip Hub:1"]:
        store[path] = Occ(path, store, ctx=t, on_delete=kw.get(path))
    return store


def _placer(monkeypatch, plan, store, sick=None):
    g = ff.load_runtime(monkeypatch, place.RUNTIME, ff.app())
    p = g["Placer"].__new__(g["Placer"])
    p.plan = plan
    p.design = None  # no timeline to check unless a test gives one
    p.root = NS(name="root")
    p.occurrences_by_id = lambda: dict(store)
    if sick is not None:
        p.unhealthy_steps = sick
    return p


def _plan_of(*occ):
    return {"remove": [{"occurrence": o, "reason": "replaced", "with": []} for o in occ]}


def test_runtime_deletes_and_reports(monkeypatch):
    store = _transfer()
    rows = _placer(monkeypatch, _plan_of(*WHIPS), store).remove_occurrences()
    assert [r["occurrence"] for r in rows] == WHIPS and all(r["gone"] for r in rows)
    assert not any("restored_by_fusion_and_deleted" in r for r in rows)
    assert set(store) == {"Transfer:1", "Transfer:1+Whip Hub:1"}


def test_runtime_deletes_what_fusion_restores_from_a_paste(monkeypatch):
    """Seen in Fusion on the revision 1 robot: whip 2 was cut and pasted into Transfer; deleting it
    undid the paste and left 'Surgical Tubing Whip (37.5mm):2' at the root."""
    leaf = WHIPS[1].split("+")[-1]
    store = {}

    def restore():
        store[leaf] = Occ(leaf, store)

    _transfer(store, **{WHIPS[1]: restore})
    rows = _placer(monkeypatch, _plan_of(*WHIPS), store).remove_occurrences()
    assert rows[1]["restored_by_fusion_and_deleted"] == [leaf] and all(r["gone"] for r in rows)
    assert set(store) == {"Transfer:1", "Transfer:1+Whip Hub:1"}


def test_runtime_stops_when_something_else_appears(monkeypatch):
    store = {}
    _transfer(store, **{WHIPS[0]: lambda: store.update({"Other:1": Occ("Other:1", store)})})
    with pytest.raises(Exception, match="brought 'Other:1' into the copy"):
        _placer(monkeypatch, _plan_of(WHIPS[0]), store).remove_occurrences()


def test_runtime_stops_when_more_goes_than_planned(monkeypatch):
    """A component used twice loses the occurrence in both uses."""
    store = {}
    _transfer(store, **{WHIPS[0]: lambda: store.pop("Transfer:1+Whip Hub:1")})
    with pytest.raises(Exception, match=r"lost \['Transfer:1\+Whip Hub:1'\]"):
        _placer(monkeypatch, _plan_of(WHIPS[0]), store).remove_occurrences()


def test_runtime_stops_when_a_timeline_step_fails(monkeypatch):
    calls = iter([["Old warning"], ["Old warning", "Transfer Rotor A"]])
    p = _placer(monkeypatch, _plan_of(WHIPS[0]), _transfer(), sick=lambda: next(calls))
    with pytest.raises(Exception, match="timeline steps fail after the deletion: \\['Transfer Rotor A'\\]"):
        p.remove_occurrences()


def test_runtime_refuses_inside_a_linked_component(monkeypatch):
    store = {}
    turret = Occ("Turret:1", store, referenced=True)
    store["Turret:1"] = turret
    store["Turret:1+Turret Plate:1"] = Occ("Turret:1+Turret Plate:1", store, ctx=turret)
    with pytest.raises(Exception, match="linked component"):
        _placer(monkeypatch, _plan_of("Turret:1+Turret Plate:1"), store).remove_occurrences()
    assert "Turret:1+Turret Plate:1" in store


class Group:
    def __init__(self, name, comp, members, log):
        self.name, self.parentComponent, self.occurrences, self.log = name, comp, members, log
        self.timelineObject = NS(rollTo=lambda before: log.append(("rollTo", name, before)))

    def setOccurrences(self, coll, include_children):
        self.log.append(("set", self.name, [o.name for o in coll.items], include_children))
        return True

    def deleteMe(self):
        self.log.append(("delete group", self.name))


class Coll:
    def __init__(self):
        self.items = []

    def add(self, o):
        self.items.append(o)


def test_runtime_takes_removed_parts_out_of_their_rigid_groups_first(monkeypatch):
    """Seen in Fusion: deleting the hub and two whips left the rigid group 'Transfer Rotor A' failing.
    The group keeps the shaft and pulley; a group left with one member is deleted."""
    log = []
    store = _transfer()
    t = store["Transfer:1"]
    tcomp = NS(name="Transfer")
    shaft, pulley = Occ("Transfer:1+Shaft:1", store, ctx=t), Occ("Transfer:1+Pulley:1", store, ctx=t)
    store.update({"Transfer:1+Shaft:1": shaft, "Transfer:1+Pulley:1": pulley})
    hub = store["Transfer:1+Whip Hub:1"]
    rotor = Group("Transfer Rotor A", tcomp, [shaft, hub, store[WHIPS[0]], store[WHIPS[1]], pulley], log)
    pair = Group("Whip pair", tcomp, [store[WHIPS[0]], store[WHIPS[1]], hub], log)
    for o in (hub, store[WHIPS[0]], store[WHIPS[1]]):
        o.rigidGroups = [rotor] + ([pair] if o is not hub else [])
    by_name = {o.name: o for o in store.values()}
    tcomp.occurrences = NS(itemByName=by_name.get)
    tcomp.rigidGroups = NS(itemByName={"Transfer Rotor A": rotor, "Whip pair": pair}.get)
    t.component = tcomp
    p = _placer(monkeypatch, _plan_of("Transfer:1+Whip Hub:1", *WHIPS), store)
    p.design = NS(timeline=NS(moveToEnd=lambda: log.append(("moveToEnd",))))
    p.unhealthy_steps = list
    monkeypatch.setattr(type(p).run.__globals__["adsk"].core, "ObjectCollection", NS(create=Coll), raising=False)
    rows = p.remove_occurrences()
    assert log == [("rollTo", "Transfer Rotor A", True), ("set", "Transfer Rotor A", ["Shaft:1", "Pulley:1"], False),
                   ("moveToEnd",), ("delete group", "Whip pair")]
    assert rows[0]["rigid_groups"] == [{"group": "Transfer Rotor A", "dropped": ["Surgical Tubing Whip (36.5mm):1",
                                        "Surgical Tubing Whip (36.5mm):2", "Whip Hub:1"], "deleted": False}]
    assert {x["group"] for x in rows[1]["rigid_groups"]} == {"Transfer Rotor A", "Whip pair"}
    assert all(r["gone"] for r in rows)
