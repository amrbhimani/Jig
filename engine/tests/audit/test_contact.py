"""Saved-pose contacts on dense robots (jig.audit.contact): the mesh stage rules pairs out only when
they cannot touch, the exact stage gives the same distances as a whole-part distance, a part
wholly inside another is found, identical pairs are checked once, and a pair whose exact check runs
past its time limit is an unknown, never a pass. Expected values are worked out from the boxes
below, not by running the audit."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from jig.snapshot import transforms as tf
from jig.snapshot.models import SourceDocument
from jig.testrobot.definition import (
    BodyDef,
    GroundTruth,
    MaterialDef,
    OccurrenceDef,
    PartDef,
    RobotDef,
)
from jig.testrobot.recipes import SplineRevolveR, box, cyl_x, cyl_z

ALU = "Aluminium 5052"
TOUCH_GAP = 0.02  # within the 0.05 mm contact tolerance
NEAR_GAP = 0.3  # inside the mesh window (0.05 + 1.5 x 2 x 0.5 mm), but apart
SINK = 2.0
POST_R = 10.0  # a post just past the plate's corner: boxes meet, surfaces (sqrt(2) - 1) x 10 mm apart
ROLLER_R = 48.0  # a roller lying on the plate: a line contact, which its coarse mesh (chords inside
# the circle) misses by up to the mesh tolerance


def _occ(oid, part, m=None, **kw) -> OccurrenceDef:
    return OccurrenceDef(id=oid, name=oid, part=part, placement=tf.to_flat(np.eye(4) if m is None else m), **kw)


DOME = SplineRevolveR(points_mm=((2.0, 0.6), (6.0, 0.0), (9.0, 4.0), (6.0, 9.0), (2.0, 10.0)))  # freeform faces


def _dome_lowest() -> float:
    from jig.audit import geom
    from jig.testrobot.recipes import build

    shape = build(DOME)
    return float(geom.bbox(getattr(shape, "wrapped", shape), optimal=True)[0][2])


def make_contacts() -> RobotDef:
    def part(pid, solid):
        return PartDef(id=pid, name=pid.title(), bodies=[BodyDef(name="Body1", material=ALU, solid=solid)])

    parts = [
        part("plate", box((0, 0, 0), (100, 100, 5))),
        part("touch", box((10, 10, 5 + TOUCH_GAP), (20, 20, 15))),
        part("near", box((30, 10, 5 + NEAR_GAP), (40, 20, 15))),
        part("post", cyl_z(0, 5, 100 + POST_R, 100 + POST_R, POST_R)),
        part("inner", box((40, 40, 1), (45, 45, 4))),
        part("sunk", box((60, 60, 5 - SINK), (70, 70, 10))),
        part("roller", cyl_x(4, 26, 0, 0, ROLLER_R)),
        part("dome", DOME),
    ]
    shift = tf.translation(0, 200, 0)
    occs = [
        _occ("Plate:1", "plate", grounded=True),
        _occ("Touch:1", "touch"),
        _occ("Near:1", "near"),
        _occ("Post:1", "post"),
        _occ("Inner:1", "inner"),
        _occ("Sunk:1", "sunk"),
        # its mesh has 22 rows of nodes round it, so none lies on the line where it meets the plate:
        # the plate is up to 48 x (1 - cos(360 / 44 deg)) = 0.49 mm below its mesh
        _occ("Roller:1", "roller", tf.translation(0, 50, 5 + ROLLER_R)),
        # a freeform part TOUCH_GAP above the plate: B-spline faces take the fine-mesh path
        _occ("Dome:1", "dome", tf.translation(85, 30, 5 + TOUCH_GAP - _dome_lowest())),
        # the same plate and block again, 200 mm along y: the same pair in the same relative placement
        _occ("Plate:2", "plate", shift),
        _occ("Touch:2", "touch", shift),
    ]
    return RobotDef(
        name="contacts",
        documents=[SourceDocument(key="root", name="contacts", version=1, saved_at="2026-12-16T09:00:00Z", is_root=True)],
        default_material="Steel",
        materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=parts,
        occurrences=occs,
    )


@pytest.fixture(scope="module")
def contacts_dir(tmp_path_factory) -> Path:
    from jig.testrobot.write import write_robot

    out = tmp_path_factory.getbasetemp() / "robots" / "contacts"
    if not (out / "snapshot" / "manifest.json").is_file():
        write_robot(make_contacts(), out / "snapshot", imported_at="2026-12-16T00:00:00Z")
        truth = GroundTruth(robot="contacts", variant="custom", faults_enabled=[], faults=[], rules={}, intended_contacts=[], clean_claims={})
        (out / "ground-truth.json").write_text(truth.model_dump_json(indent=2), encoding="utf-8")
    return out


def _ctx(contacts_dir, **opt):
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    return Ctx(load(contacts_dir / "snapshot"), Options(**opt))


def test_pairs_match_whole_part_distances(contacts_dir):
    from jig.audit import geom

    ctx = _ctx(contacts_dir, workers=1)
    pairs = ctx.pairs()
    assert set(pairs) == {("Plate:1", "Touch:1"), ("Inner:1", "Plate:1"), ("Plate:1", "Sunk:1"), ("Plate:2", "Touch:2"), ("Plate:1", "Roller:1"),
                          ("Dome:1", "Plate:1")}
    for key in pairs:
        assert pairs[key].unmeasured is None
    t = pairs[("Plate:1", "Touch:1")]
    assert t.distance_mm == pytest.approx(TOUCH_GAP, abs=1e-6) and t.overlap_mm3 == 0.0 and t.kind == "contact"
    assert t.point_a[2] == pytest.approx(5.0, abs=1e-6) and t.point_b[2] == pytest.approx(5 + TOUCH_GAP, abs=1e-6)
    assert pairs[("Inner:1", "Plate:1")].overlap_mm3 == pytest.approx(5 * 5 * 3, rel=1e-6)
    assert pairs[("Inner:1", "Plate:1")].detail.get("inside") == "Inner:1"
    assert pairs[("Plate:1", "Sunk:1")].overlap_mm3 == pytest.approx(10 * 10 * SINK, rel=1e-6)
    from jig.audit import contact

    dome = pairs[("Dome:1", "Plate:1")]
    assert dome.distance_mm == pytest.approx(geom.distance(ctx.shape("Dome:1"), ctx.shape("Plate:1")).distance_mm, abs=1e-6)
    assert dome.distance_mm == pytest.approx(TOUCH_GAP, abs=1e-4)
    assert contact.contact(ctx, "Dome:1", "Plate:1")["face_pairs"] > 0  # by the fine meshes
    r = pairs[("Plate:1", "Roller:1")]
    assert r.distance_mm < 1e-6 and r.overlap_mm3 == 0.0 and r.kind == "contact" and r.point_b[2] == pytest.approx(5.0, abs=1e-6)
    # every box-near pair the stages called apart is apart by the whole-part distance as well
    for a, b in [("Near:1", "Plate:1"), ("Plate:1", "Post:1")]:
        d = geom.distance(ctx.shape(a), ctx.shape(b)).distance_mm
        assert d > ctx.opt.contact_tol_mm
    assert geom.distance(ctx.shape("Near:1"), ctx.shape("Plate:1")).distance_mm == pytest.approx(NEAR_GAP, abs=1e-6)
    assert geom.distance(ctx.shape("Post:1"), ctx.shape("Plate:1")).distance_mm == pytest.approx((math.sqrt(2) - 1) * POST_R, abs=1e-6)


def test_a_face_that_will_not_mesh(contacts_dir, monkeypatch):
    """A face that will not mesh is stood in for by the patch it lies on, and with no mesh at all it
    is measured against every face near it: the same distances either way."""
    from OCP import BRepMesh

    from jig.audit import contact

    ctx = _ctx(contacts_dir, workers=1)
    pairs = [("Plate:1", "Touch:1"), ("Dome:1", "Plate:1"), ("Plate:1", "Roller:1"), ("Near:1", "Plate:1"), ("Plate:1", "Post:1")]
    want = [contact.contact(ctx, a, b) for a, b in pairs]
    real, calls = BRepMesh.BRepMesh_IncrementalMesh, [0]

    def check(skip):
        def mesh(f, *args):
            calls[0] += 1
            return None if skip(calls[0]) else real(f, *args)

        contact.clear_caches()
        ctx._local.clear()
        ctx.snap.cache.clear()
        monkeypatch.setattr(BRepMesh, "BRepMesh_IncrementalMesh", mesh)
        for (a, b), w in zip(pairs, want):
            r = contact.contact(ctx, a, b)
            assert r.get("apart") == w.get("apart"), (a, b)
            if not w.get("apart"):
                assert r["distance_mm"] == pytest.approx(w["distance_mm"], abs=1e-6), (a, b)

    check(lambda n: n % 2 == 1)  # each face fails, its patch meshes
    assert contact._MESHED and all(f is not None and not f.IsSame(contact.faces(ctx, c)[0][k]) for (c, k), f in contact._MESHED.items())
    check(lambda n: True)  # nothing meshes
    assert contact._MESHED and all(f is None for f in contact._MESHED.values())
    contact.clear_caches()


def _without_top(ctx, monkeypatch) -> None:
    """The snapshot's coarse mesh of the plate has no triangles on its top face."""
    real = ctx.snap.local_mesh

    def holed(cid):
        v, t = real(cid)
        return (v, t[~(np.abs(v[t][:, :, 2] - 5.0) < 1e-6).all(axis=1)]) if cid == "plate" else (v, t)

    monkeypatch.setattr(ctx.snap, "local_mesh", holed)
    assert len(holed("plate")[1]) < len(real("plate")[1])


