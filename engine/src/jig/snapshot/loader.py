"""Lazy snapshot loader.

``load(path)`` reads the small JSON files and memory-maps the coarse meshes; nothing else.
Exact shapes are read from the BREP cache (or the STEP file) only when asked for, and kept in a
bounded least-recently-used cache. The OpenCascade kernel is imported on the first exact-shape
request, so loading and mesh/kinematics work stay fast.
"""

from __future__ import annotations

import gc
import weakref
from collections import OrderedDict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from jig.core import JigError
from jig.snapshot import store
from jig.snapshot import transforms as tf
from jig.snapshot.bvh import BVH
from jig.snapshot.kinematics import KinematicGraph, PoseValues, TreeEdge
from jig.snapshot.models import (
    Component,
    Differs,
    Joint,
    Manifest,
    Motion,
    NamedPose,
    Notes,
    Occurrence,
    Structure,
    Team,
)

DEFAULT_MESH_PAD_MM = 0.5  # for snapshots that record no mesh tolerance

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
        if self.manifest.stage == "incomplete":
            from jig.snapshot.summary import missing_geometry_fix

            raise JigError("snapshot_incomplete", "snapshot has no part geometry (prepare marked it incomplete)",
                           path=str(self.root), fix=missing_geometry_fix(self.root))
        if self.manifest.stage != "ready":
            raise JigError("snapshot_not_prepared", "snapshot is raw; run `jig snapshot prepare` first", path=str(self.root),
                           fix=f"run `jig snapshot prepare {self.root}` first")
        self.structure: Structure = store.read_structure(self.root)
        self.motion: Motion = store.read_motion(self.root)
        self.notes: Notes = store.read_notes(self.root)
        self.team: Team = store.read_team(self.root)
        if self.team.field or self.team.not_field:  # field marks from team.json, as the tag "field"
            from jig.snapshot.field import apply_tags

            self.structure = self.structure.model_copy(update={"occurrences": apply_tags(self.structure.occurrences, self.team)})
        self.components: dict[str, Component] = {c.id: c for c in self.structure.components}
        self.occurrences: dict[str, Occurrence] = {o.id: o for o in self.structure.occurrences}
        self.joints: dict[str, Joint] = {j.name: j for j in self.motion.joints}
        self._order = [o.id for o in self.structure.occurrences]
        self._index = {oid: i for i, oid in enumerate(self._order)}
        self._saved = [tf.to_matrix(o.placement) for o in self.structure.occurrences]
        vpath = self.root / store.MESH_VERTICES
        tpath = self.root / store.MESH_TRIANGLES
        if not vpath.is_file() or not tpath.is_file():
            raise JigError("snapshot_file_missing", "coarse meshes are missing", path=str(vpath.parent),
                           fix=f"run `jig snapshot prepare {self.root}` to write them")
        self._vertices = np.load(vpath, mmap_mode="r")
        self._triangles = np.load(tpath, mmap_mode="r")
        self.closed = False
        _OPEN.setdefault(_key(self.root), weakref.WeakSet()).add(self)
        self.graph = KinematicGraph(self.structure.occurrences, self.motion.joints, self.motion.rigid_groups)
        self.cache = ShapeCache(cache_shapes, cache_bytes)
        if exact_source not in ("brep", "step"):
            raise JigError("bad_option", "exact_source must be 'brep' or 'step'", exact_source=exact_source,
                           fix="pass exact_source='brep' (the cache, fast) or 'step' (the files as imported)")
        self.exact_source = exact_source
        self._geom_idx = np.array(
            [i for i, o in enumerate(self.structure.occurrences) if self._mesh_ref(o.component) is not None], dtype=np.int64
        )
        mt = self.manifest.mesh_tolerance_mm
        self.mesh_pad_mm = float(mt) if mt else DEFAULT_MESH_PAD_MM
        boxes = [self._local_box(self._comp_of(i)) for i in self._geom_idx]
        self._local_lo = np.array([b[0] for b in boxes], dtype=np.float64).reshape(-1, 3)
        self._local_hi = np.array([b[1] for b in boxes], dtype=np.float64).reshape(-1, 3)
        self.box_sources = {"exact": sum(1 for b in boxes if b[2]), "mesh_grown": sum(1 for b in boxes if not b[2])}
        self._placement_cache: dict[tuple, list[np.ndarray]] = {}
        self._bvh_cache: dict[tuple, BVH] = {}

    # ------------------------------------------------------------ basics

    def _comp_of(self, i: int) -> Component:
        return self.components[self.structure.occurrences[i].component]

    def _local_box(self, comp: Component) -> tuple[tuple, tuple, bool]:
        """Part-frame box that contains the whole part: the exact box from prepare (1.1), or for an
        older snapshot the mesh box grown by the mesh tolerance (mesh vertices lie on the surface,
        so a curved face bulges up to that much beyond its chords)."""
        g = comp.geometry
        if g.box_min_mm is not None and g.box_max_mm is not None:
            return tuple(g.box_min_mm), tuple(g.box_max_mm), True
        m = g.mesh
        p = self.mesh_pad_mm
        return tuple(x - p for x in m.bbox_min_mm), tuple(x + p for x in m.bbox_max_mm), False

    def local_box(self, component_id: str) -> tuple[np.ndarray, np.ndarray]:
        """Part-frame box that contains the whole component (see world_boxes)."""
        comp = self.components.get(component_id)
        if comp is None or comp.geometry is None or comp.geometry.mesh is None:
            raise JigError("no_geometry", f"component {component_id!r} has no geometry", component=component_id,
                           fix="this component is a sub-assembly or was imported without geometry; use one of its children, or re-import it")
        lo, hi, _ = self._local_box(comp)
        return np.asarray(lo, dtype=np.float64), np.asarray(hi, dtype=np.float64)

    def _mesh_ref(self, component_id: str):
        g = self.components[component_id].geometry
        return g.mesh if g is not None else None

    def _occ_index(self, occurrence_id: str) -> int:
        try:
            return self._index[occurrence_id]
        except KeyError:
            raise JigError("unknown_occurrence", f"no occurrence {occurrence_id!r}", occurrence=occurrence_id,
                           fix="use an occurrence id from the snapshot (`jig snapshot info` lists them; `snap.find(text)` searches); ids look like 'Parent:1+Child:1'") from None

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

    def close(self) -> None:
        """Release the memory-mapped mesh files and the caches (see `release`)."""
        _close(self)

    # ------------------------------------------------------------ meshes

    def local_mesh(self, component_id: str) -> tuple[np.ndarray, np.ndarray]:
        """Coarse mesh of a component in its part frame: (N, 3) float32 view, (M, 3) local indices."""
        ref = self._mesh_ref(component_id)
        if ref is None:
            raise JigError("no_geometry", f"component {component_id!r} has no mesh", component=component_id,
                           fix="this component is a sub-assembly or was imported without geometry; use one of its children, or re-import it")
        if getattr(self, "closed", False):
            raise JigError("snapshot_closed", "this snapshot was closed (its folder is being rewritten)", path=str(self.root),
                           fix="load the snapshot again")
        # copies, so no view keeps the memory-mapped file open (Windows cannot rewrite a mapped file)
        v = np.array(self._vertices[ref.vertex_start : ref.vertex_start + ref.vertex_count])
        t = np.array(self._triangles[ref.triangle_start : ref.triangle_start + ref.triangle_count])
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
            raise JigError("unknown_component", f"no component {component_id!r}", component=component_id,
                           fix="use a component id from structure.json (snap.components)")
        g = comp.geometry
        rel = None
        if g is not None:
            rel = g.brep if self.exact_source == "brep" and g.brep else g.step
        if rel is None:
            raise JigError("no_geometry", f"component {component_id!r} has no exact geometry", component=component_id,
                           fix="this component is a sub-assembly or was imported without geometry; use one of its children, or re-import it")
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
        """Ids and robot-frame boxes of occurrences with geometry. Conservative: each contains the
        whole part (exact part boxes from format 1.1, or mesh boxes grown by the mesh tolerance)."""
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
            raise JigError("no_geometry", f"occurrence {occurrence_id!r} has no geometry", occurrence=occurrence_id,
                           fix="this occurrence is a sub-assembly or has no bodies; use one of its children")
        return [ids[i] for i in tree.query_box(tree.lo[k], tree.hi[k], distance_mm) if i != k]

    def candidate_pairs(self, distance_mm: float = 0.0, pose: PoseValues | None = None) -> list[tuple[str, str]]:
        """Pairs of occurrences whose boxes are within distance_mm (broad phase for clash checks)."""
        ids, tree = self.bvh(pose)
        return [(ids[a], ids[b]) for a, b in tree.pairs(distance_mm)]

    # ------------------------------------------------------------ kinematic tree (public)

    def kinematic_roots(self) -> list[dict]:
        """Links forward kinematics starts from, as {link, occurrences, grounded}."""
        g = self.graph
        return [{"link": k, "occurrences": list(g.link_members[k]), "grounded": bool(g.link_grounded[k])} for k in g.roots]

    def joint_tree(self) -> list[TreeEdge]:
        """The joints forward kinematics walks, breadth-first from the roots: (parent link,
        child link, joint name, inverse). A link's occurrences are snap.graph.link_members[k];
        snap.graph.link_of[i] is the link of the i-th occurrence. Composing
        T[child] = T[parent] @ delta (or its inverse) in this order gives snap.placements(pose)."""
        return self.graph.tree()

    # ------------------------------------------------------------ what the team says (team.json)

    @property
    def differs(self) -> dict[str, Differs]:
        """Occurrences the team marked as differing from the real robot, by occurrence id."""
        return {d.occurrence: d for d in self.team.differs}

    @property
    def poses(self) -> dict[str, NamedPose]:
        """Named poses stored with the snapshot (starting, deployed, ...), by name."""
        return {p.name: p for p in self.team.poses}

    def starting_pose(self) -> NamedPose | None:
        return next((p for p in self.team.poses if p.kind == "starting"), None)

    def named_pose(self, name: str) -> dict:
        """The joint values of a named pose (checked against the joints' limits)."""
        p = self.poses.get(name)
        if p is None:
            raise JigError("unknown_pose", f"no pose named {name!r}", pose=name, poses=sorted(self.poses),
                           fix="use a name from poses, or add the pose with `jig snapshot poses <dir> set NAME J=v ...`")
        self.placements(p.values)  # raises joint_value_out_of_limits / unknown_joint with a fix
        return dict(p.values)

    # ------------------------------------------------------------ memory

    def memory_info(self) -> dict:
        return {
            "mesh_vertex_bytes": int(self._vertices.nbytes),
            "mesh_triangle_bytes": int(self._triangles.nbytes),
            "exact_cache": self.cache.info(),
        }


