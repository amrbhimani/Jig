"""Shared state for one audit run: the snapshot, the options, part kinds, joint ranges, and the
saved-pose contact analysis every check builds on (computed once, lazily)."""

from __future__ import annotations

import copy
import math
import re
import time
from dataclasses import dataclass, field

import numpy as np

from jig.audit import kinds as K

CONTACT_TOL_MM = 0.05  # closer than this counts as touching
VOLUME_TOL_MM3 = 1e-3  # overlap below this is the numerical noise of a contact
PRESS_FIT_MAX_MM = 0.1  # radial interference accepted as a press fit (coaxial)
LOCAL_SHAPES = 128  # exact shapes a Ctx keeps at hand
CONCENTRIC_TOL_MM = 0.01  # axes closer than this are concentric


@dataclass
class Options:
    floor_mm: float = 3.0
    preferred_mm: float = 5.0
    contact_tol_mm: float = CONTACT_TOL_MM
    volume_tol_mm3: float = VOLUME_TOL_MM3
    sweep_step_mm: float = 1.0  # point travel between samples while two parts touch or overlap
    combined_resolution_mm: float = 2.0  # smallest cell (point travel) in the combined-pose search
    exclude_tags: tuple[str, ...] = ("reference", "removed")  # removed: taken off in an overlay
    workers: int = 1
    rules: dict | None = None
    motion_budget_s: float | None = 600.0  # the motion sweeps, and apart the combined searches, may use this x workers of CPU
    scratch_dir: str | None = None  # where this audit's processes share the meshes they make (contact.closed_mesh)
    exact_cap_s: float | None = 20.0  # longest exact check of one part pair in the saved pose (with workers)
    drawn_in: dict = field(default_factory=dict)  # pair -> (part, move): pairs under the touch floor, see Ctx.for_pair


@dataclass
class DofRange:
    joint: str
    dof: str
    kind: str  # rotate | slide
    axis: np.ndarray
    origin: np.ndarray  # rotate only
    saved: float
    lo: float | None
    hi: float | None
    limits: str
    multi: bool  # the joint has more than one dof

    @property
    def unit(self) -> str:
        return "deg" if self.kind == "rotate" else "mm"

    @property
    def label(self) -> str:
        return f"{self.joint}.{self.dof}" if self.multi else self.joint

    @property
    def unlimited(self) -> bool:
        """A turn with no limit on either side: its real range is not in the CAD."""
        return self.kind == "rotate" and self.lo is None and self.hi is None

    def sweep_range(self) -> tuple[float, float] | None:
        """The range to sweep: the limits; a full turn from the saved value for a rotation with no
        limits (or one); None for a slide missing a limit or a locked joint."""
        if self.lo is not None and self.hi is not None:
            if self.hi - self.lo <= 1e-9:
                return None
            return (self.lo, self.hi)
        if self.kind == "rotate":
            if self.lo is not None:
                return (self.lo, self.lo + 360.0)
            if self.hi is not None:
                return (self.hi - 360.0, self.hi)
            return (self.saved - 180.0, self.saved + 180.0)
        return None

    def pose(self, value: float) -> dict:
        return {self.joint: {self.dof: float(value)}} if self.multi else {self.joint: float(value)}


@dataclass
class PairInfo:
    a: str
    b: str
    distance_mm: float
    point_a: np.ndarray
    point_b: np.ndarray
    overlap_mm3: float = 0.0
    overlap: object = None  # the shared solid (overlapping pairs only)
    approximate: bool = False  # the overlap was measured on fine meshes of the parts, not by the kernel
    overlap_below_mm: float | None = None  # touching: an overlap deeper than this is ruled out (None: not asked)
    kind: str = "separate"  # see classify()
    detail: dict = field(default_factory=dict)
    unmeasured: str | None = None  # "contact" or "overlap": the exact check ran past its time cap
    overlap_points: object = None  # points of the shared solid, from the worker that measured it
    skin: bool = False  # the overlap is under the touch floor (checks/interference.py): a touch everywhere else too

    @property
    def touching(self) -> bool:
        return self.distance_mm <= CONTACT_TOL_MM

    @property
    def overlapping(self) -> bool:
        return self.overlap_mm3 > VOLUME_TOL_MM3 and not self.skin


INTENDED_OVERLAP = {"press_fit", "thread"}


def base_name(name: str) -> str:
    return re.sub(r":\d+$", "", name)