@pytest.mark.parametrize("remesh", ["works", "leaves the face out", "leaves face and patch out"])
def test_what_meets_a_part_at_a_gap_in_its_coarse_mesh_is_found(contacts_dir, monkeypatch, remesh):
    """One block lies 0.02 mm above the plate's top face and another is sunk 2 mm into it, and that face is
    missing from the plate's mesh: a contact and an overlap all the same, whether or not the face meshes
    when it is tried again. Without the cover both pairs read as apart."""
    from jig.audit import contact, geom

    ctx = _ctx(contacts_dir, workers=1)
    contact.clear_caches()
    faces = geom.face_triangles

    def failing(shape, *args):
        out = faces(shape, *args)
        one = len(out) == 1  # a patch
        top = [T is not None and bool((np.abs(T[:, :, 2] - 5.0) < 1e-6).all()) for T in out]
        return [None if t and (not one or "patch" in remesh) else T for t, T in zip(top, out)]

    _without_top(ctx, monkeypatch)
    if remesh != "works":
        monkeypatch.setattr(geom, "face_triangles", failing)
    pairs = ctx.pairs()
    assert pairs["Plate:1", "Touch:1"].distance_mm == pytest.approx(TOUCH_GAP, abs=1e-6)
    assert pairs["Plate:1", "Sunk:1"].overlap_mm3 == pytest.approx(10 * 10 * SINK, rel=1e-3)
    assert ctx.pair_stats["open_meshes"] == {"plate": 0 if remesh == "works" else 5}  # the face, and the four that share its edges
    monkeypatch.setattr(contact, "covering_mesh", lambda c, cid: c.snap.local_mesh(cid))
    contact.clear_caches()
    assert contact.contact(ctx, "Plate:1", "Touch:1").get("apart") and contact.contact(ctx, "Plate:1", "Sunk:1").get("apart")
    contact.clear_caches()


