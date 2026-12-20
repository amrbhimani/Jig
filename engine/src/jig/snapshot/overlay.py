"""A snapshot plus new parts, so the audit can run on a robot that includes them.

``Overlay(snap, [NewPart(...), ...])`` is a ``Snapshot`` (same attributes and methods). Each new
part is one extra component and one extra occurrence with its exact shape and a saved-pose
placement (part frame -> robot frame, mm). A part with ``attach_to`` gets a rigid joint to that
existing occurrence, so it moves with that occurrence's joints; a part without it is fixed to
the robot frame (grounded). The base snapshot is not changed: its meshes stay memory-mapped and
its exact-shape cache is shared.

New occurrences carry the tag "new"; their ids are ``"<name>:1"`` like any occurrence and are
listed in ``overlay.new_occurrences`` (part id -> occurrence id).
"""

from __future__ import annotations

import copy
import weakref
from dataclasses import dataclass
from typing import Any

import numpy as np

from jig.core import JigError
from jig.snapshot import transforms as tf
from jig.snapshot.kinematics import KinematicGraph
from jig.snapshot.loader import ShapeCache, Snapshot
from jig.snapshot.models import (
    Body,
    Component,
    Geometry,
    Joint,
    MeshRef,
    Motion,
    Occurrence,
    Structure,
)

NEW_TAG = "new"


@dataclass
class NewPart:
    """A new part to add. shape: a build123d shape (or a .brep/.step path) in its part frame."""

    id: str  # lowercase slug, unique among the new parts
    name: str
    shape: Any
    placement: Any  # 4x4 (array or 16 floats, row-major): part frame -> robot frame, saved pose
    attach_to: str | None = None  # existing occurrence id; None = fixed to the robot frame
    material: str | None = None
    density_g_per_cm3: float | None = None
    mesh_tolerance_mm: float = 0.2
    mesh_angular_tolerance_deg: float = 10.0


def _as_shape(src):
    if hasattr(src, "wrapped"):
        return src
    from jig.measure import load_shape

    return load_shape(src)


REMOVED_TAG = "removed"


