"""A joint with no limits (jig.audit.firsthit): its free range and the first part hit on each side are
exact, what it hits past them is one warning, and nothing a full sweep finds is left out. The full
sweep of the same robot with limits a whole turn apart is what it is compared with; the angles of the
first test are worked out from the geometry."""

from __future__ import annotations

import math

import numpy as np
import pytest

from jig import audit
from jig.snapshot import transforms as tf
from jig.snapshot.loader import load
from jig.snapshot.models import Joint, RotateDof, SourceDocument
from jig.testrobot.definition import BodyDef, MaterialDef, OccurrenceDef, PartDef, RobotDef
from jig.testrobot.recipes import box
from jig.testrobot.write import write_robot

ALU = "Aluminium 5052"
SAVED = 30.0


def _robot(out, posts: dict[str, tuple[float, float, float]], limits: bool, first: str = "arm", extra=(), long: float = 100.0):
    """An arm 100 mm long (or `long`) and 10 wide on the z axis, pointing along +x in the saved pose, at joint value
    SAVED; posts: name -> (angle in degrees from the arm, radius, half size) of a square post, its flat side
    towards the axis. extra: (name, box corners) of more fixed parts."""
    def part(pid, solid):
        return PartDef(id=pid, name=pid.title(), bodies=[BodyDef(name="Body1", material=ALU, solid=solid)])

    def occ(name, part, m=None, **kw):
        return OccurrenceDef(id=name, name=name, part=part, placement=tf.to_flat(np.eye(4) if m is None else m), **kw)

    parts = [part("arm", box((5, -5, 0), (long, 5, 10))), part("base", box((-5, -5, -40), (5, 5, -30)))]
    occs = [occ("Arm:1", "arm"), occ("Base:1", "base", grounded=True)]
    for name, (angle, r, h) in posts.items():
        parts.append(part(name.lower(), box((r - h, -h, -5), (r + h, h, 15))))
        occs.append(occ(f"{name}:1", name.lower(), tf.rotation((0, 0, 1), angle), grounded=True))
    for name, lo, hi in extra:
        parts.append(part(name.lower(), box(lo, hi)))
        occs.append(occ(f"{name}:1", name.lower(), grounded=True))
    lim = {"min_deg": SAVED - 180.0, "max_deg": SAVED + 180.0, "limits": "both"} if limits else {"limits": "none"}
    one, two = ("Arm:1", "Base:1") if first == "arm" else ("Base:1", "Arm:1")
    robot = RobotDef(
        name="turn", documents=[SourceDocument(key="root", name="turn", version=1, saved_at="2026-12-16T09:00:00Z", is_root=True)],
        default_material="Steel", materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=parts, occurrences=occs,
        joints=[Joint(name="Turn", type="revolute", occurrence_one=one, occurrence_two=two, dofs=[RotateDof(axis=(0, 0, 1), origin_mm=(0, 0, 0), value_deg=SAVED, **lim)])])
    write_robot(robot, out, imported_at="2026-12-16T00:00:00Z")
    return out


def _run(snap, **kw):
    r = audit.run(load(snap), checks=["interference", "motion", "clearance"], workers=1, **kw)
    return r, r.checked["motion"]["joints"]["Turn"]


def _hit_angle(r: float, h: float) -> float:
    """How far the arm (half width 5) turns before it meets a post at its angle 0: corner against flat side."""
    # the arm's edge line at distance 5 from the axis meets the post's near corner (r - h, h), or the arm's end corner its side
    return math.degrees(math.atan2(h, r - h) + math.asin(5.0 / math.hypot(r - h, h)))


def _pairs(info) -> dict:
    b = info.get("beyond_free_range", {"clash": {}, "may_clash": {}})
    return {(a, o): (kind, rs) for kind in ("clash", "may_clash") for a, others in b[kind].items() for o, rs in others.items()}