def test_the_processes_of_an_audit_share_what_covers_a_gap(contacts_dir, tmp_path, monkeypatch):
    """Found once per audit: a second process reads the same triangles and count, also of a part without a gap."""
    from jig.audit import contact, trimesh

    ctx = _ctx(contacts_dir, workers=1, scratch_dir=str(tmp_path))
    _without_top(ctx, monkeypatch)
    contact.clear_caches()
    first = {c: contact.covering_mesh(ctx, c) for c in ("plate", "touch")}
    counts = dict(contact._COVER)
    contact.clear_caches()
    monkeypatch.setattr(trimesh, "closed", lambda *_: pytest.fail("asked again"))
    for c, (v, t) in first.items():
        v2, t2 = contact.covering_mesh(ctx, c)
        assert np.array_equal(v[t], v2[t2]) and contact._COVER[c][1] == counts[c][1] and (contact._COVER[c][0] is None) == (c == "touch")
    contact.clear_caches()


@pytest.mark.parametrize("trouble", ["in use", "not replaced", "not read", "empty", "no room"])
def test_a_kept_mesh_that_cannot_be_shared_costs_no_measurement(contacts_dir, tmp_path, monkeypatch, trouble):
    """Two processes make the same mesh while a third reads the first one's: Windows then refuses to replace the file, and the pair
    was left unmeasured. The files are only a saving: whatever is wrong with them, each process has its mesh."""
    import os
    from pathlib import Path

    from jig.audit import contact

    ctx = _ctx(contacts_dir, workers=1, scratch_dir=str(tmp_path))
    contact.clear_caches()
    want = np.array(contact.closed_mesh(ctx, "plate"))
    f = contact._scratch(ctx, "plate", "mesh")
    held = np.load(f, mmap_mode="r")  # another process reads it, all through this test

    def refuse(*_a, **_k):
        raise EOFError("No data left in file") if trouble == "empty" else PermissionError(13, "Access is denied")

    if trouble in ("not read", "empty"):
        monkeypatch.setattr(np, "load", refuse)
    else:
        monkeypatch.setattr(Path, "is_file", lambda self: False)  # it was not there yet when this process looked
        if trouble != "in use":  # there the system itself decides: Windows refuses, the others replace it
            monkeypatch.setattr(*((os, "replace") if trouble == "not replaced" else (np, "save")), refuse)
    contact.clear_caches()
    assert np.array_equal(contact.closed_mesh(ctx, "plate"), want) and np.array_equal(held, want)
    contact.clear_caches()
    assert np.array_equal(contact.covering_mesh(ctx, "plate")[0], ctx.snap.local_mesh("plate")[0])
    monkeypatch.undo()
    assert not [p.name for p in tmp_path.iterdir() if p.name.startswith(f"{os.getpid()}.")]  # nothing half written is left
    contact.clear_caches()
    del held


