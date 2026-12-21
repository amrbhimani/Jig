"""jig.parts: the library data, lookup, the size and mass comparison, and the snapshot check on the
test robot, clean and with one channel modelled 8 mm short."""

from __future__ import annotations

import json
import re
from importlib import resources
from pathlib import Path

import pytest

from jig.core import JigError
from jig.parts import (
    audit_findings,
    check_component,
    check_snapshot,
    load_library,
    lookup,
    lookup_dict,
    match_envelope,
)
from jig.snapshot.models import Body, Component, SourceCheck
from jig.snapshot.partnumbers import parse_part_number

SKILL_REFS = Path(__file__).resolve().parents[3] / "plugin" / "skills" / "ftc-parts" / "references"


def comp(name: str, size, *, mass_g=None, density=None, volume=None, cid="c1") -> Component:
    lo = [-s / 2 for s in size]
    hi = [s / 2 for s in size]
    return Component(
        id=cid, name=name, part_number=parse_part_number(name),
        bodies=[Body(name="Body1", mass_g=mass_g, density_g_per_cm3=density, volume_mm3=volume)],
        source=SourceCheck(volume_mm3=volume or 1.0, bbox_min_mm=lo, bbox_max_mm=hi, face_count=6,
                           com_mm=[0, 0, 0], mass_g=mass_g),
    )


# ---------------------------------------------------------------- the data


def test_every_value_names_a_known_source():
    lib = load_library()
    for e in [*lib["families"].values(), *lib["parts"]]:
        for key, d in e["dims"].items():
            assert d["source"] in lib["sources"], (e.get("part_number") or e["name"], key)
            assert d["value"] is not None and d["value"] != ""
    for s in lib["sources"].values():
        assert s["ref"].startswith("plugin/skills/ftc-parts/references/")


def test_envelope_dims_exist_and_part_numbers_are_unique():
    lib = load_library()
    pns = [p["part_number"] for p in lib["parts"]]
    assert len(pns) == len(set(pns))
    for p in lib["parts"]:
        e = lookup(p["part_number"])
        assert e is not None and e.listed
        for item in e.envelope:
            assert item["dim"] in e.dims, (p["part_number"], item["dim"])


def test_listed_part_numbers_appear_in_the_skill_references():
    """Each listed part number is named in the skill's reference files, alone or in a range
    or SKU pattern the reference gives (1120-00NN-LLLL, 1501-0006-LLL0, REV-41-1740 to -1755)."""
    text = (SKILL_REFS / "gobilda.md").read_text("utf-8") + (SKILL_REFS / "rev.md").read_text("utf-8")
    patterns = ["1120-00NN-LLLL", "1501-0006-LLL0"]
    slashed = set()
    for head, first, rest in re.findall(r"(\d{4}-\d{4}-)(\d{4})((?:/\d{2,4})+)", text):
        slashed.add(head + first)
        for tail in rest.strip("/").split("/"):
            slashed.add(head + first[: 4 - len(tail)] + tail)
    for p in load_library()["parts"]:
        pn = p["part_number"]
        bare = pn.removeprefix("REV-")
        if pn in text or bare in text:
            continue
        num = bare.split("-")[-1]
        if pn.startswith("REV-") and (f"(-{num})" in text or f"/ -{num}" in text):  # "88 (-1772)", "3334 / -3336"
            continue
        if pn in slashed:  # "1601-0014-0004/0005", "2800-0004-0012/14/16"
            continue
        assert pn.startswith(("1120-", "1501-")), pn
        assert any(pat in text for pat in patterns)


def test_numbers_in_the_library_are_in_the_skill_references():
    """Every numeric value that is not marked derived appears in the reference row text."""
    text = (SKILL_REFS / "gobilda.md").read_text("utf-8") + (SKILL_REFS / "rev.md").read_text("utf-8")
    nums = {float(n) for n in re.findall(r"(?<![\d.])\d+(?:\.\d+)?", text)}
    lib = load_library()
    for e in [*lib["families"].values(), *lib["parts"]]:
        for key, d in e["dims"].items():
            v = d["value"]
            if isinstance(v, (int, float)) and "derived" not in d.get("note", "") and key not in ("bore_count",):
                assert float(v) in nums or key == "length_mm", (e.get("part_number") or e["name"], key, v)


