"""Lazy snapshot loader.

``load(path)`` reads the small JSON files and memory-maps the coarse meshes; nothing else.
Exact shapes are read from the BREP cache (or the STEP file) only when asked for, and kept in a
bounded least-recently-used cache. The OpenCascade kernel is imported on the first exact-shape
request, so loading and mesh/kinematics work stay fast.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from jig.core import JigError
from jig.snapshot import store
from jig.snapshot import transforms as tf
from jig.snapshot.bvh import BVH
from jig.snapshot.kinematics import KinematicGraph, PoseValues
from jig.snapshot.models import Component, Joint, Manifest, Motion, Notes, Occurrence, Structure

DEFAULT_CACHE_SHAPES = 256
DEFAULT_CACHE_BYTES = 512 * 1024 * 1024  # counted as bytes of the geometry files read


@dataclass(frozen=True)
class Placed:
    """An occurrence with its placement for one pose."""

    id: str
    name: str
    component: Component
    placement: np.ndarray  # 4x4, part frame -> robot frame
    hidden: bool
    tags: tuple[str, ...]

    @property
    def has_geometry(self) -> bool:
        return self.component.geometry is not None and self.component.geometry.mesh is not None


class ShapeCache:
    """Least-recently-used cache of exact shapes in their part frame, keyed by component id."""

    def __init__(self, max_shapes: int = DEFAULT_CACHE_SHAPES, max_bytes: int = DEFAULT_CACHE_BYTES) -> None:
        self.max_shapes = max_shapes
        self.max_bytes = max_bytes
        self._items: OrderedDict[str, tuple[object, int]] = OrderedDict()
        self.bytes = 0
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def get(self, key: str):
        item = self._items.get(key)
        if item is None:
            self.misses += 1
            return None
        self._items.move_to_end(key)
        self.hits += 1
        return item[0]

    def put(self, key: str, shape, size: int) -> None:
        if key in self._items:
            return
        self._items[key] = (shape, size)
        self.bytes += size
        while len(self._items) > 1 and (len(self._items) > self.max_shapes or self.bytes > self.max_bytes):
            _, (_, s) = self._items.popitem(last=False)
            self.bytes -= s
            self.evictions += 1

    def clear(self) -> None:
        self._items.clear()
        self.bytes = 0

    def info(self) -> dict:
        return {
            "shapes": len(self._items),
            "file_bytes": self.bytes,
            "max_shapes": self.max_shapes,
            "max_bytes": self.max_bytes,
            "hits": self.hits,
            "misses": self.misses,
            "evictions": self.evictions,
        }


def _pose_key(pose: PoseValues | None) -> tuple:
    if not pose:
        return ()
    items = []
    for k in sorted(pose):
        v = pose[k]
        if isinstance(v, dict):
            items.append((k, tuple(sorted((a, float(b)) for a, b in v.items()))))
        else:
            items.append((k, float(v)))
    return tuple(items)


class Snapshot:
    """A loaded snapshot. Public methods take an optional ``pose`` ({joint name: value})."""

    def __init__(
        self,
        root: Path,
        *,
        cache_shapes: int = DEFAULT_CACHE_SHAPES,
        cache_bytes: int = DEFAULT_CACHE_BYTES,
        exact_source: str = "brep",
    ) -> None:
        self.root = Path(root)
        self.manifest: Manifest = store.read_manifest(self.root)
        if self.manifest.stage != "ready":
            raise JigError("snapshot_not_prepared", "snapshot is raw; run `jig snapshot prepare` first", path=str(self.root))
        self.structure: Structure = store.read_structure(self.root)
        self.motion: Motion = store.read_motion(self.root)
        self.notes: Notes = store.read_notes(self.root)
        self.components: dict[str, Component] = {c.id: c for c in self.structure.components}
        self.occurrences: dict[str, Occurrence] = {o.id: o for o in self.structure.occurrences}
        self.joints: dict[str, Joint] = {j.name: j for j in self.motion.joints}
        self._order = [o.id for o in self.structure.occurrences]
        self._index = {oid: i for i, oid in enumerate(self._order)}
        self._saved = [tf.to_matrix(o.placement) for o in self.structure.occurrences]
        vpath = self.root / store.MESH_VERTICES
        tpath = self.root / store.MESH_TRIANGLES
        if not vpath.is_file() or not tpath.is_file():
            raise JigError("snapshot_file_missing", "coarse meshes are missing", path=str(vpath.parent))
        self._vertices = np.load(vpath, mmap_mode="r")
        self._triangles = np.load(tpath, mmap_mode="r")
        self.graph = KinematicGraph(self.structure.occurrences, self.motion.joints, self.motion.rigid_groups)
        self.cache = ShapeCache(cache_shapes, cache_bytes)
        if exact_source not in ("brep", "step"):
            raise JigError("bad_option", "exact_source must be 'brep' or 'step'", exact_source=exact_source)
        self.exact_source = exact_source
        self._geom_idx = np.array(
            [i for i, o in enumerate(self.structure.occurrences) if self._mesh_ref(o.component) is not None], dtype=np.int64
        )
        lo = np.array([self._mesh_ref(self._comp_of(i).id).bbox_min_mm for i in self._geom_idx], dtype=np.float64).reshape(-1, 3)
        hi = np.array([self._mesh_ref(self._comp_of(i).id).bbox_max_mm for i in self._geom_idx], dtype=np.float64).reshape(-1, 3)
        self._local_lo, self._local_hi = lo, hi
        self._placement_cache: dict[tuple, list[np.ndarray]] = {}
        self._bvh_cache: dict[tuple, BVH] = {}

    # ------------------------------------------------------------ basics

    def _comp_of(self, i: int) -> Component:
        return self.components[self.structure.occurrences[i].component]

    def _mesh_ref(self, component_id: str):
        g = self.components[component_id].geometry
        return g.mesh if g is not None else None

    def _occ_index(self, occurrence_id: str) -> int:
        try:
            return self._index[occurrence_id]
        except KeyError:
            raise JigError("unknown_occurrence", f"no occurrence {occurrence_id!r}", occurrence=occurrence_id) from None

    def find(self, text: str) -> list[str]:
        """Occurrence ids whose id or name contains text (case-insensitive)."""
        t = text.lower()
        return [o.id for o in self.structure.occurrences if t in o.id.lower() or t in o.name.lower()]

    # ------------------------------------------------------------ placements

    def placements(self, pose: PoseValues | None = None) -> list[np.ndarray]:
        """Placements of all occurrences, in saved order, for a pose (cached per pose)."""
        key = _pose_key(pose)
        if key not in self._placement_cache:
            if len(self._placement_cache) > 64:
                self._placement_cache.clear()
                self._bvh_cache.clear()
            self._placement_cache[key] = self.graph.placements(self._saved, pose)
        return self._placement_cache[key]

    def placement(self, occurrence_id: str, pose: PoseValues | None = None) -> np.ndarray:
        return self.placements(pose)[self._occ_index(occurrence_id)]

    def iter_occurrences(
        self,
        pose: PoseValues | None = None,
        *,
        geometry_only: bool = False,
        include_hidden: bool = True,
        exclude_tags: tuple[str, ...] = (),
    ) -> Iterator[Placed]:
        """Occurrences with placements for a pose. Hidden occurrences are included by default."""
        pl = self.placements(pose)
        for i, o in enumerate(self.structure.occurrences):
            comp = self.components[o.component]
            if geometry_only and (comp.geometry is None or comp.geometry.mesh is None):
                continue
            if not include_hidden and o.hidden:
                continue
            if exclude_tags and set(o.tags) & set(exclude_tags):
                continue
            yield Placed(o.id, o.name, comp, pl[i], o.hidden, tuple(o.tags))

    def moved_by(self, joint: str) -> list[str]:
        """Occurrences that move when this joint moves."""
        return self.graph.moved_by(joint)

    def move_joint(self, joint: str, value: float | dict, pose: PoseValues | None = None) -> dict[str, np.ndarray]:
        """Set one joint (on top of an optional base pose); return new placements of what moved."""
        base = dict(pose or {})
        new = dict(base)
        new[joint] = value
        before = self.placements(base)
        after = self.placements(new)
        return {
            self._order[i]: after[i]
            for i in range(len(self._order))
            if not np.allclose(before[i], after[i], atol=1e-9)
        }

    # ------------------------------------------------------------ meshes

    def local_mesh(self, component_id: str) -> tuple[np.ndarray, np.ndarray]:
        """Coarse mesh of a component in its part frame: (N, 3) float32 view, (M, 3) local indices."""
        ref = self._mesh_ref(component_id)
        if ref is None:
            raise JigError("no_geometry", f"component {component_id!r} has no mesh", component=component_id)
        v = self._vertices[ref.vertex_start : ref.vertex_start + ref.vertex_count]
        t = self._triangles[ref.triangle_start : ref.triangle_start + ref.triangle_count]
        return v, t

    def mesh(self, occurrence_id: str, pose: PoseValues | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Coarse mesh of an occurrence in the robot frame: float64 vertices, triangles."""
        i = self._occ_index(occurrence_id)
        v, t = self.local_mesh(self.structure.occurrences[i].component)
        return tf.apply(self.placements(pose)[i], v), np.asarray(t)

    # ------------------------------------------------------------ exact shapes

    def local_shape(self, component_id: str):
        """Exact shape (TopoDS_Shape) of a component in its part frame, from the bounded cache."""
        shape = self.cache.get(component_id)
        if shape is not None:
            return shape
        from jig.snapshot import geometry as geo

        comp = self.components.get(component_id)
        if comp is None:
            raise JigError("unknown_component", f"no component {component_id!r}", component=component_id)
        g = comp.geometry
        rel = None
        if g is not None:
            rel = g.brep if self.exact_source == "brep" and g.brep else g.step
        if rel is None:
            raise JigError("no_geometry", f"component {component_id!r} has no exact geometry", component=component_id)
        path = self.root / rel
        shape = geo.read_shape(path)
        self.cache.put(component_id, shape, path.stat().st_size)
        return shape

    def shape(self, occurrence_id: str, pose: PoseValues | None = None):
        """Exact shape of an occurrence in the robot frame, as a build123d Shape (shares geometry
        with the cached part-frame shape)."""
        from build123d import Location, Shape
        from OCP.gp import gp_Trsf

        i = self._occ_index(occurrence_id)
        local = self.local_shape(self.structure.occurrences[i].component)
        m = self.placements(pose)[i]
        t = gp_Trsf()
        t.SetValues(*[float(x) for x in m[:3].reshape(12)])
        return Shape.cast(local).moved(Location(t))

    # ------------------------------------------------------------ spatial search

    def world_boxes(self, pose: PoseValues | None = None) -> tuple[list[str], np.ndarray, np.ndarray]:
        """Ids and robot-frame boxes (conservative, from mesh bounds) of occurrences with geometry."""
        pl = self.placements(pose)
        if not len(self._geom_idx):
            return [], np.zeros((0, 3)), np.zeros((0, 3))
        mats = np.stack([pl[i] for i in self._geom_idx])  # (N, 4, 4)
        lo, hi = self._local_lo, self._local_hi
        corners = np.stack(
            [np.stack([np.where(c[0], hi[:, 0], lo[:, 0]), np.where(c[1], hi[:, 1], lo[:, 1]), np.where(c[2], hi[:, 2], lo[:, 2])], axis=1)
             for c in [(a, b, d) for a in (0, 1) for b in (0, 1) for d in (0, 1)]],
            axis=1,
        )  # (N, 8, 3)
        world = np.einsum("nij,nkj->nki", mats[:, :3, :3], corners) + mats[:, None, :3, 3]
        ids = [self._order[i] for i in self._geom_idx]
        return ids, world.min(axis=1), world.max(axis=1)

    def bvh(self, pose: PoseValues | None = None) -> tuple[list[str], BVH]:
        key = _pose_key(pose)
        if key not in self._bvh_cache:
            ids, lo, hi = self.world_boxes(pose)
            self._bvh_cache[key] = (ids, BVH(lo, hi))  # type: ignore[assignment]
        return self._bvh_cache[key]  # type: ignore[return-value]

    def near_point(self, point, distance_mm: float, pose: PoseValues | None = None) -> list[str]:
        """Occurrences whose box is within distance_mm of a point (a superset of true hits)."""
        ids, tree = self.bvh(pose)
        return [ids[i] for i in tree.query_point(point, distance_mm)]

    def near_box(self, lo, hi, distance_mm: float = 0.0, pose: PoseValues | None = None) -> list[str]:
        """Occurrences whose box is within distance_mm of the box [lo, hi]."""
        ids, tree = self.bvh(pose)
        return [ids[i] for i in tree.query_box(lo, hi, distance_mm)]

    def near_occurrence(self, occurrence_id: str, distance_mm: float, pose: PoseValues | None = None) -> list[str]:
        """Other occurrences whose box is within distance_mm of this occurrence's box."""
        ids, tree = self.bvh(pose)
        k = ids.index(occurrence_id) if occurrence_id in ids else None
        if k is None:
            raise JigError("no_geometry", f"occurrence {occurrence_id!r} has no geometry", occurrence=occurrence_id)
        return [ids[i] for i in tree.query_box(tree.lo[k], tree.hi[k], distance_mm) if i != k]

    def candidate_pairs(self, distance_mm: float = 0.0, pose: PoseValues | None = None) -> list[tuple[str, str]]:
        """Pairs of occurrences whose boxes are within distance_mm (broad phase for clash checks)."""
        ids, tree = self.bvh(pose)
        return [(ids[a], ids[b]) for a, b in tree.pairs(distance_mm)]

    # ------------------------------------------------------------ memory

    def memory_info(self) -> dict:
        return {
            "mesh_vertex_bytes": int(self._vertices.nbytes),
            "mesh_triangle_bytes": int(self._triangles.nbytes),
            "exact_cache": self.cache.info(),
        }


def load(
    path: str | Path,
    *,
    cache_shapes: int = DEFAULT_CACHE_SHAPES,
    cache_bytes: int = DEFAULT_CACHE_BYTES,
    exact_source: str = "brep",
) -> Snapshot:
    """Load a ready snapshot (JSON + memory-mapped meshes). Exact shapes load on demand."""
    return Snapshot(Path(path), cache_shapes=cache_shapes, cache_bytes=cache_bytes, exact_source=exact_source)