class Overlay(Snapshot):
    """A loaded snapshot with new parts added. Construct from a loaded ``Snapshot``.

    removed: {occurrence id: reason} for robot parts that will not be there with the new parts
    (taken off, or replaced by one). They and their children keep their place in the snapshot
    but carry the tag ``removed``, which the audit leaves out by default."""

    def __init__(self, base: Snapshot, parts: list[NewPart], removed: dict[str, str] | None = None) -> None:
        self.__dict__.update(copy.copy(base.__dict__))
        self.base = base
        from jig.snapshot.loader import _OPEN, _key

        _OPEN.setdefault(_key(self.root), weakref.WeakSet()).add(self)  # it holds the base's mapped meshes too
        self._new: dict[str, dict] = {}  # component id -> {shape, vertices, triangles}
        self.new_occurrences: dict[str, str] = {}
        comps = list(base.structure.components)
        occs = list(base.structure.occurrences)
        joints = list(base.motion.joints)
        comp_ids = {c.id for c in comps}
        occ_ids = {o.id for o in occs}
        joint_names = {j.name for j in joints}
        seen: set[str] = set()
        for p in parts:
            if p.id in seen:
                raise JigError("duplicate_new_part", f"new part id {p.id!r} is used twice", part=p.id,
                               fix="give each new part its own id")
            seen.add(p.id)
            cid = f"new-{p.id}"
            if cid in comp_ids:
                raise JigError("duplicate_new_part", f"component id {cid!r} already exists in the snapshot", part=p.id,
                               fix="give the new part an id that is not already a component of the snapshot")
            if p.attach_to is not None and p.attach_to not in base.occurrences:
                raise JigError("unknown_occurrence", f"new part {p.id!r} is attached to {p.attach_to!r}, which is not in the snapshot",
                               occurrence=p.attach_to, part=p.id,
                               fix="attach it to an occurrence id from the snapshot (`jig snapshot info` lists them), or leave attach_to out to fix it to the robot frame")
            m = np.asarray(p.placement, dtype=float).reshape(4, 4)
            if not tf.is_rigid(m):
                raise JigError("bad_placement", f"placement of new part {p.id!r} is not a rigid transform", part=p.id,
                               fix="make the placement a rotation and a translation only (no scale or shear), row-major 4x4, mm")
            shape = _as_shape(p.shape)
            verts, tris = self._tessellate(shape, p.mesh_tolerance_mm, p.mesh_angular_tolerance_deg)
            if not len(tris):
                raise JigError("no_geometry", f"new part {p.id!r} has no solid to place", part=p.id,
                               fix="build the part first and pass its solid (`jig build` reports its volume)")
            lo, hi = verts.min(axis=0), verts.max(axis=0)
            mesh_ref = MeshRef(vertex_start=0, vertex_count=len(verts), triangle_start=0, triangle_count=len(tris),
                               bbox_min_mm=tuple(map(float, lo)), bbox_max_mm=tuple(map(float, hi)))
            from jig.snapshot import geometry as geo
            from jig.snapshot.models import BOX_MARGIN_MM

            blo, bhi = geo.bbox(shape.wrapped)
            body = Body(name="Body1", material=p.material, density_g_per_cm3=p.density_g_per_cm3)
            geom = Geometry(mesh=mesh_ref, box_min_mm=tuple(x - BOX_MARGIN_MM for x in blo), box_max_mm=tuple(x + BOX_MARGIN_MM for x in bhi))
            comps.append(Component(id=cid, name=p.name, bodies=[body], geometry=geom,
                                   description="new part added by the pipeline overlay"))
            n = 1
            oid = f"{p.name}:{n}"
            while oid in occ_ids:
                n += 1
                oid = f"{p.name}:{n}"
            occ_ids.add(oid)
            occs.append(Occurrence(id=oid, name=oid, component=cid, parent=None, placement=tf.to_flat(m),
                                   grounded=p.attach_to is None, tags=[NEW_TAG]))
            if p.attach_to is not None:
                jn = f"New part {p.name} to {base.occurrences[p.attach_to].name}"
                while jn in joint_names:
                    jn += "'"
                joint_names.add(jn)
                joints.append(Joint(name=jn, type="rigid", occurrence_one=oid, occurrence_two=p.attach_to))
            self._new[cid] = {"shape": shape, "vertices": verts, "triangles": tris, "part": p}
            self.new_occurrences[p.id] = oid
        self.removed: dict[str, str] = {}
        for rid, why in (removed or {}).items():
            if rid not in base.occurrences:
                raise JigError("unknown_occurrence", f"{rid!r} is marked removed, but it is not in the snapshot", occurrence=rid,
                               fix="use an occurrence id from the snapshot (`jig snapshot info` lists them); it may have been renamed since")
            self.removed[rid] = why
        if self.removed:
            gone = set(self.removed)
            changed = True
            while changed:  # children go with their parent
                changed = False
                for o in occs:
                    if o.parent in gone and o.id not in gone:
                        gone.add(o.id)
                        self.removed.setdefault(o.id, f"inside {o.parent!r}, which is removed")
                        changed = True
            occs = [o.model_copy(update={"tags": [*o.tags, REMOVED_TAG]}) if o.id in gone and REMOVED_TAG not in o.tags else o
                    for o in occs]
        self.structure = Structure(components=comps, occurrences=occs)
        self.motion = Motion(joints=joints, rigid_groups=base.motion.rigid_groups, links=base.motion.links)
        self.components = {c.id: c for c in comps}
        self.occurrences = {o.id: o for o in occs}
        self.joints = {j.name: j for j in self.motion.joints}
        self._order = [o.id for o in occs]
        self._index = {oid: i for i, oid in enumerate(self._order)}
        self._saved = list(base._saved) + [tf.to_matrix(o.placement) for o in occs[len(base._saved):]]
        self.graph = KinematicGraph(occs, self.motion.joints, self.motion.rigid_groups)
        new_idx = [i for i, o in enumerate(occs) if o.component in self._new]
        self._geom_idx = np.concatenate([base._geom_idx, np.array(new_idx, dtype=np.int64)])
        nlo = np.array([self.components[occs[i].component].geometry.box_min_mm for i in new_idx], dtype=float).reshape(-1, 3)
        nhi = np.array([self.components[occs[i].component].geometry.box_max_mm for i in new_idx], dtype=float).reshape(-1, 3)
        self._local_lo = np.concatenate([base._local_lo, nlo])
        self._local_hi = np.concatenate([base._local_hi, nhi])
        self._placement_cache = {}
        self._bvh_cache = {}
        self.cache = base.cache if isinstance(base.cache, ShapeCache) else ShapeCache()

    @staticmethod
    def _tessellate(shape, tol: float, ang_deg: float):
        from jig.snapshot import geometry as geo

        v, t = geo.mesh(shape.wrapped, tol, ang_deg)
        return np.asarray(v, dtype=np.float32), np.asarray(t, dtype=np.int64)

    # ------------------------------------------------------------ geometry of new parts

    def is_new(self, occurrence_id: str) -> bool:
        return self.occurrences[occurrence_id].component in self._new if occurrence_id in self.occurrences else False

    def local_mesh(self, component_id: str):
        n = self._new.get(component_id)
        if n is not None:
            return n["vertices"], n["triangles"]
        return super().local_mesh(component_id)

    def local_shape(self, component_id: str):
        n = self._new.get(component_id)
        if n is not None:
            return n["shape"].wrapped
        return super().local_shape(component_id)

    def memory_info(self) -> dict:
        out = self.base.memory_info()
        out["new_parts"] = len(self._new)
        out["new_mesh_vertices"] = int(sum(len(n["vertices"]) for n in self._new.values()))
        return out


def overlay(snap: Snapshot, parts: list[NewPart], removed: dict[str, str] | None = None) -> Overlay:
    """Snapshot plus new parts, less removed ones (see ``Overlay``)."""
    return Overlay(snap, parts, removed)


__all__ = ["NEW_TAG", "REMOVED_TAG", "NewPart", "Overlay", "overlay"]
