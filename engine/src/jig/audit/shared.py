"""Do two solids overlap, and by how much? The one place that decides it, for every check.

The kernel's boolean alone cannot be trusted to say "no": it sometimes returns nothing, with or without a
warning, for solids that share a lot (faces that nearly coincide, bodies of one part that overlap; on
a real robot up to 217 mm3). So its answer stands only when it is a volume it is sure of. When it says
zero, or is not sure, the closed triangle meshes of the two parts are asked as well (jig.audit.meshsolid):

- A point deeper inside both meshes than either can stray from its part (STRAY_MM) is inside both
  parts: they overlap. The boolean is tried again with a small tolerance and a nudge, for an exact
  volume; if none agrees with the meshes, theirs is given, marked approximate.
- One mesh drawn in by meshsolid.SHRINK_MM shares nothing with the other: no overlap is deeper than
  TOUCH_BOUND_MM. The parts touch, and the answer says up to what depth that is known.
- Neither can be shown, or a part has no closed mesh: the boolean is tried again, and a separate piece of
  what it finds counts when it is thicker than the nudge or tolerance itself can make it (a part moved by
  a few micrometres against another it lies on shares a sliver with it).
- Failing that, one part is moved a little, both ways along the normals of the faces where the two meet and
  along the axes of both parts. When a move of TOUCH_FLOOR_MM brings them wholly clear, no overlap is deeper than
  that: they touch. When only a larger one does, up to CLEAR_MM, the answer is "bounded": whether they
  overlap is not known, only that it is by no more than that move. No single move frees a pin in a hole
  of its own size: there the meshes decide, or nothing does.
- Otherwise unknown. Never "no overlap".

A part known only as a mesh (a hidden part imported as one) is its own closed mesh; the kernel, for
which each of its triangles is a face, is not asked."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

MESH_MM = 0.03  # how finely exact parts are meshed for this
STRAY_MM = 1.5 * MESH_MM  # and how far such a mesh may be from its part, with room
LEFT_MM3 = 1e-4  # what a shrunk mesh may still share with the other part and count as nothing
# How deep an overlap may be that the meshes call "touch": the furthest a shrunk mesh's corner moves
# (0.09), the radius of the largest ball in LEFT_MM3 (0.03), and what a mesh strays (0.045)
TOUCH_BOUND_MM = 0.17
AGREE = 0.1  # a second boolean counts when it is this close to the meshes' volume (relative)
RETRIES = ((1e-4, 0.0), (0.0, 1.0), (1e-3, 0.0))  # (fuzzy tolerance, nudge) of the booleans tried again
NUDGE_MM = np.array([3.1e-3, -2.3e-3, 1.7e-3])
SLIVER = 5.0  # a piece found by a retry counts from this many times the retry's own nudge or tolerance in mean thickness
TOUCH_FLOOR_MM = 0.005  # an overlap known to be no deeper than this is a touch
CLEAR_MM = 0.1  # the furthest a part is moved to see whether the two come clear
SURE_MM = 1e-4  # they are clear when the kernel puts them further apart than this
HALVINGS = 5  # of the way from TOUCH_FLOOR_MM to CLEAR_MM, to find the least move that clears them
DIRECTIONS = 12  # normals of a mesh overlap tried as ways to clear it, besides the axes


class Part:
    """A solid to ask about, where it stands: its shape, and its closed mesh as triangles (n,3,3)
    (None when it has none), each made when first needed. mesh_only: the mesh is all there is."""

    def __init__(self, shape=None, *, mesh=None, shrunk=None, mesh_only: bool = False, axes=None) -> None:
        self._shape, self._mesh, self._shrunk, self.mesh_only = shape, mesh, shrunk, mesh_only
        self.axes = np.eye(3) if axes is None else axes  # rows: the directions it is drawn along

    @property
    def shape(self):
        if callable(self._shape):
            self._shape = self._shape()
        return self._shape

    @property
    def mesh(self) -> np.ndarray | None:
        if self._mesh is None:
            from jig.audit import geom

            self._mesh = (geom.solid_triangles(self.shape, MESH_MM),)
        elif callable(self._mesh):
            self._mesh = (self._mesh(),)
        return self._mesh[0]

    @property
    def shrunk(self) -> np.ndarray | None:
        if not isinstance(self._shrunk, tuple):
            from jig.audit import meshsolid

            T = self._shrunk() if callable(self._shrunk) else None if self.mesh is None else meshsolid.shrunk(self.mesh)
            self._shrunk = (T,)
        return self._shrunk[0]


@dataclass
class Overlap:
    """What two solids share. status: "overlap" (volume_mm3 is what they share), "touch" (nothing
    deeper than below_mm; volume_mm3 is 0), "apart" (their boxes do not meet), "bounded" (whether they
    overlap is not known, only that it is by at most below_mm) or "unknown"; for the last two volume_mm3 is
    NaN and `why` says what went wrong. approximate: measured on fine meshes, not by the kernel."""

    a: Part
    b: Part
    status: str
    volume_mm3: float
    shape: object = None  # the shared solid, when the kernel made it
    below_mm: float | None = None
    approximate: bool = False
    why: str = ""
    way: np.ndarray | None = None  # a touch shown by moving part a: the move, a few thousandths, that frees the two
    drawn: Overlap | None = None  # for a part moved out by a few thousandths (Ctx.for_pair): what they share as drawn
    _corners: tuple | None = None

    @property
    def overlapping(self) -> bool:
        return self.status == "overlap"

    @property
    def measured(self) -> bool:
        """Is it known whether they overlap?"""
        return self.status not in ("bounded", "unknown")

    def corners(self) -> tuple[np.ndarray, np.ndarray]:
        """(corners of the shared solid, normals of the faces that bound it), from the meshes."""
        if self._corners is None:
            from jig.audit import meshsolid

            self._corners = meshsolid.shared_points(self.a.mesh, self.b.mesh)
        return self._corners

    def points(self) -> np.ndarray:
        """Points spread over the surface of the shared solid."""
        from jig.audit import geom

        if not self.overlapping:
            return np.zeros((0, 3))
        return self.corners()[0] if self.shape is None else geom.mesh_points(self.shape, 0.05)

    def centre(self) -> np.ndarray:
        from jig.audit import geom

        if self.shape is not None:
            return geom.volume_centroid(self.shape)[1]
        p = self.corners()[0]
        return (p.min(axis=0) + p.max(axis=0)) / 2

    def depth(self):
        """How far part a must move to clear part b (geom.Depth). For a part moved out by a few thousandths the
        smaller of that and the depth as drawn: moved, it may also meet a face it is only flush with, and
        clearing that too can take much further."""
        d = self._depth()
        e = self.drawn.depth() if self.drawn is not None else None
        return e if e is not None and e.exact and e.depth_mm < d.depth_mm else d

    def _depth(self):
        from jig.audit import geom, meshsolid

        def meshes_clear(v) -> bool:
            A, B = self.a.shrunk, self.b.mesh
            return A is None or B is None or meshsolid.shared_volume(A + v, B) <= LEFT_MM3

        if self.shape is not None:
            return geom.overlap_depth(self.a.shape, self.b.shape, self.shape, also_clear=meshes_clear)
        A, B = self.a.mesh, self.b.mesh
        pts, normals = self.corners()
        tol = max(geom.VOLUME_TOL_MM3, 1e-6 * self.volume_mm3)
        box = [(T.min(axis=(0, 1)), T.max(axis=(0, 1))) for T in (A, B)]
        return geom.clearing_move(pts, [np.eye(3)[i] for i in range(3)] + list(normals[:DIRECTIONS]),
                                  lambda v: meshsolid.shared_volume(A + v, B) <= tol, *box, self.centre())


HEAVY_FACES, HEAVY_FREEFORM = 300, 20  # two parts with more faces than this between them: their boolean may take seconds


def heavy(ctx, a: str, b: str) -> bool:
    """Is the kernel's boolean of these two parts of a snapshot likely to be slow?"""
    from jig.audit import contact

    ca, cb = ctx.occ[a].component, ctx.occ[b].component
    if contact.mesh_only(ctx, ca) or contact.mesh_only(ctx, cb):
        return False  # not asked anyway
    (na, fa), (nb, fb) = contact.face_counts(ctx, ca), contact.face_counts(ctx, cb)
    return na + nb > HEAVY_FACES or fa + fb > HEAVY_FREEFORM