@pytest.mark.parametrize("first", ["arm", "base"])  # the joint's first part may be the fixed one: its value then turns the other way
def test_free_range_and_first_hits(tmp_path, first):
    snap = _robot(tmp_path / "s", {"Left": (70, 80, 6), "Right": (-50, 80, 6), "Back": (170, 80, 6), "Far": (0, 300, 6)}, limits=False, first=first)
    r, info = _run(snap)
    up, down = 70 - _hit_angle(80, 6), 50 - _hit_angle(80, 6)
    if first == "base":
        up, down = down, up
    assert info["free_range"] == pytest.approx([SAVED - down, SAVED + up], abs=0.01)
    assert {h["parts"][1] for h in info["first_hits"]} == {"Left:1", "Right:1"}
    hits = [f for f in r.findings if f["check"] == "motion" and f["severity"] == "blocker"]
    assert {p for f in hits for p in f["parts"]} == {"Arm:1", "Left:1", "Right:1"} and len(hits) == 2
    (rest,) = [f for f in r.findings if f["check"] == "motion" and f["severity"] == "warning"]
    assert rest["numbers"]["pairs_that_clash"] == 1 and rest["numbers"]["pairs_that_may_clash"] == 0
    assert "limits in Fusion" in rest["summary"] and "Back:1" in rest["parts"]
    ((pair, (kind, ranges)),) = _pairs(info).items()
    assert pair == ("Arm:1", "Back:1") and kind == "clash"
    turn = -1 if first == "base" else 1
    at = SAVED + turn * 170 - (_hit_angle(80, 6))
    assert ranges[0][0] == pytest.approx(at, abs=2.0) and ranges[0][0] <= at + 0.1


def test_one_post_is_met_from_both_sides(tmp_path):
    snap = _robot(tmp_path / "s", {"Left": (70, 80, 6)}, limits=False)
    r, info = _run(snap)
    a = _hit_angle(80, 6)
    assert info["free_range"] == pytest.approx([SAVED + 70 + a - 360, SAVED + 70 - a], abs=0.01)
    assert [f["severity"] for f in r.findings if f["check"] == "motion"] == ["blocker"] and "beyond_free_range" not in info


def test_nothing_in_the_way_is_a_free_turn(tmp_path):
    r, info = _run(_robot(tmp_path / "s", {"Near": (90, 110, 6)}, limits=False))  # 4 mm past the arm's end
    assert info["free_range"] == [SAVED - 180, SAVED + 180] and info["first_hits"] == []
    assert not [f for f in r.findings if f["check"] == "motion"]
    (c,) = [f for f in r.findings if f["check"] == "clearance"]
    assert c["numbers"]["clearance_mm"] == pytest.approx(math.hypot(104, 0) - math.hypot(100, 5), abs=1e-3)


@pytest.mark.parametrize("seed", [0, 1] + [pytest.param(k, marks=pytest.mark.slow) for k in range(2, 8)])
def test_nothing_a_full_sweep_finds_is_left_out(tmp_path, seed):
    rng = np.random.default_rng(seed)
    posts = {}
    for k in range(7):
        r = rng.uniform(30, 125)
        posts[f"P{k}"] = (rng.uniform(25, 335), r, rng.uniform(2, 7))
    # a part the arm touches already
    extra = [("Shelf", (40, -4, -8), (60, 4, 0))] if seed % 2 else []
    full, _ = _run(_robot(tmp_path / "full", posts, limits=True, extra=extra))
    free, info = _run(_robot(tmp_path / "free", posts, limits=False, extra=extra))
    lo, hi = info["free_range"]
    F = {tuple(f["parts"]): f["numbers"] for f in full.findings if f["check"] == "motion"}
    G = {tuple(f["parts"]): f["numbers"] for f in free.findings if f["check"] == "motion" and f["severity"] == "blocker"}
    beyond = _pairs(info)
    assert F, "a layout with no clash tests nothing"
    # every clash of the full sweep is a finding with the same numbers, or in the list, over angles that hold it
    for parts, n in F.items():
        if parts in G:
            assert G[parts] == pytest.approx(n, abs=1e-3)
            continue
        _kind, ranges = beyond[parts]
        for x in np.linspace(n["clash_from_deg"], n["clash_to_deg"], 7):
            assert any(p - 0.11 <= x + k <= q + 0.11 for p, q in ranges for k in (-360, 0, 360)), (parts, x, ranges)
    assert set(G) <= set(F)
    # what is said to clash does; and nothing clashes inside the free range but parts that touch already
    assert {p for p, (kind, _r) in beyond.items() if kind == "clash"} <= set(F)
    for parts, n in F.items():
        if "Shelf:1" not in parts:
            assert not any(n["clash_from_deg"] + k < hi - 0.01 and n["clash_to_deg"] + k > lo + 0.01 for k in (-360, 0, 360)), (parts, n)
    # clearances inside the free range are the full sweep's, where its closest value lies inside
    C = {tuple(f["parts"]): f["numbers"] for f in free.findings if f["check"] == "clearance"}
    for f in full.findings:
        if f["check"] == "clearance" and "at_deg" in f["numbers"] and any(lo < f["numbers"]["at_deg"] + k < hi for k in (-360, 0, 360)):
            assert C[tuple(f["parts"])]["clearance_mm"] == pytest.approx(f["numbers"]["clearance_mm"], abs=1e-3)