class Ctx:
    def __init__(self, snap, options: Options | None = None, focus=None) -> None:
        self.snap = snap
        self.opt = options or Options()
        self.focus = set(focus) if focus else None
        self._out: tuple[str, np.ndarray] | None = None  # (part, its placement's correction): only in a view from for_pair
        self.protect: set[str] = set(self.focus or ())  # parts asked about: their clashes are reported as found (empty in a --since rerun)
        self.t0 = time.perf_counter()
        self.timings: dict[str, float] = {}
        occs = snap.structure.occurrences
        self.occ = snap.occurrences
        self.comp_of = {o.id: snap.components[o.component] for o in occs}
        excl = set(self.opt.exclude_tags)
        self.geom_ids = [
            o.id
            for o in occs
            if self.comp_of[o.id].geometry is not None and self.comp_of[o.id].geometry.mesh is not None and not (set(o.tags) & excl)
        ]
        self.field_ids = {o for o in self.geom_ids if "field" in self.occ[o].tags}
        self.robot_ids = [o for o in self.geom_ids if o not in self.field_ids]
        self.robot_set = set(self.robot_ids)
        self.geom_set = set(self.geom_ids)
        self.kind: dict[str, str | None] = {}
        self.kind_source: dict[str, str] = {}
        for o in self.geom_ids:
            k, src = K.kind_of(self.comp_of[o])
            self.kind[o], self.kind_source[o] = k, src
        mt = getattr(snap.manifest, "mesh_tolerance_mm", None)
        self.mesh_pad = float(mt) if mt else 0.5
        self._local: dict[str, object] = {}
        self._last_overlap: tuple = (None, None)  # (pair, what it shares): see overlap_of
        self.worker_events: dict[str, int] = {}  # what became of the worker processes (parallel.EVENTS)
        self.task_errors: list[tuple] = []  # (stage, its tasks, [(task, parallel.TaskError)])
        self._rounds_local: dict[str, list] = {}
        self._pairs: dict[tuple[str, str], PairInfo] | None = None
        self._dofs: list[DofRange] | None = None
        self._moved: dict[str, list[str]] = {}
        self._moved_err: dict[str, str] = {}
        self._between_grounds: dict[str, list[str]] = {}
        self._sym: dict[tuple[str, str], bool] = {}
        self.sweeps: dict = {}  # cache shared by motion and clearance
        self.closest: dict = {}  # (a, b) -> closest approach of parts that move relative to each other
        self.deferred: dict[str, list] = {}  # what one check left for another, by pair
        self.stop_at: float | None = None  # time.perf_counter() at which the running stage must stop (parallel.run_capped)
        self.cut: dict[str, int] = {}  # what the deadline left undone: {what: count}
        self.search_ranges: dict[str, tuple[float, float]] = {}  # joint -> the values a combined search is held to
        self.changed: set[str] | None = None  # an audit --since: the new and changed parts among the focus
        self.whole: set[str] = set()  # joints with no limits whose free range is searched among all parts, focus or not
        self.focus_joints: set[str] = set()  # joints that move a focus part or bring parts near one

    # ------------------------------------------------------------ named poses (team.json)

    def named_poses(self) -> tuple[list[dict], list[dict]]:
        """The snapshot's named poses: (those the CAD can reach, those it cannot), each
        {name, kind, values} plus, for the second list, the error that stops it."""
        if getattr(self, "_named", None) is None:
            from jig.core import JigError

            ok, bad = [], []
            team = getattr(self.snap, "team", None)
            for p in (team.poses if team is not None else []):
                row = {"name": p.name, "kind": p.kind, "values": dict(p.values)}
                try:
                    self.snap.placements(p.values)
                    ok.append(row)
                except JigError as e:
                    bad.append({**row, "error": e.code, "message": e.message,
                                **{k: v for k, v in e.data.items() if k in ("joint", "dof", "joints") or k.startswith(("value_", "min_", "max_"))}})
            self._named = (ok, bad)
        return self._named

    def pose_label(self, pose: dict) -> str:
        """'Intake deployed (Intake Pivot 135)' for a named pose, else the values."""
        vals = ", ".join(f"{k} {v:g}" if not isinstance(v, dict) else f"{k} " + " ".join(f"{a} {b:g}" for a, b in v.items()) for k, v in (pose or {}).items())
        for p in self.named_poses()[0]:
            if p["values"] == pose:
                return f"the {p['name']!r} pose ({vals})" if vals else f"the {p['name']!r} pose"
        return f"the pose {vals}" if vals else "the saved pose"

    # ------------------------------------------------------------ the deadline

    def past_stop(self) -> bool:
        return self.stop_at is not None and time.perf_counter() >= self.stop_at

    def note_cut(self, what: str, n: int = 1) -> None:
        self.cut[what] = self.cut.get(what, 0) + n

    # ------------------------------------------------------------ names and helpers

    def name(self, occ_id: str) -> str:
        return self.occ[occ_id].name

    def label(self, occ_id: str) -> str:
        """Plain name for a summary: the component name, plus 'hidden' when hidden."""
        n = base_name(self.occ[occ_id].name)
        return f"{n} (hidden)" if self.occ[occ_id].hidden else n

    def hidden(self, occ_id: str) -> bool:
        return bool(self.occ[occ_id].hidden)

    def is_fastener(self, o: str) -> bool:
        return self.kind.get(o) in K.FASTENERS

    def is_flexible(self, o: str) -> bool:
        return K.is_flexible(self.comp_of[o])

    def note_closest(self, a: str, b: str, distance_mm: float, pose: dict, point_a, point_b) -> None:
        """Record a closest approach between two parts that move relative to each other (the
        pipeline's fit stage reads these from checked["closest"]). Keeps the smallest per pair."""
        if not self.in_focus([a, b]):
            return
        p = self.pairs().get((a, b) if a < b else (b, a))
        if p is not None and p.touching and not p.overlapping:
            return  # joined in the saved pose (a shaft in its bore): no clearance to speak of
        key = (a, b) if a < b else (b, a)
        if key[0] != a:
            point_a, point_b = point_b, point_a
        old = self.closest.get(key)
        if old is None or distance_mm < old["clearance_mm"]:
            self.closest[key] = {"parts": list(key), "clearance_mm": float(distance_mm), "pose": pose,
                                 "points_mm": [np.asarray(point_a, dtype=float).tolist(), np.asarray(point_b, dtype=float).tolist()]}

    def in_focus(self, parts) -> bool:
        return self.focus is None or bool(self.focus & set(parts))

    def timed(self, key: str, t0: float) -> None:
        self.timings[key] = self.timings.get(key, 0.0) + time.perf_counter() - t0

    # ------------------------------------------------------------ geometry

    def local_shape(self, comp_id: str):
        s = self._local.get(comp_id)
        if s is None:
            from jig.audit import geom

            s = geom.unwrap(self.snap.local_shape(comp_id))
            self._local[comp_id] = s
            while len(self._local) > LOCAL_SHAPES:  # the oldest goes: the snapshot's own cache is bounded, and this must not undo it
                del self._local[next(iter(self._local))]
        return s

    def for_pair(self, a: str, b: str) -> Ctx:
        """This robot as the pair is swept and searched. Two parts under the touch floor are drawn a few
        thousandths of a mm into each other: that overlap goes with them wherever they slide, and would hide a
        real clash on the way. One of them is taken moved out by that much, so that they only touch, and are
        checked like any two parts drawn flush. The same Ctx for any other pair."""
        at = self.opt.drawn_in.get((a, b) if a < b else (b, a))
        if at is None:
            return self
        part, move = at
        P, T = self.snap.placement(part, None), np.eye(4)
        T[:3, 3] = move
        view = copy.copy(self)
        view._out = (part, np.linalg.inv(P) @ T @ P)
        return view

    def _corrected(self, occ_id: str, m: np.ndarray) -> np.ndarray:
        return m @ self._out[1] if self._out is not None and self._out[0] == occ_id else m

    @property
    def moved_out(self) -> bool:
        """Is this the view of a pair under the touch floor (for_pair)?"""
        return self._out is not None

    def as_drawn(self, occ_id: str, m: np.ndarray) -> np.ndarray:
        """A placement taken from this view, without the view's correction."""
        return m @ np.linalg.inv(self._out[1]) if self._out is not None and self._out[0] == occ_id else m

    def placement(self, occ_id: str, pose=None) -> np.ndarray:
        return self._corrected(occ_id, self._placement(occ_id, pose))

    def _placement(self, occ_id: str, pose=None) -> np.ndarray:
        if not pose:
            return self.snap.placement(occ_id, None)
        g = getattr(self.snap, "graph", None)
        if g is not None and occ_id in g.index:  # fast path; an overlay's new parts go the long way
            T = g.link_transforms(pose)
            return T[g.link_of[g.index[occ_id]]] @ self.snap.placement(occ_id, None)
        return self.snap.placement(occ_id, pose)

    def placements_for(self, occ_ids, pose) -> dict[str, np.ndarray]:
        if not pose:
            return {o: self.placement(o, None) for o in occ_ids}
        g = getattr(self.snap, "graph", None)
        if g is not None and all(o in g.index for o in occ_ids):
            T = g.link_transforms(pose)
            return {o: self._corrected(o, T[g.link_of[g.index[o]]] @ self.snap.placement(o, None)) for o in occ_ids}
        return {o: self.placement(o, pose) for o in occ_ids}

    def shape(self, occ_id: str, pose=None, placement: np.ndarray | None = None):
        from jig.audit import geom

        m = placement if placement is not None else self.placement(occ_id, pose)
        return geom.place(self.local_shape(self.occ[occ_id].component), m)

    def part_volume(self, occ_id: str) -> float:
        cid = self.occ[occ_id].component
        key = ("vol", cid)
        if key not in self._rounds_local:
            from jig.audit import geom

            self._rounds_local[key] = geom.volume(self.local_shape(cid))
        return self._rounds_local[key]

    def rounds(self, occ_id: str, placement: np.ndarray | None = None) -> list:
        from jig.audit import geom

        cid = self.occ[occ_id].component
        if cid not in self._rounds_local:
            self._rounds_local[cid] = geom.rounds(self.local_shape(cid))
        m = placement if placement is not None else self.placement(occ_id)
        return [r.moved(m) for r in self._rounds_local[cid]]

    def boxes(self, pose=None) -> tuple[list[str], np.ndarray, np.ndarray]:
        if pose is None and getattr(self, "_saved_boxes", None) is not None:
            return self._saved_boxes
        out = self._boxes(pose)
        if pose is None:
            self._saved_boxes = out
        return out

    def _boxes(self, pose) -> tuple[list[str], np.ndarray, np.ndarray]:
        ids, lo, hi = self.snap.world_boxes(pose)
        keep = [i for i, o in enumerate(ids) if o in self.geom_set]
        # the snapshot's boxes contain each whole part (exact boxes, or mesh boxes it grew by the
        # mesh tolerance itself), so no padding here
        return [ids[i] for i in keep], lo[keep], hi[keep]

    def mesh_world(self, occ_id: str, placement: np.ndarray) -> np.ndarray:
        v, _ = self.snap.local_mesh(self.occ[occ_id].component)
        v = np.asarray(v, dtype=np.float64)
        return v @ placement[:3, :3].T + placement[:3, 3]

    # ------------------------------------------------------------ joints

    def dofs(self) -> list[DofRange]:
        if self._dofs is None:
            out = []
            for j in self.snap.motion.joints:
                if j.type == "rigid" or j.suppressed:
                    continue
                for d in j.dofs:
                    if d.kind == "rotate":
                        out.append(DofRange(j.name, d.name, "rotate", np.asarray(d.axis, float), np.asarray(d.origin_mm, float), d.value_deg, d.min_deg, d.max_deg, d.limits, len(j.dofs) > 1))
                    else:
                        out.append(DofRange(j.name, d.name, "slide", np.asarray(d.axis, float), np.zeros(3), d.value_mm, d.min_mm, d.max_mm, d.limits, len(j.dofs) > 1))
            self._dofs = out
        return self._dofs

    def moved_by(self, joint: str) -> list[str]:
        """Occurrences with geometry this joint moves ([] if it cannot move on its own)."""
        if joint not in self._moved:
            from jig.core import JigError

            try:
                ids = self.snap.moved_by(joint)
            except JigError as e:
                self._moved_err[joint] = e.code
                self._between_grounds[joint] = list(e.data.get("grounded") or [])
                ids = []
            self._moved[joint] = [o for o in ids if o in self.geom_set]
        return self._moved[joint]

    def between_grounds(self, joint: str) -> list[str]:
        """The two grounded parts this joint sits between, when that is why it cannot be moved."""
        self.moved_by(joint)
        return self._between_grounds.get(joint, [])

    def moved_error(self, joint: str) -> str | None:
        self.moved_by(joint)
        return self._moved_err.get(joint)

    def speed_bound(self, d: DofRange, occ_ids, sweep_lo=None, sweep_hi=None) -> float:
        """Most a point of these parts can move per unit of the dof (mm per deg or mm per mm),
        from their boxes over the swept range (so nested motion is covered)."""
        if d.kind == "slide":
            return 1.0
        if sweep_lo is None:
            ids, lo, hi = self.boxes()
            idx = [ids.index(o) for o in occ_ids if o in ids]
            sweep_lo, sweep_hi = lo[idx].min(axis=0), hi[idx].max(axis=0)
        corners = np.array([[x, y, z] for x in (sweep_lo[0], sweep_hi[0]) for y in (sweep_lo[1], sweep_hi[1]) for z in (sweep_lo[2], sweep_hi[2])])
        rel = corners - d.origin
        radial = rel - np.outer(rel @ d.axis, d.axis)
        r = float(np.linalg.norm(radial, axis=1).max())
        return max(r, 1e-6) * math.pi / 180.0

    def symmetric(self, occ_id: str, d: DofRange) -> bool:
        """True if turning this part about the dof's axis does not change it (every face is a plane
        square to the axis or a surface of revolution on the axis), so its clearances are those
        of the saved pose."""
        key = (occ_id, d.label)
        if key in self._sym:
            return self._sym[key]
        if d.kind != "rotate":
            self._sym[key] = False
            return False
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.GeomAbs import (
            GeomAbs_Cone,
            GeomAbs_Cylinder,
            GeomAbs_Plane,
            GeomAbs_Sphere,
            GeomAbs_Torus,
        )

        from jig.audit import geom

        s = self.shape(occ_id)
        faces = geom.faces(s)
        ok = bool(faces)  # a shape with no faces says nothing about itself: sweep it
        ax, org = d.axis, d.origin

        def on_axis(p, dirn=None) -> bool:
            rel = p - org
            if np.linalg.norm(rel - (rel @ ax) * ax) > 1e-4:
                return False
            return dirn is None or abs(abs(float(dirn @ ax)) - 1) < 1e-7

        for f in faces:
            ad = BRepAdaptor_Surface(f)
            t = ad.GetType()
            if t == GeomAbs_Plane:
                n = ad.Plane().Axis().Direction()
                if abs(abs(n.X() * ax[0] + n.Y() * ax[1] + n.Z() * ax[2]) - 1) > 1e-7:
                    ok = False
            elif t in (GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Torus):
                surf = {GeomAbs_Cylinder: ad.Cylinder, GeomAbs_Cone: ad.Cone, GeomAbs_Torus: ad.Torus}[t]()
                a = surf.Axis()
                p = a.Location()
                dd = a.Direction()
                if not on_axis(np.array([p.X(), p.Y(), p.Z()]), np.array([dd.X(), dd.Y(), dd.Z()])) or t == GeomAbs_Cylinder and not _full_turn(ad):
                    ok = False
            elif t == GeomAbs_Sphere:
                c = ad.Sphere().Location()
                if not on_axis(np.array([c.X(), c.Y(), c.Z()])):
                    ok = False
            else:
                ok = False
            if not ok:
                break
        self._sym[key] = ok
        return ok

    # ------------------------------------------------------------ saved-pose contacts

    def pairs(self) -> dict[tuple[str, str], PairInfo]:
        """Every pair of parts (robot and field) within the contact tolerance in the saved pose,
        with exact distance, overlap volume and a classification. Computed once.

        Pairs whose boxes come near are checked by jig.audit.contact (mesh proximity first, then
        exact distance on the faces that come near, then the shared volume of parts at zero
        distance). Pairs of the same two components in the same relative placement (the same screw
        in the same kind of hole) are checked once. A pair whose exact check runs past
        Options.exact_cap_s is kept as a possible contact with `unmeasured` set, never as clear."""
        if self._pairs is None:
            t0 = time.perf_counter()
            from jig.audit import contact, parallel

            cands = []
            ids, lo, hi = self.boxes()
            from jig.snapshot.bvh import BVH

            tree = BVH(lo, hi)
            for i, j in tree.pairs(self.opt.contact_tol_mm):
                a, b = ids[i], ids[j]
                if a in self.field_ids and b in self.field_ids:
                    continue
                a, b = (a, b) if a < b else (b, a)
                cands.append((a, b))
            cands.sort()
            self.checked_pair_candidates = len(cands)
            groups: dict[tuple, list] = {}
            for a, b in cands:
                Pa, Pb = self.placement(a), self.placement(b)
                rel = np.linalg.inv(Pa) @ Pb
                key = (self.occ[a].component, self.occ[b].component, tuple(np.round(rel[:3, :3], 6).ravel()), tuple(np.round(rel[:3, 3], 4)))
                groups.setdefault(key, []).append((a, b))
            reps = [g[0] for g in groups.values()]
            cap = self.opt.exact_cap_s
            found = dict(zip(reps, parallel.run_capped(self, "jig.audit.contact.contact_task", reps, cap, progress=_log_progress("contacts"))))
            zero = [p for p in reps if isinstance(found[p], dict) and found[p].get("distance_mm", 1.0) <= contact.TOUCH_MM and found[p].get("inside") is None]
            over, asked = self._overlaps(zero, found)
            stats = {"candidates": len(cands), "distinct": len(reps), "apart": 0, "touching": 0, "exact_face_pairs": 0,
                     "open_meshes": {c: n for r in found.values() if isinstance(r, dict) for c, n in r.get("open_meshes", {}).items()},
                     "overlap_booleans": len(zero), **asked, "timed_out_contact": 0, "timed_out_overlap": 0, "cap_s": cap,
                     "contact_cpu_s": round(sum(r.get("cpu_s", 0.0) for r in found.values() if isinstance(r, dict)), 1),
                     "overlap_cpu_s": round(sum(r.get("cpu_s", 0.0) for r in over.values() if isinstance(r, dict)), 1)}
            self._pairs = {}
            for g in groups.values():
                rep = g[0]
                r = found[rep]
                if isinstance(r, dict):
                    stats["exact_face_pairs"] += r.get("exact_face_pairs", 0)
                for a, b in g:
                    info = self._pair_info(a, b, rep, r, over.get(rep), stats)
                    if info is None:
                        continue
                    if info.unmeasured is None:
                        classify(self, info)
                    else:
                        info.kind = "unmeasured"
                    self._pairs[(a, b)] = info
            self.pair_stats = stats
            self.timed("pairs_s", t0)
        return self._pairs

    def _overlaps(self, zero: list, found: dict) -> tuple[dict, dict]:
        """What the parts of each pair at distance 0 share: (pair -> overlap_task's result, or why there is none,
        counts). Every pair is asked by the same rule. Two parts with many faces get a quarter of the time
        limit for it at first, and most need less. For those that run past it the meshes and a small move are asked, and then
        the rule again with the whole time limit, so that the answer does not hang on how fast the computer is. What the
        meshes and the move know stays only when that runs out too. (An overlap that the meshes show for certain and that is
        only listed, a thread or a press fit, is not asked again.)"""
        from collections import defaultdict

        from jig.audit import parallel, shared

        cap = self.opt.exact_cap_s

        def run(fn: str, pairs: list, limit, what: str) -> dict:
            return dict(zip(pairs, parallel.run_capped(self, f"jig.audit.contact.{fn}", pairs, limit, progress=_log_progress(what))))

        many = {p for p in zero if shared.heavy(self, *p)} if cap is not None and parallel.can_fork(self) else set()
        over = run("overlap_task", [p for p in zero if p not in many], cap, "overlaps")
        over |= run("overlap_task", [p for p in zero if p in many], None if cap is None else cap / 4, "overlaps of parts with many faces")
        late = [p for p in zero if p in many and type(over[p]) in (parallel.TimedOut, parallel.OverMemory)]
        meshes = run("mesh_overlap_task", late, cap, "overlaps by the meshes")
        again = []
        for p, r in meshes.items():
            if isinstance(r, dict):
                over[p] = r
                if r["overlap_mm3"] > 0:  # not for NaN
                    info = self._pair_info(*p, p, found[p], r, defaultdict(int))
                    classify(self, info)
                    if info.kind in INTENDED_OVERLAP:
                        continue
            again.append(p)
        for p, r in run("overlap_task", again, cap, "overlaps, with the whole time").items():
            if isinstance(r, dict) and not math.isnan(r["overlap_mm3"]) or not isinstance(over[p], dict):
                over[p] = r
        return over, {"many_faces": len(many), "past_a_quarter_of_the_time": len(late), "asked_again": len(again)}

    def _pair_info(self, a: str, b: str, rep: tuple, r, ov, stats: dict) -> PairInfo | None:
        """PairInfo of (a, b) from the result for its group's first pair `rep` (moved into place)."""
        from jig.audit import contact, parallel

        if isinstance(r, parallel.TimedOut):
            if (a, b) == rep:
                stats["timed_out_contact"] += 1
            pa = (self.boxes_of(a)[0] + self.boxes_of(a)[1]) / 2
            return PairInfo(a, b, 0.0, pa, pa, 0.0, unmeasured="contact", detail={"seconds": round(r.seconds, 1), "why": r.why})
        if isinstance(r, parallel.NotRun):  # the deadline: never "apart"
            if (a, b) == rep:
                stats["not_run_contact"] = stats.get("not_run_contact", 0) + 1
            pa = (self.boxes_of(a)[0] + self.boxes_of(a)[1]) / 2
            return PairInfo(a, b, 0.0, pa, pa, 0.0, unmeasured="contact", detail={"not_run": True})
        if r.get("apart"):
            stats["apart"] += (a, b) == rep
            return None
        if "not_measured" in r:  # the kernel could not measure the faces that decide it: never "apart"
            pa = (self.boxes_of(a)[0] + self.boxes_of(a)[1]) / 2
            return PairInfo(a, b, 0.0, pa, pa, 0.0, unmeasured="contact", detail={"seconds": 0.0, "failed": True, "why": r["not_measured"]})
        move = self.placement(a) @ np.linalg.inv(self.placement(rep[0]))

        def moved(p):
            return (move[:3, :3] @ np.asarray(p, dtype=np.float64)) + move[:3, 3]

        info = PairInfo(a, b, r["distance_mm"], moved(r["point_a"]), moved(r["point_b"]), 0.0)
        if (a, b) == rep:
            stats["touching"] += 1
        if r.get("inside") is not None:  # the whole part is inside; when only some of its solids are, the boolean measures them
            inner = a if r["inside"] == rep[0] else b
            info.overlap_mm3 = self.part_volume(inner)
            info.overlap = self.shape(inner)
            info.detail = {"inside": inner}
        elif r["distance_mm"] <= contact.TOUCH_MM:
            if isinstance(ov, parallel.TimedOut):
                if (a, b) == rep:
                    stats["timed_out_overlap"] += 1
                info.unmeasured = "overlap"
                info.detail = {"seconds": round(ov.seconds, 1), "why": ov.why}
            elif isinstance(ov, parallel.NotRun):
                if (a, b) == rep:
                    stats["not_run_overlap"] = stats.get("not_run_overlap", 0) + 1
                info.unmeasured = "overlap"
                info.detail = {"not_run": True}
            elif ov is not None and math.isnan(ov["overlap_mm3"]):  # neither the kernel nor the meshes can tell
                info.unmeasured = "overlap"
                info.detail = {"seconds": 0.0, "failed": True, "why": ov.get("why") or "the kernel could not compute it",
                               **({"below_mm": ov["below_mm"]} if ov.get("below_mm") is not None else {})}  # at most this deep, if they overlap
            elif ov is not None:
                info.overlap_mm3 = ov["overlap_mm3"]
                info.approximate = bool(ov.get("approximate")) and info.overlapping
                info.overlap_below_mm = ov.get("below_mm")
                if ov.get("way") is not None:  # they may still share a few thousandths: swept as drawn flush (for_pair)
                    self.opt.drawn_in.setdefault((a, b), (a, (move[:3, :3] @ np.asarray(ov["way"], dtype=np.float64)).tolist()))
                if ov.get("overlap_points") is not None:
                    info.overlap_points = np.asarray(ov["overlap_points"], dtype=np.float64) @ move[:3, :3].T + move[:3, 3]
        if not (info.touching or info.overlapping or info.unmeasured):
            return None
        return info

    def boxes_of(self, occ_id: str) -> tuple[np.ndarray, np.ndarray]:
        ids, lo, hi = self.boxes()
        if getattr(self, "_box_index", None) is None:
            self._box_index = {o: i for i, o in enumerate(ids)}
        i = self._box_index[occ_id]
        return lo[i], hi[i]

    def contacts_of(self, occ_id: str, *, measured: bool = False) -> list[str]:
        """Parts touching this one; those whose contact was not measured count, unless measured=True."""
        out = []
        for (a, b), p in self.pairs().items():
            if measured and p.unmeasured:
                continue
            if a == occ_id:
                out.append(b)
            elif b == occ_id:
                out.append(a)
        return out

    def pair(self, a: str, b: str) -> PairInfo | None:
        return self.pairs().get((a, b) if a < b else (b, a))

    def overlap_of(self, info: PairInfo):
        """What the pair shares (jig.audit.shared.Overlap). Only the last one is kept: a robot has hundreds."""
        if self._last_overlap[0] is not info:
            from jig.audit import shared

            self._last_overlap = (info, shared.overlap(self, info.a, info.b))
        return self._last_overlap[1]

    def overlap_points(self, info: PairInfo) -> np.ndarray:
        """Points over the surface of what the pair shares: from the worker that measured it, or now."""
        if info.overlap_points is not None:
            return info.overlap_points
        if info.overlap is not None:  # one part wholly inside the other
            from jig.audit import geom

            return geom.mesh_points(info.overlap, 0.05)
        return self.overlap_of(info).points()