def test_an_old_snapshot_with_a_gap_has_to_be_prepared_again(contacts_dir, monkeypatch):
    """Format 1.0 has no exact boxes: the box of a mesh with a gap may leave out part of the part."""
    from jig import audit

    for gap in (False, True):
        ctx = _ctx(contacts_dir, workers=1)
        ctx.snap.components["plate"].geometry.box_min_mm = None
        if gap:
            _without_top(ctx, monkeypatch)
        rep = audit.run(ctx.snap, checks=["interference"], workers=1)
        said = [u for u in rep.unknowns if u["kind"] == "part_box_not_known"]
        assert len(said) == gap
        if gap:
            assert said[0]["parts"] == ["Plate:1", "Plate:2"] and "jig snapshot prepare" in said[0]["summary"]
            # asked about one part only: whether it is near the gap is what is not known, so it is told all the same
            (u,) = [u for u in audit.run(ctx.snap, checks=["interference"], workers=1, focus=["Near:1"]).unknowns if u["kind"] == "part_box_not_known"]
            assert u["parts"] == ["Near:1", "Plate:1", "Plate:2"]


def test_identical_pairs_are_checked_once(contacts_dir):
    ctx = _ctx(contacts_dir, workers=1)
    pairs = ctx.pairs()
    s = ctx.pair_stats
    assert s["candidates"] == s["distinct"] + 1  # (Plate:2, Touch:2) repeats (Plate:1, Touch:1)
    one, two = pairs[("Plate:1", "Touch:1")], pairs[("Plate:2", "Touch:2")]
    assert two.distance_mm == one.distance_mm
    assert np.allclose(two.point_a, one.point_a + [0, 200, 0]) and np.allclose(two.point_b, one.point_b + [0, 200, 0])