def test_a_thin_overlap_does_not_end_the_free_range(tmp_path):
    """The arm lies on a shelf and runs under a roof drawn exactly flush with it. Drawn 0.002 mm into the shelf (0.08 mm3, under the
    touch floor) it turns as far, and hits the same parts, as when it is drawn flush."""
    posts = {"Left": (70, 80, 6), "Right": (-50, 80, 6), "Back": (170, 80, 6)}
    got = []
    for deep in (0.0, 0.002):
        extra = [("Shelf", (40, -2, -8), (50, 2, deep)), ("Roof", (30, 20, 10), (60, 50, 14))]
        r, info = _run(_robot(tmp_path / str(deep), posts, limits=False, extra=extra))
        assert not [f for f in r.findings if f["check"] == "interference"]
        got.append((info["free_range"], sorted((f["severity"], f["parts"]) for f in r.findings if f["check"] == "motion")))
    a = _hit_angle(80, 6)
    assert got[0][0] == pytest.approx([SAVED - 50 + a, SAVED + 70 - a], abs=0.01) and got[1][0] == pytest.approx(got[0][0], abs=1e-6)
    assert got[0][1] == got[1][1] and {p for s, ps in got[0][1] if s == "blocker" for p in ps} == {"Arm:1", "Left:1", "Right:1"}


def test_a_graze_is_a_finding_but_ends_no_free_range(tmp_path):
    """A roof drawn 0.002 mm into the top of the arm is met at 44 degrees, a post it really hits at 91.5: the post stays a
    blocker with its depth and range, and ends the free range."""
    r, info = _run(_robot(tmp_path / "s", {"Left": (70, 80, 6)}, limits=False, extra=[("Roof", (30, 30, 9.998), (45, 40, 14))]))
    a = _hit_angle(80, 6)
    assert info["free_range"] == pytest.approx([SAVED + 70 + a - 360, SAVED + 70 - a], abs=0.01)
    F = {f["parts"][1]: f["numbers"] for f in r.findings if f["check"] == "motion" and f["severity"] == "blocker"}
    assert F["Left:1"]["overlap_depth_mm"] == pytest.approx(11.0, abs=0.01) and F["Roof:1"]["overlap_depth_mm"] == pytest.approx(0.002, abs=1e-4)