def between(a, b, *, volume_tol_mm3: float = 1e-3, mover=None) -> Overlap:
    """What two solids share, as the module says. a, b: shapes, or Parts that keep their meshes.
    mover: moves a and measures its distance to b (default: Mover, on the shapes themselves)."""
    from jig.audit import geom, meshsolid

    a, b = (x if isinstance(x, Part) else Part(geom.unwrap(x)) for x in (a, b))
    if a.mesh_only or b.mesh_only:
        if a.mesh is not None and b.mesh is not None:
            v = meshsolid.shared_volume(a.mesh, b.mesh)
            if a.mesh_only and b.mesh_only:  # the meshes are the parts
                return Overlap(a, b, "overlap", v, approximate=True) if v > volume_tol_mm3 else Overlap(a, b, "touch", 0.0, below_mm=0.0, approximate=True)
            said = by_mesh(a, b)  # the other's mesh strays from it: facets alone may share a little
            if said == "overlap":
                return Overlap(a, b, "overlap", v, approximate=True)
            if said == "touch":
                return Overlap(a, b, "touch", 0.0, below_mm=TOUCH_BOUND_MM, approximate=True)
        return _or_bound(a, b, mover, "one part is known only as a mesh")
    elif geom.boxes_apart(a.shape, b.shape, 1.0):
        return Overlap(a, b, "apart", 0.0)
    first = geom.boolean_common(a.shape, b.shape)
    if first.proven and first.volume_mm3 > volume_tol_mm3:
        return Overlap(a, b, "overlap", first.volume_mm3, first.shape)
    said = by_mesh(a, b)
    if said == "touch":
        if first.volume_mm3 > volume_tol_mm3:  # a thin overlap the kernel measured, but warned about
            return Overlap(a, b, "overlap", first.volume_mm3, first.shape, approximate=True, why=first.why)
        return Overlap(a, b, "touch", 0.0, below_mm=TOUCH_BOUND_MM)
    want = meshsolid.shared_volume(a.mesh, b.mesh) if said == "overlap" else None
    if want is not None and _agrees(first, want):
        return Overlap(a, b, "overlap", first.volume_mm3, first.shape)
    for fuzzy, nudge in RETRIES:
        c = geom.boolean_common(a.shape, geom.translated(b.shape, nudge * NUDGE_MM) if nudge else b.shape, fuzzy_mm=fuzzy)
        if want is not None and _agrees(c, want):
            return Overlap(a, b, "overlap", c.volume_mm3, c.shape)
        if want is None and c.proven and c.volume_mm3 > volume_tol_mm3:
            own = max(fuzzy, nudge * float(np.linalg.norm(NUDGE_MM)))
            v, shape = _thick_pieces(c.shape, max(SLIVER * own, TOUCH_FLOOR_MM))
            if v > volume_tol_mm3:
                return Overlap(a, b, "overlap", v, shape)
    if want is not None:
        return Overlap(a, b, "overlap", want, approximate=True, why=first.why or "the kernel's boolean found nothing")
    return _or_bound(a, b, mover, first.why or "the kernel's boolean found nothing")