def test_mesh_stage(contacts_dir):
    """Chunks of mesh near the other part are found; a pair whose meshes are far apart needs no
    exact call; a pair within the window goes to the exact stage, which decides."""
    from jig.audit import contact

    ctx = _ctx(contacts_dir, workers=1)
    P = {o: ctx.placement(o) for o in ("Plate:1", "Post:1", "Near:1", "Touch:2")}
    assert contact.near_chunks(ctx, "Plate:1", "Post:1", P["Plate:1"], P["Post:1"], 0.1) is None
    assert contact.near_chunks(ctx, "Plate:1", "Touch:2", P["Plate:1"], P["Touch:2"], 50.0) is None  # 200 mm apart
    assert contact.near_chunks(ctx, "Near:1", "Plate:1", P["Near:1"], P["Plate:1"], 0.35) is not None
    r = contact.contact(ctx, "Plate:1", "Post:1")
    assert r.get("apart")
    r = contact.contact(ctx, "Near:1", "Plate:1")  # within the window: the exact faces decide (their boxes are 0.3 mm apart)
    assert r.get("apart") and r["exact_face_pairs"] == 0  # its faces are 0.3 mm apart: none is measured


def test_distance_at_any_placement(contacts_dir):
    """contact.distance (used by the motion and combined sweeps) at random placements of the dome,
    the roller and a block against the plate: exact, with the whole-part distance, whenever that is
    within the window; otherwise a lower bound, at least the window and at most the true distance. A
    block moved into the plate's material is at distance 0."""
    from jig.audit import contact, geom

    ctx = _ctx(contacts_dir, workers=1)
    rng = np.random.default_rng(7)
    Pp = ctx.placement("Plate:1")
    plate = ctx.shape("Plate:1")
    seen = {"exact": 0, "bound": 0}
    for o in ("Dome:1", "Roller:1", "Touch:1"):
        P0 = ctx.placement(o)
        for _ in range(12):
            R = tf.rotation(tuple(rng.normal(size=3)), float(rng.uniform(-20, 20)))
            P = tf.translation(*rng.uniform((-30, -30, -8), (30, 30, 12))) @ P0 @ R
            true = geom.distance(geom.place(ctx.local_shape(ctx.occ[o].component), P), plate).distance_mm
            for window in (0.5, 3.0):
                r = contact.distance(ctx, o, "Plate:1", P, Pp, window)
                if r.exact:
                    assert r.distance_mm == pytest.approx(true, abs=1e-6)
                    seen["exact"] += 1
                else:
                    assert window <= r.distance_mm <= true + 1e-9 and true > window
                    seen["bound"] += 1
            e = contact.distance(ctx, o, "Plate:1", P, Pp, 0.5, exact=True)
            assert e.exact and e.distance_mm == pytest.approx(true, abs=1e-6)
    assert seen["exact"] >= 10 and seen["bound"] >= 10  # both paths were taken
    # wholly inside the plate, 1 mm from its faces: no surface comes within the window
    r = contact.distance(ctx, "Inner:1", "Plate:1", ctx.placement("Inner:1"), Pp, 0.5)
    assert r.exact and r.distance_mm == 0.0