@pytest.mark.parametrize("what, lost", [("first parts hit", "Left:1"), ("first parts hit", "Right:1"), ("free range", "Left:1"), ("free range", "Near:1")])
def test_what_was_not_measured_is_said(tmp_path, monkeypatch, what, lost):
    """The deadline comes before the first part hit is swept: its clash is proven, so it is a finding without a depth.
    Or a part cannot be searched on the way: when its own sweep gives the end all the same (Left), nothing is
    missing; when it only stands near (Near, 4 mm past the arm's end), the free range is only as far as measured."""
    from jig.audit import firsthit, parallel

    real = firsthit.Spend.run
    monkeypatch.setattr(firsthit.Spend, "run", lambda self, fn, tasks, w: [
        parallel.NotRun(deadline=True) if w.startswith(what) and lost in t else r for t, r in zip(tasks, real(self, fn, tasks, w))])
    r, info = _run(_robot(tmp_path / "s", {"Left": (70, 80, 6), "Right": (-50, 80, 6), "Back": (170, 80, 6), "Near": (20, 110, 6)}, limits=False))
    hits = {f["parts"][1]: f for f in r.findings if f["check"] == "motion" and f["severity"] == "blocker"}
    assert set(hits) == {"Left:1", "Right:1"}
    ends = {"Left:1": SAVED + 70 - _hit_angle(80, 6), "Right:1": SAVED - 50 + _hit_angle(80, 6)}
    assert info["free_range"] == pytest.approx([ends["Right:1"], ends["Left:1"]], abs=0.01)
    (rest,) = [f for f in r.findings if f["check"] == "motion" and f["severity"] == "warning"]
    unknown = [u for u in r.unknowns if u["kind"] == "sweeps_not_run"]
    assert ("As far as measured (1 pair of parts in that range could not be), it turns freely" in rest["summary"]) == (lost == "Near:1")
    assert info["free_range_measured"] is (lost != "Near:1") and (". It turns freely" in rest["summary"]) == (lost != "Near:1")
    assert [u["parts"] for u in unknown] == ([["Arm:1", "Near:1"]] if lost == "Near:1" else [])
    if what == "first parts hit":
        assert "How deep was not measured" in hits[lost]["summary"] and set(hits[lost]["numbers"]) == {"clash_from_deg"}
        assert hits[lost]["numbers"]["clash_from_deg"] == pytest.approx(ends[lost], abs=0.01)
    if (what, lost) != ("free range", "Left:1"):  # the audit was cut off, also when the clash itself is known
        assert r.checked["deadline"]["cut_off"] and r.checked["deadline"]["not_measured"] == {"motion sweeps": 1}


@pytest.mark.parametrize("beyond", [4.0, 5.0, 5.01, 5.12, 5.13, 5.3, 5.6, 6.1, 6.2, 7.0])
def test_the_search_for_the_closest_approach_ends(tmp_path, monkeypatch, beyond):
    """A post stands about the clearance threshold (5 mm) past the end of the arm. Where its first sample was not under the
    threshold, the search took that same sample for ever: an audit with one worker never ended."""
    from jig.audit import contact, firsthit
    from jig.audit.context import Ctx, Options

    contact.clear_caches()
    ctx = Ctx(load(_robot(tmp_path / "s", {"Post": (70, 100 + beyond + 6, 6)}, limits=False)), Options())
    (d,) = ctx.dofs()
    v = ctx.speed_bound(d, ["Arm:1"], *ctx.boxes_of("Arm:1"))
    real, asked = firsthit._Side.dist, []

    def dist(self, u):
        asked.append(u)
        assert len(asked) < 3000, "the search does not end"
        return real(self, u)

    monkeypatch.setattr(firsthit._Side, "dist", dist)
    r = firsthit.side_task(ctx, (d.label, "Arm:1", "Post:1", 1, 0.0, 180.0, v, 5.0))
    contact.clear_caches()
    corner = 100 + beyond - math.hypot(100, 5)  # the arm's corner on the post's flat side: the closest they come
    c = r["closest"]
    assert r["hit"] is None and bool(c.get("at_least")) == (corner >= 5.5)  # nearer than that the distance is told, with its tolerance
    assert c["distance_mm"] == pytest.approx(5.0 if corner >= 5.5 else corner, abs=1e-3) and c.get("to_within_mm") == (None if corner >= 5.5 else pytest.approx(0.68))