def test_library_ships_in_the_package():
    text = resources.files("jig.parts").joinpath("data", "library.json").read_text("utf-8")
    assert json.loads(text)["format"] == 1


# ---------------------------------------------------------------- lookup


def test_lookup_by_part_number_and_by_name():
    e = lookup("1120-0015-0384")
    assert e.listed and e.value("length_mm") == 384 and e.value("width_mm") == 48
    assert lookup("1120-0015-0384 U-Channel (15 Hole, 384mm) v3:2").part_number == "1120-0015-0384"
    assert lookup("REV-41-1300 Core Hex Motor").value("body_length_mm") == 95.72
    assert lookup("rev_41_1300").part_number == "REV-41-1300"


def test_family_only_part_is_not_listed():
    e = lookup("2106-4008-1000")
    assert e is not None and not e.listed
    assert e.value("across_corners_mm") == 8 and e.value("length_mm") is None


def test_unknown_part_numbers():
    assert lookup("9999-0014-0096") is None
    assert lookup("no number here") is None
    with pytest.raises(JigError) as err:
        lookup_dict("9999-0014-0096")
    assert err.value.code == "part_not_in_library"
    with pytest.raises(JigError) as err:
        lookup_dict("Grip wheel")
    assert err.value.code == "no_part_number"


def test_lookup_dict_carries_sources():
    d = lookup_dict("5203-2402-0019")
    assert d["dims"]["mass_g"]["value"] == 437
    assert d["dims"]["mass_g"]["url"].startswith("https://www.gobilda.com/")
    assert "derived" in d["dims"]["overall_length_mm"]["note"]


# ---------------------------------------------------------------- comparison


def test_match_envelope_pairs_by_smallest_worst_difference():
    pairs = match_envelope([("length_mm", 384.0), ("width_mm", 48.0), ("height_mm", 48.0)], [48.0, 376.0, 48.0])
    assert {k: m for k, _, m in pairs}["length_mm"] == 376.0


def test_channel_passes_and_short_channel_mismatches():
    name = "1120-0015-0384 U-Channel"
    good = check_component(comp(name, (384, 48, 48)), lookup(name))
    assert good["status"] == "pass"
    short = check_component(comp(name, (376, 48, 48)), lookup(name))
    assert short["status"] == "mismatch"
    bad = [c for c in short["checks"] if not c["ok"]]
    assert len(bad) == 1 and bad[0]["dim"] == "length_mm" and bad[0]["diff_mm"] == -8.0
    within = check_component(comp(name, (384.4, 48, 47.7)), lookup(name))
    assert within["status"] == "pass"


def test_box_axes_do_not_matter():
    name = "REV-41-1300 Core Hex Motor"
    assert check_component(comp(name, (34.5, 95.72, 36.47)), lookup(name))["status"] == "pass"


def test_mass_compared_where_published():
    name = "5203-2402-0019 Yellow Jacket"
    ok = check_component(comp(name, (37.5, 37.5, 139.9), mass_g=440), lookup(name))
    assert ok["status"] == "pass" and any(c["what"] == "mass" for c in ok["checks"])
    heavy = check_component(comp(name, (37.5, 37.5, 139.9), mass_g=600), lookup(name))
    assert heavy["status"] == "mismatch"
    derived = check_component(comp(name, (37.5, 37.5, 139.9), density=3.5, volume=125000), lookup(name))
    m = next(c for c in derived["checks"] if c["what"] == "mass")
    assert m["modelled_g"] == 437.5 and m["measured_from"] == "volume x density"