def test_a_wide_window_needs_little_memory(contacts_dir):
    """The combined search first asks for distances within the travel of a whole cell of the two
    joints, tens of millimetres: nearly every triangle of both parts is that near. The answer is the
    one a narrow window gives, and what is held stays small."""
    import tracemalloc

    from jig.audit import contact, geom

    ctx = _ctx(contacts_dir, workers=1)
    for a, b in [("Dome:1", "Plate:1"), ("Dome:1", "Post:1"), ("Dome:1", "Roller:1")]:
        Pa, Pb = ctx.placement(a), ctx.placement(b)
        contact.clear_caches()
        tracemalloc.start()
        r = contact.distance(ctx, a, b, Pa, Pb, window=150.0)
        mb = tracemalloc.get_traced_memory()[1] / 2**20
        tracemalloc.stop()
        assert r.exact and r.distance_mm == pytest.approx(geom.distance(ctx.shape(a), ctx.shape(b)).distance_mm, abs=1e-6)
        assert mb < 100, (a, b)


def test_a_failed_boolean_is_an_unknown_not_a_pass(contacts_dir, monkeypatch):
    """When neither the kernel nor the parts' meshes can tell whether two touching parts overlap, the
    pair is not measured: an unknown, never a contact with no overlap."""
    from jig import audit
    from jig.audit import contact, geom
    from jig.snapshot.loader import load

    monkeypatch.setattr(geom, "_common_of", lambda a, b, fuzzy: geom.Common(float("nan"), None, False, "patched"))
    monkeypatch.setattr(contact, "closed_mesh", lambda ctx, cid: None)
    r = audit.run(load(contacts_dir / "snapshot"), checks=["interference"], workers=1)
    (u,) = [u for u in r.unknowns if u["kind"] == "overlap_not_measured" and "Sunk:1" in u["parts"]]
    assert "Plate:1" in u["parts"] and "could not compute" in u["summary"]
    assert not [f for f in r.findings if set(f["parts"]) == {"Plate:1", "Sunk:1"}]


def test_faces_the_kernel_cannot_measure_are_not_apart(contacts_dir, monkeypatch):
    """A face pair whose distance search fails says nothing: the whole parts are measured instead, and
    when that fails as well the pair is unmeasured, never "apart"."""
    import OCP.BRepExtrema

    from jig import audit
    from jig.audit import contact, geom
    from jig.snapshot.loader import load

    class Fails:
        def __getattr__(self, name):
            return lambda *a: name not in ("IsDone",) and 0

    real = OCP.BRepExtrema.BRepExtrema_DistShapeShape
    monkeypatch.setattr(OCP.BRepExtrema, "BRepExtrema_DistShapeShape", Fails)
    ctx = _ctx(contacts_dir, workers=1)
    assert geom.BRepExtrema_DistShapeShape is real  # the whole parts can still be measured
    r = contact.contact(ctx, "Plate:1", "Touch:1")
    assert r["distance_mm"] == pytest.approx(TOUCH_GAP, abs=1e-6)
    monkeypatch.setattr(geom, "BRepExtrema_DistShapeShape", Fails)
    assert "not_measured" in contact.contact(ctx, "Plate:1", "Touch:1")
    assert contact.contact(ctx, "Plate:1", "Post:1").get("apart") or "not_measured" in contact.contact(ctx, "Plate:1", "Post:1")
    rep = audit.run(load(contacts_dir / "snapshot"), checks=["interference"], workers=1)
    assert any(u["kind"] == "contact_not_measured" and "Touch:1" in u["parts"] and "could not measure" in u["summary"] for u in rep.unknowns)