def test_a_deadline_leaves_out_the_touching_pairs_and_not_the_free_range(tmp_path, monkeypatch):
    """The arm lies flush on a shelf all the way round. That pair's sweep takes longest and says nothing of how far the arm
    turns: it comes last, so that when time runs out the free range and what ends it are measured all the same."""
    from jig.audit import firsthit, parallel

    snap = _robot(tmp_path / "s", {"Left": (70, 80, 6), "Right": (-50, 80, 6)}, limits=False, extra=[("Shelf", (40, -4, -8), (60, 4, 0))])
    whole, want = _run(snap)
    real, order = firsthit.Spend.run, []

    def run(self, fn, tasks, what):
        order.extend([what] if tasks else [])
        cut = "first parts hit" in order and what == "motion sweeps of touching parts"  # the deadline comes after the hits
        return [parallel.NotRun(deadline=True) for _ in tasks] if cut else real(self, fn, tasks, what)

    monkeypatch.setattr(firsthit.Spend, "run", run)
    r, info = _run(snap)
    assert order[-1] == "motion sweeps of touching parts" and order.count(order[-1]) == 1
    hits = lambda rep: [(f["parts"], f["numbers"]) for f in rep.findings if f["check"] == "motion" and f["severity"] == "blocker"]
    assert info["free_range"] == want["free_range"] and info["first_hits"] == want["first_hits"] and info["free_range_measured"]
    assert hits(r) == hits(whole) and {p for ps, _ in hits(r) for p in ps} == {"Arm:1", "Left:1", "Right:1"}
    assert [u["parts"] for u in r.unknowns if u["kind"] == "sweeps_not_run"] == [["Arm:1", "Shelf:1"]]
    assert not [u for u in whole.unknowns if u["kind"] == "sweeps_not_run"]
    assert r.checked["deadline"]["cut_off"] and not whole.checked["deadline"]["cut_off"]


def test_a_focus_part_is_always_reported_on_its_own(tmp_path):
    """Back is met only past the free range: with it in focus it is a finding of its own, with the numbers of
    the full sweep, over the whole turn."""
    posts = {"Left": (70, 80, 6), "Right": (-50, 80, 6), "Back": (170, 80, 6)}
    full, _ = _run(_robot(tmp_path / "full", posts, limits=True))
    want = next(f["numbers"] for f in full.findings if "Back:1" in f["parts"] and f["check"] == "motion")
    got, info = _run(_robot(tmp_path / "free", posts, limits=False), focus=["Back:1"])
    (f,) = [f for f in got.findings if f["check"] == "motion"]
    assert f["parts"] == ["Arm:1", "Back:1"] and f["severity"] == "blocker" and f["numbers"] == pytest.approx(want, abs=1e-6)
    assert "free_range" not in info


def test_since_searches_the_joint_again_and_gives_the_new_part_its_own_finding(tmp_path):
    """A post added past the free range is a finding of its own; one removed that was the first part hit
    widens the free range to what a full audit gives."""
    from jig.audit.incremental import audit_since

    posts = {"Left": (70, 80, 6), "Right": (-50, 80, 6), "Back": (170, 80, 6)}
    old = _robot(tmp_path / "old" / "snapshot", posts, limits=False)
    rep = audit_since(load(old), _report(old, tmp_path / "old"), workers=1)  # nothing changed: all carried over
    assert rep.checked["motion"]["joints"]["Turn"]["free_range"]

    more = _robot(tmp_path / "more" / "snapshot", {**posts, "New": (120, 80, 6)}, limits=False)
    r = audit_since(load(more), tmp_path / "old" / "audit-report.json", workers=1)
    assert not r.checked["incremental"]["full"]
    motion = [f for f in r.findings if f["check"] == "motion"]
    new = [f for f in motion if "New:1" in f["parts"]]
    assert [f["severity"] for f in new] == ["blocker"] and new[0]["parts"] == ["Arm:1", "New:1"]
    assert new[0]["numbers"]["clash_from_deg"] == pytest.approx(SAVED + 120 - _hit_angle(80, 6), abs=0.01)
    assert sum(f["severity"] == "warning" for f in motion) == 1 and sum(f["severity"] == "blocker" for f in motion) == 3

    fewer = _robot(tmp_path / "fewer" / "snapshot", {k: v for k, v in posts.items() if k != "Left"}, limits=False)
    r = audit_since(load(fewer), tmp_path / "old" / "audit-report.json", workers=1)
    assert not r.checked["incremental"]["full"]
    full, info = _run(fewer)
    assert r.checked["motion"]["joints"]["Turn"]["free_range"] == pytest.approx(info["free_range"], abs=1e-6)
    key = lambda f: (f["check"], f["severity"], f["parts"], f["summary"])
    assert sorted(key(f) for f in r.findings if f["check"] in ("motion", "clearance")) == sorted(key(f) for f in full.findings if f["check"] in ("motion", "clearance"))