def test_unknowns_are_never_a_pass():
    wheel = check_component(comp("3614-0014-0096 Grip Wheel", (96, 96, 38)), None)
    assert wheel["status"] == "unknown" and wheel["checks"] == []
    shaft = check_component(comp("2106-4008-1000 REX Shaft", (8, 8, 100)), lookup("2106-4008-1000"))
    assert shaft["status"] == "unknown" and all(c["ok"] for c in shaft["checks"])
    nothing = check_component(comp("REV-41-1291 HD Hex", (38, 38, 80)), lookup("REV-41-1291"))
    assert nothing["status"] == "unknown" and nothing["checks"] == []


def test_family_size_mismatch_still_reported():
    r = check_component(comp("2106-4008-1000 REX Shaft", (10, 10, 100)), lookup("2106-4008-1000"))
    assert r["status"] == "mismatch"


# ---------------------------------------------------------------- the test robot


def _short_channel_robot(out: Path) -> Path:
    """The clean test robot with its 15-hole side rails modelled 376 mm long, still named 384."""
    from jig.testrobot.recipes import box, cut, cyl, cyl_z, union
    from jig.testrobot.robot import _grid_points, make_robot
    from jig.testrobot.write import write_robot

    robot, _, _ = make_robot(set())
    length, n = 376.0, 15
    L2 = length / 2
    body = union(box((-L2, -24, 0), (L2, 24, 2.5)), box((-L2, 21.5, 0), (L2, 24, 48)), box((-L2, -24, 0), (L2, -21.5, 48)))
    bores, _ = _grid_points(384.0, n)
    tools = [cyl_z(-1, 3.5, b, 0, 7.0) for b in bores if abs(b) < L2 - 7] + [cyl((b, -25, 24), (0, 1, 0), 7.0, 50) for b in bores if abs(b) < L2 - 7]
    parts = []
    for p in robot.parts:
        if p.id == "u-channel-384":
            b0 = p.bodies[0]
            p = p.model_copy(update={"bodies": [b0.model_copy(update={"solid": cut(body, *tools)})]})
        parts.append(p)
    robot = robot.model_copy(update={"parts": parts})
    write_robot(robot, out, imported_at="2026-12-15T00:00:00Z")
    return out


@pytest.fixture(scope="session")
def clean_snapshot(tmp_path_factory):
    from jig.snapshot.loader import load
    from jig.testrobot.write import make_snapshot

    out = tmp_path_factory.getbasetemp() / "robots" / "clean"
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, faults=set())
    return load(out / "snapshot")


@pytest.fixture(scope="session")
def short_snapshot(tmp_path_factory):
    from jig.snapshot.loader import load

    return load(_short_channel_robot(tmp_path_factory.getbasetemp() / "robots" / "short-channel"))


def _by_pn(rep):
    out = {}
    for r in rep["results"]:
        out.setdefault(r["part_number"], []).append(r)
    return out


@pytest.fixture(scope="session")
def rev2_snapshot(tmp_path_factory):
    from jig.snapshot.loader import load
    from jig.testrobot.write import make_snapshot

    out = tmp_path_factory.getbasetemp() / "robots" / "clean-r2"
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, faults=set(), revision=2)
    return load(out / "snapshot")


def test_clean_test_robot(clean_snapshot):
    """Revision 3 draws its bought parts to their published sizes and gives no made-up part numbers:
    every part with a number is checked and passes."""
    rep = check_snapshot(clean_snapshot, holes=True)
    res = _by_pn(rep)
    for pn in ("1120-0015-0384", "1120-0013-0336", "5203-2402-0019", "5203-2402-0005", "REV-41-1300",
               "2106-4008-0480", "2106-4008-1200", "2800-0004-0008", "3417-4008-0016", "3614-0014-0096"):
        assert all(r["status"] == "pass" for r in res[pn]), pn
    assert rep["counts"]["mismatch"] == rep["counts"]["unknown"] == 0
    findings, unknowns, checked = audit_findings(clean_snapshot, holes=True)
    assert findings == [] and unknowns == [] and checked["pass"] == checked["parts_checked"] > 10