def _or_bound(a: Part, b: Part, mover, why: str) -> Overlap:
    """Neither the boolean nor the meshes could tell: the least move that brings the parts clear bounds it."""
    x, way = _least_clearing_move(mover or Mover(a, b))
    if x is not None and x <= TOUCH_FLOOR_MM:
        return Overlap(a, b, "touch", 0.0, below_mm=TOUCH_FLOOR_MM, way=way)
    why = f"{why}, and " + ("a part has no closed mesh to check it with" if a.mesh is None or b.mesh is None else
                            "the parts' meshes can neither show an overlap nor rule one out")
    return Overlap(a, b, "unknown" if x is None else "bounded", float("nan"), below_mm=x, why=why)


def without_kernel(ctx, a: str, b: str) -> Overlap:
    """What two occurrences share in the saved pose when the kernel's boolean ran out of time: an overlap only where the
    meshes show one for certain, a touch only where a move of TOUCH_FLOOR_MM frees the two. That the meshes
    call them touching rules out nothing thinner than TOUCH_BOUND_MM, which is then all that is known."""
    from jig.audit import meshsolid

    A, B = part_of(ctx, a, ctx.placement(a)), part_of(ctx, b, ctx.placement(b))
    said = by_mesh(A, B)
    why = "the kernel's boolean did not finish"
    if said == "overlap":
        return Overlap(A, B, "overlap", meshsolid.shared_volume(A.mesh, B.mesh), approximate=True, why=why)
    o = _or_bound(A, B, _Placed(ctx, a, b, ctx.placement(a), ctx.placement(b)), why)
    if said == "touch" and not o.measured:
        o.status, o.below_mm = "bounded", min(TOUCH_BOUND_MM, o.below_mm or TOUCH_BOUND_MM)
    return o