def test_surface_bounds_never_exceed_face_distances(contacts_dir):
    """The bound from two faces' planes and cylinders is at most their exact distance, at random
    placements: quarter turns (parallel and coaxial faces, where bounds are found) and any turn."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    from jig.audit import contact, geom

    ctx = _ctx(contacts_dir, workers=1)
    rng = np.random.default_rng(7)
    quarter = [tf.compose(_rot(0, a), _rot(1, b)) for a in range(4) for b in range(4)]
    comps = {o: ctx.occ[o].component for o in ("Plate:1", "Post:1", "Roller:1", "Touch:1")}
    found = 0
    for _ in range(40):
        ca, cb = rng.choice(list(comps.values()), 2)
        Pa = tf.compose(tf.translation(*rng.uniform(-30, 30, 3)), quarter[rng.integers(len(quarter))])
        turn = quarter[rng.integers(len(quarter))] if rng.random() < 0.7 else _random_turn(rng)
        Pb = tf.compose(tf.translation(*rng.uniform(-30, 30, 3)), turn)
        if rng.random() < 0.3:  # coaxial: B's axis on A's
            Pb = tf.compose(Pa, tf.translation(0, 0, float(rng.uniform(-20, 20))), _rot(2, int(rng.integers(4))))
        fa, fb = contact.faces(ctx, ca)[0], contact.faces(ctx, cb)[0]
        ia, jb = np.meshgrid(np.arange(len(fa)), np.arange(len(fb)), indexing="ij")
        ia, jb = ia.ravel(), jb.ravel()
        lb = contact.surface_bounds(ctx, ca, ia, Pa, cb, jb, Pb)
        for k in np.nonzero(lb > 0)[0]:
            m = BRepExtrema_DistShapeShape(geom.place(fa[ia[k]], Pa), geom.place(fb[jb[k]], Pb))
            assert m.IsDone() and lb[k] <= m.Value() + 1e-9, (ca, cb, int(ia[k]), int(jb[k]), lb[k], m.Value())
            found += 1
    assert found > 100


def _rot(axis: int, quarters: int) -> np.ndarray:
    a = quarters * math.pi / 2
    c, s = round(math.cos(a)), round(math.sin(a))
    i, j = [(1, 2), (2, 0), (0, 1)][axis]
    m = np.eye(4)
    m[i, i], m[i, j], m[j, i], m[j, j] = c, -s, s, c
    return m


def _random_turn(rng) -> np.ndarray:
    q = rng.normal(size=4)
    w, x, y, z = q / np.linalg.norm(q)
    m = np.eye(4)
    m[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                 [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                 [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return m


@pytest.mark.slow
def test_a_task_past_its_cap_is_stopped(contacts_dir):
    from jig.audit import parallel

    ctx = _ctx(contacts_dir, workers=2)
    out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.1, 30.0, 0.2, 0.1], cap_s=3.0)
    assert out[0] == 0.1 and out[2] == 0.2 and out[3] == 0.1
    assert isinstance(out[1], parallel.TimedOut) and 3.0 <= out[1].seconds < 15.0  # CPU seconds used when stopped


@pytest.mark.slow
def test_tasks_past_the_cpu_budget_are_not_run(contacts_dir):
    """Once the tasks have used the budget between them, the rest are NotRun (never a result)."""
    from jig.audit import parallel

    ctx = _ctx(contacts_dir, workers=2)
    out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.4] * 10, cap_s=30.0, budget_cpu_s=1.0)
    done = [r for r in out if not isinstance(r, parallel.NotRun)]
    assert 2 <= len(done) <= 6 and all(r == 0.4 for r in done)
    assert all(isinstance(r, parallel.NotRun) for r in out[len(done):])  # in order: the first tasks ran
    ctx1 = _ctx(contacts_dir, workers=1)  # in this process too
    out = parallel.run_capped(ctx1, "jig.audit.parallel.spin_task", [0.3] * 6, cap_s=30.0, budget_cpu_s=0.5)
    assert [isinstance(r, parallel.NotRun) for r in out] == [False, False, True, True, True, True]


@pytest.mark.slow
def test_a_worker_over_its_memory_share_is_replaced(contacts_dir, monkeypatch):
    """Each task keeps 200 MB that no cache drop frees; with a share far below that, every worker
    retires after its task and a fresh one takes the next: all results still arrive, in order."""
    import psutil

    from jig.audit import parallel

    own = psutil.Process().memory_info().rss / 2**20
    monkeypatch.setattr(parallel, "WORKER_FLOOR_MB", 50.0)
    monkeypatch.setattr(parallel, "MEMORY_BUDGET_MB", own + 100.0)
    ctx = _ctx(contacts_dir, workers=2)
    out = parallel.run_capped(ctx, "jig.audit.parallel.hold_task", [200, 200, 200, 200], cap_s=30.0)
    assert out == [200, 200, 200, 200]


def test_a_part_whose_contacts_were_cut_off_is_not_called_floating(contacts_dir, monkeypatch):
    """The same on any machine: every contact of the plate but the post's is cut off. The post, which
    was measured and stands apart, is called floating (its nearest part is the plate, which is only
    named in it); the plate and the parts whose contacts were cut off are not."""
    from jig import audit
    from jig.audit import parallel

    real = parallel.run_capped

    def cut(ctx, fn_path, tasks, cap_s, **kw):
        out = real(ctx, fn_path, tasks, cap_s, **kw)
        if not fn_path.endswith("contact_task"):
            return out
        return [parallel.TimedOut(20.0) if "Plate:1" in t and "Post:1" not in t else r for t, r in zip(tasks, out)]

    monkeypatch.setattr(parallel, "run_capped", cut)
    rep = audit.run(contacts_dir / "snapshot", checks=["interference", "modelling"], workers=1)
    floating = [f["summary"].split(" touches nothing")[0] for f in rep.findings if "touches nothing" in f["summary"]]
    assert len(floating) == 2 and any("Near" in x for x in floating) and any("Post" in x for x in floating), floating
    cut_off = {p for u in rep.unknowns if u["kind"] == "contact_not_measured" for p in u["parts"]}
    assert {"Plate:1", "Touch:1", "Inner:1", "Sunk:1", "Roller:1", "Dome:1"} <= cut_off


@pytest.mark.slow
def test_unmeasured_pairs_are_unknowns_not_passes(contacts_dir):
    """With a time limit no exact check can meet, every box-near pair becomes an unknown: none is
    reported clear, and no part is called floating for want of a measured contact."""
    from jig import audit

    rep = audit.run(contacts_dir / "snapshot", checks=["interference", "modelling"], workers=2, exact_cap_s=1e-6)
    assert not [f for f in rep.findings if f["check"] == "interference"]
    # Near really floats (0.3 mm, measured by the floating check itself); the parts whose only
    # contacts went unmeasured must not be called floating
    unmeasured = {"Touch:1", "Inner:1", "Sunk:1", "Post:1", "Roller:1"}
    floating = [f for f in rep.findings if "touches nothing" in f["summary"]]
    assert [f["parts"][0] for f in floating] == ["Near:1"]
    assert not unmeasured & {f["parts"][0] for f in floating}
    u = [x for x in rep.unknowns if x["kind"] == "contact_not_measured"]
    assert u and sum(x["numbers"]["pairs"] for x in u) == rep.checked["interference"]["pairs_tested"]
    assert rep.checked["interference"]["not_measured"] == rep.checked["interference"]["pairs_tested"]


@pytest.mark.slow
def test_a_result_past_its_cap_is_cut_off_however_quickly_it_ended(contacts_dir):
    """A task that used more CPU than its cap is TimedOut even when it ended before the parent
    looked (between two polls), and so is one of too few tasks to start workers for, run here: the
    outcome depends on the work, not on how fast the machine is or when the check ran."""
    from jig.audit import parallel

    ctx = _ctx(contacts_dir, workers=2)
    out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.2, 0.2, 0.2], cap_s=0.05)
    assert all(isinstance(r, parallel.TimedOut) and r.seconds >= 0.05 for r in out)
    (one,) = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.2], cap_s=0.05)  # in this process
    assert isinstance(one, parallel.TimedOut) and one.seconds >= 0.05
    out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.01, 0.01, 0.01], cap_s=30.0)
    assert out == [0.01, 0.01, 0.01]