def test_revision_2_pulley_and_numbers_not_in_the_library(rev2_snapshot):
    """Revision 2 (as built in Fusion) draws the 16T pulley 24 mm across where goBILDA publishes a
    28 mm flange and the wheel 38 mm wide where the 3614 is 32, and names goRAIL, belt and REX
    lengths goBILDA does not sell: two findings, and the unlisted numbers as ONE grouped unknown,
    never a pass."""
    rep = check_snapshot(rev2_snapshot)
    res = _by_pn(rep)
    pulley = res["3417-4008-0016"][0]
    assert pulley["status"] == "mismatch"
    assert {c["published_mm"] for c in pulley["checks"] if not c["ok"]} == {28.0}
    flange = [c for c in pulley["checks"] if c["dim"] == "flange_od_mm"]
    assert len(flange) == 1 and flange[0]["axes"] == 2  # a diameter is one check, not one per axis
    assert rep["counts"]["mismatch"] == 2
    findings, unknowns, checked = audit_findings(rev2_snapshot)
    diffs = sorted(v for f in findings for k, v in f["numbers"].items() if k.endswith("_diff_mm"))
    assert diffs == [-4.0, 6.0]
    (u,) = unknowns
    assert u["kind"] == "parts_not_in_library" and u["check"] == "parts"
    nums = u["numbers"]["part_numbers"]
    assert {"1109-0024-0360", "3412-0009-0280", "2106-4008-1000", "2106-4008-1800", "2106-4008-2120"} <= set(nums)
    assert all(n in u["summary"] for n in nums) and checked["not_in_library"] == len(nums)


def test_planted_short_channel(clean_snapshot, short_snapshot):
    rep = check_snapshot(short_snapshot)
    rails = _by_pn(rep)["1120-0015-0384"]
    assert len(rails) == 1 and rails[0]["status"] == "mismatch"
    bad = [c for c in rails[0]["checks"] if not c["ok"]]
    assert [(c["dim"], c["published_mm"], c["modelled_mm"], c["diff_mm"]) for c in bad] == [("length_mm", 384.0, 376.0, -8.0)]
    assert len(rails[0]["occurrences"]) == 2
    assert rep["counts"]["mismatch"] == check_snapshot(clean_snapshot)["counts"]["mismatch"] + 1

    findings, unknowns, checked = audit_findings(short_snapshot)
    f = next(f for f in findings if "1120-0015-0384" in f["summary"])
    assert f["check"] == "parts" and f["severity"] == "warning" and f["confidence"] == "measured"
    assert f["numbers"]["length_mm_diff_mm"] == -8.0 and f["limit"]["tolerance_mm"] == 0.5
    assert set(f["parts"]) == set(rails[0]["occurrences"])
    assert unknowns == []
    assert checked["mismatch"] == rep["counts"]["mismatch"]


def test_bore_count_and_pitch(clean_snapshot, short_snapshot):
    clean = _by_pn(check_snapshot(clean_snapshot, holes=True))["1120-0015-0384"][0]
    assert clean["status"] == "pass"
    assert {c["dim"]: c.get("modelled", c.get("modelled_mm")) for c in clean["checks"] if c["what"] == "bores"} == {
        "bore_count": 15, "bore_pitch_mm": 24.0}
    # Cut 4 mm off each end, the rail keeps all 15 bores at 24 mm: only its length is wrong.
    short = _by_pn(check_snapshot(short_snapshot, holes=True))["1120-0015-0384"][0]
    assert [c["dim"] for c in short["checks"] if not c["ok"]] == ["length_mm"]


def test_cli(clean_snapshot, capsys):
    from jig.cli import main

    main(["parts", "lookup", "REV-41-1300"])
    assert json.loads(capsys.readouterr().out)["dims"]["body_height_mm"]["value"] == 36.47
    main(["parts", "check", str(clean_snapshot.root)])
    d = json.loads(capsys.readouterr().out)
    assert d["status"] == "pass" and d["results"] == [] and d["counts"]["pass"] > 10


# ---------------------------------------------------------------- inside jig audit