def _report(snap, folder):
    import json

    from jig.audit.incremental import settings, signatures

    s = load(snap)
    r = audit.run(s, workers=1)
    r.checked["signatures"], r.checked["settings"] = signatures(s), settings(list(audit.CHECKS), 3.0, 5.0, None, ("reference", "removed"))
    out = folder / "audit-report.json"
    out.write_text(json.dumps({"findings": r.findings, "unknowns": r.unknowns, "checked": r.checked}, default=str), encoding="utf-8")
    return out


def _side(apart, near, v: float, turned: float = 180.0, stray: float = 0.0):
    """A pair apart(u) mm apart when the joint has turned u degrees, whose boxes say "maybe near" where near(u) is true;
    v mm: how far its fastest point moves per degree. Counts how often a distance is asked."""
    from types import SimpleNamespace as NS

    from jig.audit import firsthit, reach

    s = object.__new__(firsthit._Side)
    s.ctx, s.d, s.side, s.v, s.thr, s.cap, s.stray = NS(opt=NS(sweep_step_mm=1.0)), NS(saved=0.0), 1, v, 5.0, 6.0, stray
    s.known, s.asked, s.most = {}, 0, reach.BINS * max(1, math.ceil(v * turned / reach.BINS / 2 / 0.45)) + 400  # each step once, and the search downhill

    def dist(u):
        if u not in s.known:
            s.asked += 1
            assert s.asked <= s.most, "more asks than there are steps"
            s.known[u] = min(apart(u) + stray, s.cap)  # the meshes told further apart than the parts are, by all they may stray
        return s.known[u]

    at = turned * (np.arange(reach.BINS) + 0.5) / reach.BINS
    flags = np.array([bool(near(u)) for u in at])
    s.dist, s._near = dist, lambda u0, u1, w: flags.copy()
    s.ev = NS(dist=lambda x, exact: NS(distance_mm=apart(x), point_a=np.zeros(3), point_b=np.zeros(3)))
    return s


@pytest.mark.parametrize("v", [1.75, 17.5, 35.0])  # mm per degree: points 100, 1,003 and 2,005 mm from the axis
@pytest.mark.parametrize("shape", ["valley", "at the edge of a step", "level", "waves", "two valleys"])
@pytest.mark.parametrize("least", [4.0, 4.6, 4.9, 4.99, 5.01, 5.3, 5.6, 7.0])
def test_the_closest_approach_is_true_to_the_tolerance_told(least, shape, v):
    """Under, just past and far past the threshold of 5 mm, with the boxes near over 20 degrees or all round; also with a
    second approach a little further off, which may be the one that is found. "At least 5 mm" is so, and nothing is nearer
    than a told distance by more than it says."""
    from jig.audit import reach

    turned, slope = 180.0, v * 0.9  # no distance changes faster than the parts' fastest point moves
    low = 50.0 if shape != "at the edge of a step" else round(50.0 / turned * reach.BINS) * turned / reach.BINS
    apart = {"level": lambda u: least, "waves": lambda u: least + 0.4 * (1.0 + math.cos(slope * u / 0.4)),
             "two valleys": lambda u: min(least + slope * abs(u - 50.013), least + 0.2 + slope * abs(u - 57.0))}.get(shape, lambda u: least + slope * abs(u - low))
    lowest = min(apart(u) for u in np.linspace(40.0, 60.0, 20_001))
    everywhere = v < 2.0 and shape == "valley"
    for near in (lambda u: 40.0 <= u <= 60.0, lambda u: True)[: 2 if everywhere else 1]:
        r = _side(apart, near, v, turned).closest(0.0, turned)
        if r.get("at_least"):
            assert r["distance_mm"] == 5.0 <= least and "to_within_mm" not in r
        else:
            assert r["to_within_mm"] == 0.5 and least - 1e-9 <= r["distance_mm"] <= lowest + 0.5
        if shape in ("valley", "at the edge of a step") and least < 5.0:  # one approach alone is found, however little it is under the threshold
            assert r["distance_mm"] == pytest.approx(least, abs=0.01)


