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
- Neither can be shown, or a part has no closed mesh: unknown. Never "no overlap".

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
DIRECTIONS = 12  # normals of a mesh overlap tried as ways to clear it, besides the axes


class Part:
    """A solid to ask about, where it stands: its shape, and its closed mesh as triangles (n,3,3)
    (None when it has none), each made when first needed. mesh_only: the mesh is all there is."""

    def __init__(self, shape=None, *, mesh=None, shrunk=None, mesh_only: bool = False) -> None:
        self._shape, self._mesh, self._shrunk, self.mesh_only = shape, mesh, shrunk, mesh_only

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
    deeper than below_mm; volume_mm3 is 0), "apart" (their boxes do not meet) or "unknown" (volume_mm3
    is NaN, `why` says what went wrong). approximate: measured on fine meshes, not by the kernel."""

    a: Part
    b: Part
    status: str
    volume_mm3: float
    shape: object = None  # the shared solid, when the kernel made it
    below_mm: float | None = None
    approximate: bool = False
    why: str = ""
    drawn: Overlap | None = None  # for a part moved out by a few thousandths (Ctx.for_pair): what they share as drawn
    _corners: tuple | None = None

    @property
    def overlapping(self) -> bool:
        return self.status == "overlap"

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


def between(a, b, *, volume_tol_mm3: float = 1e-3) -> Overlap:
    """What two solids share, as the module says. a, b: shapes, or Parts that keep their meshes."""
    from jig.audit import geom, meshsolid

    a, b = (x if isinstance(x, Part) else Part(geom.unwrap(x)) for x in (a, b))
    if a.mesh_only or b.mesh_only:
        if a.mesh is not None and b.mesh is not None:
            v = meshsolid.shared_volume(a.mesh, b.mesh)
            stray = 0.0 if a.mesh_only and b.mesh_only else TOUCH_BOUND_MM
            return Overlap(a, b, "overlap", v, approximate=True) if v > volume_tol_mm3 else Overlap(a, b, "touch", 0.0, below_mm=stray, approximate=True)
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
        if (want is not None and _agrees(c, want)) or (want is None and c.proven and c.volume_mm3 > volume_tol_mm3):
            return Overlap(a, b, "overlap", c.volume_mm3, c.shape)
    if want is not None:
        return Overlap(a, b, "overlap", want, approximate=True, why=first.why or "the kernel's boolean found nothing")
    why = first.why or "the kernel's boolean found nothing"
    return Overlap(a, b, "unknown", float("nan"), why=f"{why}, and " + (
        "a part has no closed mesh to check it with" if a.mesh is None or b.mesh is None else "the parts' meshes can neither show an overlap nor rule one out"))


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
                shrunk=lambda: moved(contact.shrunk_mesh(ctx, cid)), mesh_only=contact.mesh_only(ctx, cid))


def overlap(ctx, a: str, b: str, Pa: np.ndarray | None = None, Pb: np.ndarray | None = None) -> Overlap:
    """What two occurrences share, in the saved pose or at the given placements. In the view of a pair under the
    touch floor (Ctx.for_pair), an overlap that is that thin as drawn is a touch."""
    Pa, Pb = ctx.placement(a) if Pa is None else Pa, ctx.placement(b) if Pb is None else Pb
    o = between(part_of(ctx, a, Pa), part_of(ctx, b, Pb), volume_tol_mm3=ctx.opt.volume_tol_mm3)
    if ctx.moved_out and o.overlapping:
        drawn = _as_drawn(ctx, a, b, Pa, Pb)
        if _is_thin(drawn):
            return Overlap(o.a, o.b, "touch", 0.0, below_mm=TOUCH_BOUND_MM)
        o.drawn = drawn if drawn.overlapping else None
    return o


def _as_drawn(ctx, a: str, b: str, Pa: np.ndarray, Pb: np.ndarray) -> Overlap:
    return between(part_of(ctx, a, ctx.as_drawn(a, Pa)), part_of(ctx, b, ctx.as_drawn(b, Pb)), volume_tol_mm3=ctx.opt.volume_tol_mm3)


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
        return o.status != "unknown"
    pieces = geom.solids(o.shape) if o.shape is not None and not o.approximate else []
    return bool(pieces) and all(_slab_mm(p) < SKIN_MM for p in pieces)


def _slab_mm(solid) -> float:
    """The smallest extent of a solid, along the axes and its flat faces' normals."""
    from jig.audit import geom

    pts = geom.mesh_points(solid, 0.02)
    if not len(pts):
        return float("inf")
    return min(float(np.ptp(pts @ (n / np.linalg.norm(n)))) for n in [*np.eye(3), *geom.planar_normals(solid)])