def _log_progress(what: str):
    """A progress callback that logs (logger jig.audit) about every 5 % of the tasks."""
    import logging

    log = logging.getLogger("jig.audit")
    t0 = time.perf_counter()
    last = [-1]

    def cb(done: int, total: int) -> None:
        step = max(1, total // 20)
        if done // step != last[0] or done == total:
            last[0] = done // step
            log.info("%s: %d of %d in %.0f s", what, done, total, time.perf_counter() - t0)

    return cb


def _full_turn(ad) -> bool:
    return ad.LastUParameter() - ad.FirstUParameter() >= 2 * math.pi - 1e-6


# ---------------------------------------------------------------- classification


def best_fit(ctx: Ctx, a: str, b: str, pa=None, pb=None) -> dict | None:
    """The round face of one part sitting in a round face of the other (a shaft in a bore):
    parallel axes, sharing axial length, radii within a small margin. Closest axes win."""
    ra = ctx.rounds(a, pa)
    rb = ctx.rounds(b, pb)
    best = None
    for inner_part, rin, outer_part, rout in ((a, ra, b, rb), (b, rb, a, ra)):
        for s in rin:
            if not s.convex:
                continue
            for h in rout:
                if h.convex or not s.parallel(h):
                    continue
                if s.axial_overlap(h) <= 1e-6:
                    continue
                dr = s.radius_mm - h.radius_mm
                if abs(dr) > max(0.6, 0.12 * h.radius_mm):
                    continue
                e = s.offset_to(h)
                if e > h.radius_mm:
                    continue
                cand = {
                    "shaft": inner_part,
                    "bore": outer_part,
                    "shaft_round": s,
                    "bore_round": h,
                    "offset_mm": e,
                    "interference_mm": dr,
                    "shaft_diameter_mm": 2 * s.radius_mm,
                    "bore_diameter_mm": 2 * h.radius_mm,
                    "length_mm": s.axial_overlap(h),
                }
                key = (e, abs(dr))
                if best is None or key < best[0]:
                    best = (key, cand)
    return best[1] if best else None


def _overlap_in_fit(ctx: Ctx, info: PairInfo, fit: dict) -> bool:
    """Does the overlap lie in the ring between the shaft and the bore?"""

    pts = ctx.overlap_points(info)
    if not len(pts):
        return False
    s = fit["shaft_round"]
    rel = pts - s.origin
    radial = np.linalg.norm(rel - np.outer(rel @ s.axis, s.axis), axis=1)
    return bool(radial.max() <= s.radius_mm + 0.06)


def _crests_in_bore(ctx: Ctx, info: PairInfo, fit: dict) -> bool:
    """A modelled thread in a plain hole: does the overlap lie in a thin ring just outside the bore
    wall (no deeper than a thread, a quarter of the bore radius), within the bore's length? The
    crests are helical, so no cylinder of the shaft describes them."""

    pts = ctx.overlap_points(info)
    if not len(pts):
        return False
    r = fit["bore_round"]
    rel = np.asarray(pts) - r.origin
    t = rel @ r.axis
    radial = np.linalg.norm(rel - np.outer(t, r.axis), axis=1)
    depth = max(0.25 * r.radius_mm, PRESS_FIT_MAX_MM)
    return bool(radial.min() >= r.radius_mm - 0.06 and radial.max() <= r.radius_mm + depth
                and t.min() >= min(r.t0, r.t1) - 0.06 and t.max() <= max(r.t0, r.t1) + 0.06)


def classify(ctx: Ctx, info: PairInfo) -> None:
    """Name the relation of two touching or overlapping parts in the saved pose.

    Touching: shaft_in_bore, screw_in_hole, belt_on_pulley, on_floor, contact.
    Overlapping and intended: press_fit (coaxial, radial interference up to 0.1 mm),
    thread (a fastener coaxial in a hole, interference within thread depth, or a modelled thread's
    crests in a plain hole).
    Overlapping and not intended: misaligned_fit (a shaft in a bore of its size but off its axis),
    duplicate (the same part twice in one place), clash."""
    a, b = info.a, info.b
    ka, kb = ctx.kind.get(a), ctx.kind.get(b)
    fit = best_fit(ctx, a, b)
    if not info.overlapping:
        if fit and fit["offset_mm"] <= CONCENTRIC_TOL_MM and abs(fit["interference_mm"]) <= CONTACT_TOL_MM:
            info.kind = "screw_in_hole" if (ctx.is_fastener(a) or ctx.is_fastener(b)) else "shaft_in_bore"
        elif "belt" in (ka, kb) or "chain" in (ka, kb):
            info.kind = "belt_on_pulley" if ({ka, kb} & {"pulley", "sprocket", "gear"}) else "belt_contact"
        elif a in ctx.field_ids or b in ctx.field_ids:
            info.kind = "on_floor"
        else:
            info.kind = "contact"
        if fit:
            info.detail = {k: fit[k] for k in ("shaft", "bore", "offset_mm", "interference_mm", "shaft_diameter_mm", "bore_diameter_mm")}
        return
    ca, cb = ctx.occ[a].component, ctx.occ[b].component
    if ca == cb and np.allclose(ctx.placement(a), ctx.placement(b), atol=1e-6):
        info.kind = "duplicate"
        return
    va, vb = ctx.part_volume(a), ctx.part_volume(b)
    if abs(va - vb) <= 1e-3 * max(va, vb) and info.overlap_mm3 >= 0.999 * min(va, vb):
        info.kind = "duplicate"  # two different components with the same solid in the same place
        return
    if fit and _overlap_in_fit(ctx, info, fit):
        info.detail = {k: fit[k] for k in ("shaft", "bore", "offset_mm", "interference_mm", "shaft_diameter_mm", "bore_diameter_mm", "length_mm")}
        info.detail["axis"] = np.asarray(fit["shaft_round"].axis).tolist()
        e, dr = fit["offset_mm"], fit["interference_mm"]
        fastener = ctx.is_fastener(fit["shaft"]) or ctx.is_fastener(fit["bore"])
        if e <= CONCENTRIC_TOL_MM:
            if fastener and dr <= max(0.25 * fit["shaft_round"].radius_mm, PRESS_FIT_MAX_MM):
                info.kind = "thread"
                return
            if dr <= PRESS_FIT_MAX_MM:
                info.kind = "press_fit"
                return
            info.kind = "clash"
            return
        if abs(dr) <= PRESS_FIT_MAX_MM:
            info.kind = "misaligned_fit"
            return
    if (fit and fit["offset_mm"] <= CONCENTRIC_TOL_MM and fit["interference_mm"] <= PRESS_FIT_MAX_MM
            and (ctx.is_fastener(fit["shaft"]) or ctx.is_fastener(fit["bore"])) and _crests_in_bore(ctx, info, fit)):
        info.detail = {k: fit[k] for k in ("shaft", "bore", "offset_mm", "interference_mm", "shaft_diameter_mm", "bore_diameter_mm", "length_mm")}
        info.detail["axis"] = np.asarray(fit["shaft_round"].axis).tolist()
        info.kind = "thread"  # a modelled thread cut into a plain (tap-drill) hole
        return
    info.kind = "clash"