def test_at_least_is_never_told_of_a_pair_that_comes_nearer():
    """Two approaches at random about the threshold: the one found may be over it and the other a little under. Then the
    distance is told with its tolerance, not "at least 5 mm"."""
    import random

    draw = random.Random(1)
    for _ in range(120):
        v, a, b = draw.choice([0.5, 1.75, 8.0, 17.5]), draw.uniform(30, 70), draw.uniform(110, 150)
        p, q = draw.uniform(5.0, 5.6), draw.uniform(4.55, 5.2)

        def apart(u, v=v, a=a, b=b, p=p, q=q):
            return min(p + 0.95 * v * abs(u - a), q + 0.95 * v * abs(u - b))

        r = _side(apart, lambda u, a=a, b=b: abs(u - a) < 15 or abs(u - b) < 15, v).closest(0.0, 180.0)
        assert min(p, q) >= 5.0 if r.get("at_least") else r["distance_mm"] <= min(p, q) + r["to_within_mm"]


@pytest.mark.parametrize("gap", [4.0, 4.9, 5.01, 5.4])
@pytest.mark.parametrize("long", [100.0, 1000.0])
def test_an_arm_that_passes_a_post_at_about_the_threshold(tmp_path, gap, long):
    """5.01 mm past the end of the arm never ended. Also for an arm of 1 m, whose end moves 17 mm per degree."""
    r, info = _run(_robot(tmp_path / "s", {"Near": (90, long + gap + 6.0, 6.0)}, limits=False, long=long))
    assert info["free_range"] == [SAVED - 180, SAVED + 180] and info["free_range_measured"]
    real = math.hypot(long + gap, 0.0) - math.hypot(long, 5.0)  # the arm's corner passes nearest
    c = [f["numbers"]["clearance_mm"] for f in r.findings if f["check"] == "clearance"]
    assert c == ([pytest.approx(real, abs=0.01)] if real < 5.0 else [])


@pytest.mark.parametrize("gap", [4.6, 5.2])
def test_a_long_arm_that_passes_one_post_and_hits_another(tmp_path, gap):
    """1 m from the axis, with a hit: the approach on the way is found all the same, and the free range ends at the hit."""
    r, info = _run(_robot(tmp_path / "s", {"Near": (60, 1000.0 + gap + 6.0, 6.0), "Hit": (120, 900.0, 10.0)}, limits=False, long=1000.0))
    lo, hi = info["free_range"]
    assert info["free_range_measured"] and SAVED + 60.0 < hi < SAVED + 120.0 and hi - 360.0 < lo < SAVED - 180.0  # the same post, from both sides
    real = 1000.0 + gap - math.hypot(1000.0, 5.0)
    c = [f["numbers"]["clearance_mm"] for f in r.findings if f["check"] == "clearance" and "Near" in str(f["parts"])]
    assert c == ([pytest.approx(real, abs=0.01)] if real < 5.0 else [])


def test_at_least_counts_how_far_the_meshes_stray():
    """The meshes say 5.55 mm at the approach that is found and 5.06 at another that no sample shows: the parts are 4.97 mm
    apart there. Told as at least 5 mm that would be wrong; the first one's distance with its tolerance is true."""
    stray = 0.09

    def apart(u):
        return 5.46 if u < 90.0 else 4.97

    s = _side(apart, lambda u: u < 90.0, 1.75, stray=stray)  # the second lies outside what is looked at: as good as not seen
    r = s.closest(0.0, 180.0)
    assert "at_least" not in r and r["distance_mm"] == pytest.approx(5.46) and r["to_within_mm"] == pytest.approx(0.5 + 2 * stray)
    assert r["distance_mm"] - r["to_within_mm"] <= 4.97
    r = _side(lambda u: 5.51, lambda u: True, 1.75, stray=stray).closest(0.0, 180.0)  # 5.6 on the meshes: nothing under 5 can be left unseen
    assert r["at_least"] and r["distance_mm"] == 5.0