def _close(self) -> None:
    """Release the memory-mapped mesh files and the caches. The object is unusable afterwards
    (mesh calls raise snapshot_closed); load the folder again."""
    if getattr(self, "closed", True):
        return
    self.closed = True
    self._vertices = np.zeros((0, 3), np.float32)
    self._triangles = np.zeros((0, 3), np.uint32)
    self.cache.clear()
    self._placement_cache.clear()
    self._bvh_cache.clear()
    try:
        from jig.render import lod

        pm = lod._CACHE.pop(self, None)
        if pm is not None:
            pm.close()
    except ImportError:
        pass


_OPEN: dict[str, weakref.WeakSet] = {}  # resolved folder -> snapshots loaded from it in this process
_RELEASE_HOOKS: list = []  # callables(folder) that drop a folder's snapshots from their caches (the MCP server)


def _key(root) -> str:
    return str(Path(root).resolve())


def on_release(hook) -> None:
    """Register hook(folder: str), called by release() before the snapshots are closed."""
    _RELEASE_HOOKS.append(hook)


def release(root) -> int:
    """Close every snapshot of this folder loaded in this process and drop it from caches, so a
    writer (prepare, the picture meshes) can replace the mapped files. Returns how many it closed."""
    k = _key(root)
    for hook in _RELEASE_HOOKS:
        hook(k)
    snaps = list(_OPEN.pop(k, ()))
    for snap in snaps:
        snap.close()
    gc.collect()  # arrays that referred to the maps go now, so the files are unmapped
    return len(snaps)


def load(
    path: str | Path,
    *,
    cache_shapes: int = DEFAULT_CACHE_SHAPES,
    cache_bytes: int = DEFAULT_CACHE_BYTES,
    exact_source: str = "brep",
) -> Snapshot:
    """Load a ready snapshot (JSON + memory-mapped meshes). Exact shapes load on demand."""
    return Snapshot(Path(path), cache_shapes=cache_shapes, cache_bytes=cache_bytes, exact_source=exact_source)