def _least_clearing_move(m) -> tuple[float | None, np.ndarray | None]:
    """(length, the move itself) of the shortest move found that brings the parts wholly clear, at most
    CLEAR_MM; (None, None): none does. The move tried is longer by SURE_MM, the distance that has to be left
    after it."""
    ways: list[np.ndarray] = []
    for x in m.directions():
        n = np.asarray(x, dtype=float) / max(float(np.linalg.norm(x)), 1e-12)
        if np.linalg.norm(n) > 0.5 and not any(float(n @ w) > 1.0 - 1e-9 for w in ways):
            ways += [n, -n]
    clear = lambda n, x: m.distance(n * (x + SURE_MM)) > SURE_MM
    for n in ways:
        if clear(n, TOUCH_FLOOR_MM):
            return TOUCH_FLOOR_MM, n * (TOUCH_FLOOR_MM + SURE_MM)
    best = way = None
    for n in ways:
        hi = CLEAR_MM if best is None else best
        if not clear(n, hi):
            continue  # not better than the best so far
        lo = TOUCH_FLOOR_MM
        for _ in range(HALVINGS):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if clear(n, mid) else (mid, hi)
        best, way = hi, n * (hi + SURE_MM)
    return best, way


class Mover:
    """Part a moved by a vector, against part b where it is."""

    def __init__(self, a: Part, b: Part) -> None:
        self.a, self.b = a, b

    def directions(self) -> list[np.ndarray]:
        from jig.audit import geom

        out = [*self.a.axes, *self.b.axes]
        if self.a.shape is None or self.b.shape is None:
            return out
        try:
            d = geom.distance(self.a.shape, self.b.shape)
        except RuntimeError:
            return out
        return geom.normals_at(self.a.shape, d.point_a) + geom.normals_at(self.b.shape, d.point_b) + out

    def distance(self, v: np.ndarray) -> float:
        """0 as well when it is not known, or when one part is inside the other."""
        from jig.audit import geom

        if self.a.shape is None or self.b.shape is None:
            return 0.0
        A = geom.translated(self.a.shape, v)
        try:
            d = geom.distance(A, self.b.shape).distance_mm
        except RuntimeError:
            return 0.0
        return 0.0 if d > SURE_MM and (geom.holds(A, self.b.shape) or geom.holds(self.b.shape, A)) else d


class _Placed(Mover):
    """The same for two occurrences of the audited snapshot, by the contact stages (jig.audit.contact)."""

    def __init__(self, ctx, a: str, b: str, Pa: np.ndarray, Pb: np.ndarray) -> None:
        self.ctx, self.ids, self.P = ctx, (a, b), (Pa, Pb)

    def directions(self) -> list[np.ndarray]:
        from jig.audit import contact

        out = [*self.P[0][:3, :3].T, *self.P[1][:3, :3].T]
        r = contact.contact(self.ctx, *self.ids, *self.P)
        return contact.normals_at(self.ctx, self.ids[0], self.P[0], r.get("point_a")) + contact.normals_at(self.ctx, self.ids[1], self.P[1], r.get("point_b")) + out

    def distance(self, v: np.ndarray) -> float:
        from jig.audit import contact

        M = self.P[0].copy()
        M[:3, 3] += v
        r = contact.contact(self.ctx, *self.ids, M, self.P[1])
        return r["lower_bound_mm"] if r.get("apart") else r.get("distance_mm", 0.0)  # "inside" is a distance of 0


def _thick_pieces(shape, least_mm: float) -> tuple[float, object]:
    """(volume, compound) of the separate pieces of a shared solid whose mean thickness, twice the volume over
    the surface, is at least least_mm. Each piece by itself: a sliver beside a real overlap hides nothing."""
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound

    from jig.audit import geom
    from jig.snapshot.geometry import area

    comp, bld, v = TopoDS_Compound(), BRep_Builder(), 0.0
    bld.MakeCompound(comp)
    for x in geom.solids(shape):
        vx = geom.volume(x)
        if 2.0 * vx / max(area(x), 1e-12) >= least_mm:
            bld.Add(comp, x)
            v += vx
    return v, comp


def _agrees(c, want: float) -> bool:
    return c.shape is not None and abs(c.volume_mm3 - want) <= AGREE * want  # false for NaN