def test_a_pair_just_past_the_threshold_is_no_finding_and_its_distance_is_told(tmp_path):
    """A post 5.2 mm past the arm's corner, through the whole audit: nothing to report, nothing unknown, and the distance is
    in the joint's numbers and among the closest approaches, as for a joint with limits."""
    r, info = _run(_robot(tmp_path / "s", {"Post": (70, 100.0 + 5.325 + 6.0, 6.0)}, limits=False))
    real = 105.325 - math.hypot(100.0, 5.0)
    c = info["closest_approach"]
    assert not r.findings and not r.unknowns and info["free_range_measured"]
    assert c["distance_mm"] == pytest.approx(real, abs=1e-3) and c["to_within_mm"] == pytest.approx(0.68) and "at_least" not in c
    assert [x["clearance_mm"] for x in r.checked["closest"] if "Post:1" in x["parts"]] == [pytest.approx(real, abs=1e-3)]


def test_an_error_in_the_search_is_an_unknown_with_its_reason(tmp_path, monkeypatch):
    """In the audit's own process as in a worker: that pair is not measured, the rest of the audit goes on."""
    from jig.audit import firsthit

    def broken(self, u0, u1):
        raise RuntimeError("the search did not settle an angle it had asked")

    monkeypatch.delenv("JIG_DEBUG", raising=False)
    monkeypatch.setattr(firsthit._Side, "closest", broken)
    r, info = _run(_robot(tmp_path / "s", {"Post": (70, 110.0, 6.0)}, limits=False))
    assert info["free_range_measured"] is False and info["pairs_not_measured_in_free_range"] == 1
    (u,) = r.unknowns
    assert u["parts"] == ["Arm:1", "Post:1"] and "internal error in Jig (RuntimeError" in u["summary"] and "A clash there is possible" in u["summary"]
    assert "did not settle an angle" in r.checked["task_errors"]["errors"][0]["message"]


def test_a_deadline_ends_the_search_in_the_process_itself(tmp_path, monkeypatch):
    """Without workers nothing stops a search from outside. Each distance takes long here, and the deadline comes in the
    middle: the audit ends soon after it, and what is missing is an unknown."""
    import time

    from jig.audit import firsthit

    real, first = firsthit._Side._mesh_dist, []

    def slow(self, u):
        first.append(time.perf_counter())
        time.sleep(0.2)
        return real(self, u)

    monkeypatch.setattr(firsthit._Side, "_mesh_dist", slow)
    snap = _robot(tmp_path / "s", {f"P{k}": (30.0 + 45.0 * k, 111.0 + 0.1 * k, 6.0) for k in range(8)}, limits=False)
    t = time.perf_counter()
    r, info = _run(snap, deadline_s=8.0)
    assert first and time.perf_counter() - t < 8.0 + 3.0
    assert r.checked["deadline"]["cut_off"] and info["free_range_measured"] is False
    assert [u for u in r.unknowns if u["kind"] == "sweeps_not_run"]


def test_a_part_that_only_stands_just_out_of_reach_ends_the_search(tmp_path):
    """Posts 5.02 to 6.7 mm past the arm's corners: their boxes are near, they never are. The whole turn is free."""
    posts = {f"P{k}": (40.0 + 40.0 * k, 100.0 + gap + 6.0, 6.0) for k, gap in enumerate([5.15, 5.2, 5.5, 5.8, 6.2, 6.5, 6.8])}
    r, info = _run(_robot(tmp_path / "s", posts, limits=False))
    assert info["free_range"] == [SAVED - 180, SAVED + 180] and info["free_range_measured"] and not r.findings