def test_parts_check_runs_in_the_audit(tmp_path_factory, clean_snapshot):
    """`jig audit` runs the parts check: the clean robot has nothing to report, the faulty one has
    its planted pulley mismatch (fault 14), scored with its numbers; with a focus, only the focus's
    parts are checked."""
    from jig import audit
    from jig.testrobot.write import make_snapshot

    clean = audit.run(clean_snapshot.root, checks=["parts"])
    assert clean.findings == [] and clean.unknowns == [] and clean.checked["parts"]["pass"] > 10
    out = tmp_path_factory.getbasetemp() / "robots" / "parts-fault"
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, faults={"parts_mismatch"})
    rep = audit.run(out / "snapshot", checks=["parts"])
    truth = json.loads((out / "ground-truth.json").read_text(encoding="utf-8"))
    sc = audit.score(rep, truth)
    assert sc["faults"] == sc["found"] == sc["found_with_numbers"] == 1 and sc["ok"], sc
    pulley = rep.findings[0]["parts"][0]
    other = next(o for o in clean_snapshot.occurrences if "1120-0015-0384" in o)
    focused = audit.run(out / "snapshot", checks=["parts"], focus=[other])
    assert focused.findings == [] and focused.checked["parts"]["parts_checked"] == 1
    assert audit.run(out / "snapshot", checks=["parts"], focus=[pulley]).findings


def test_a_part_modelled_at_an_angle_is_measured_in_its_own_box():
    from build123d import Box, Rot

    name = "1121-0001-0048 Low-Side U-Channel"
    turned = (Rot(0, 0, 30) * Box(48, 48, 12)).wrapped
    lying = comp(name, (65.57, 65.57, 12))
    assert check_component(lying, lookup(name))["status"] == "mismatch"
    r = check_component(lying, lookup(name), exact_fn=lambda: turned)
    assert r["status"] == "pass" and "at the angle" in r["checks"][0]["measured_from"], r
    short = (Rot(0, 0, 30) * Box(48, 40, 12)).wrapped  # really the wrong size: still a mismatch
    assert check_component(lying, lookup(name), exact_fn=lambda: short)["status"] == "mismatch"


def test_mass_at_the_default_material_is_not_compared():
    """A battery left at the design's default Steel weighs three times the real one: that says
    nothing about the part (the modelling check reports the material)."""
    name = "REV-31-1302 Slim Battery"
    c = comp(name, (1, 1, 1), density=7.85, volume=226000)
    c.bodies[0].material = "Steel"
    mass = lambda r: [x for x in r["checks"] if x["what"] == "mass"]
    assert not mass(check_component(c, lookup(name)))[0]["ok"]
    r = check_component(c, lookup(name), default_material="Steel")
    assert not mass(r) and any("design's default (Steel)" in u for u in r["unknown"]) and r["status"] != "pass"


def test_pieces_of_a_numbered_assembly_are_not_the_part(clean_snapshot):
    """A servo drawn as case and stickers: the stickers carry the servo's number. They are not
    compared with the servo's size; the number is listed as drawn in pieces, never passed."""
    import copy

    snap = copy.copy(clean_snapshot)
    screw = next(o for o in snap.structure.occurrences if "2800-0004-0008" in o.name)
    motor = snap.components[next(o.component for o in snap.structure.occurrences if "5203-2402-0019" in o.name)]
    # the screw's parent assembly and the screw itself both renamed to the motor's number
    comps = dict(snap.components)
    parent = snap.occurrences[screw.parent]
    comps[parent.component] = comps[parent.component].model_copy(update={"part_number": motor.part_number})
    comps[screw.component] = comps[screw.component].model_copy(update={"part_number": motor.part_number})
    snap.components = comps
    assert motor.part_number.sku in check_snapshot(snap)["drawn_in_pieces"]
    findings, unknowns, _ = audit_findings(snap, occurrences=[screw.id])
    assert findings == [] and [u["kind"] for u in unknowns] == ["parts_drawn_in_pieces"]