def by_mesh(a: Part, b: Part) -> str | None:
    """What the closed meshes of two parts show: "overlap" when some point is deeper in both than a
    mesh can stray, "touch" when no overlap is deeper than TOUCH_BOUND_MM, None when they cannot tell."""
    from jig.audit import meshsolid

    if a.mesh is None or b.mesh is None:
        return None
    order = [(a, b), (b, a)] if len(a.mesh) <= len(b.mesh) else [(b, a), (a, b)]
    for x, y in order:  # shrink the smaller one; the other when the first is too thin for that
        S, Y = x.shrunk, y.mesh
        if meshsolid.shared_volume(S, Y) > LEFT_MM3:
            pts = meshsolid.shared_points(S, Y)[0]
            return "overlap" if meshsolid.deep_point(x.mesh, Y, pts, STRAY_MM) is not None else None
        lo, hi = Y.min(axis=(0, 1)), Y.max(axis=(0, 1))
        near = np.all(x.mesh.max(axis=1) >= lo, axis=1) & np.all(x.mesh.min(axis=1) <= hi, axis=1)
        if not meshsolid.thin(x.mesh, near):
            return "touch"
    return None


# ---------------------------------------------------------------- the audit's parts


def part_of(ctx, occ_id: str, P: np.ndarray) -> Part:
    """An occurrence of the audited snapshot at a placement; its meshes are made once per component."""
    from jig.audit import contact

    cid = ctx.occ[occ_id].component

    def moved(T):
        return None if T is None else T @ P[:3, :3].T + P[:3, 3]

    return Part(lambda: ctx.shape(occ_id, placement=P), mesh=lambda: moved(contact.closed_mesh(ctx, cid)),
                shrunk=lambda: moved(contact.shrunk_mesh(ctx, cid)), mesh_only=contact.mesh_only(ctx, cid), axes=P[:3, :3].T)


def overlap(ctx, a: str, b: str, Pa: np.ndarray | None = None, Pb: np.ndarray | None = None) -> Overlap:
    """What two occurrences share, in the saved pose or at the given placements. In the view of a pair under the
    touch floor (Ctx.for_pair), an overlap that is that thin as drawn is a touch."""
    Pa, Pb = ctx.placement(a) if Pa is None else Pa, ctx.placement(b) if Pb is None else Pb
    o = _at(ctx, a, b, Pa, Pb)
    if ctx.moved_out and (o.overlapping or not o.measured):
        drawn = _as_drawn(ctx, a, b, Pa, Pb)
        if _is_thin(drawn):
            return Overlap(o.a, o.b, "touch", 0.0, below_mm=TOUCH_BOUND_MM)
        o.drawn = drawn if drawn.overlapping else None
    return o


def _at(ctx, a: str, b: str, Pa: np.ndarray, Pb: np.ndarray) -> Overlap:
    return between(part_of(ctx, a, Pa), part_of(ctx, b, Pb), volume_tol_mm3=ctx.opt.volume_tol_mm3, mover=_Placed(ctx, a, b, Pa, Pb))


def _as_drawn(ctx, a: str, b: str, Pa: np.ndarray, Pb: np.ndarray) -> Overlap:
    return _at(ctx, a, b, ctx.as_drawn(a, Pa), ctx.as_drawn(b, Pb))


def thin_as_drawn(ctx, a: str, b: str, Pa: np.ndarray, Pb: np.ndarray) -> bool:
    """For a pair swept with one part moved out by a few thousandths (Ctx.for_pair), at placements where they then
    overlap: is that overlap only what the move and the drawing make of two faces in one place? The part
    moved out of a floor is moved into a ceiling drawn flush. Judged on the parts as they are drawn: they share
    nothing, or only pieces that are slabs thinner than the touch floor. What cannot be measured is not thin."""
    return ctx.moved_out and _is_thin(_as_drawn(ctx, a, b, Pa, Pb))


def _is_thin(o: Overlap) -> bool:
    from jig.audit import geom
    from jig.audit.checks.interference import SKIN_MM

    if not o.overlapping:
        return o.measured
    pieces = geom.solids(o.shape) if o.shape is not None and not o.approximate else []
    return bool(pieces) and all(_slab_mm(p) < SKIN_MM for p in pieces)


def _slab_mm(solid) -> float:
    """The smallest extent of a solid, along the axes and its flat faces' normals."""
    from jig.audit import geom

    pts = geom.mesh_points(solid, 0.02)
    if not len(pts):
        return float("inf")
    return min(float(np.ptp(pts @ (n / np.linalg.norm(n)))) for n in [*np.eye(3), *geom.planar_normals(solid)])
