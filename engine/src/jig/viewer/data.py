"""What the viewer page carries: one quantised mesh per unique part, every occurrence as a
mesh index plus a placement, the joint tree for the sliders, and labels (holes, faces,
audit findings). Geometry goes into one zlib-compressed binary block; the rest is JSON."""

from __future__ import annotations

import json
import zlib
from collections import deque
from pathlib import Path

import numpy as np

from jig.core import JigError

FORMAT = "jig-viewer"
VERSION = 1


class _Blob:
    """Typed arrays packed end to end, each 4-byte aligned; offsets in bytes."""

    def __init__(self) -> None:
        self.parts: list[bytes] = []
        self.size = 0

    def add(self, arr: np.ndarray) -> list[int]:
        b = np.ascontiguousarray(arr).tobytes()
        off = self.size
        pad = (-len(b)) % 4
        self.parts.append(b + b"\0" * pad)
        self.size += len(b) + pad
        return [off, int(arr.size)]

    def bytes(self) -> bytes:
        return b"".join(self.parts)


def _pack_mesh(blob: _Blob, vertices, triangles, edges, face_ids=None) -> dict:
    """Vertices as uint16 across the mesh's box (error under span / 65535), indices as
    uint16 when they fit, else uint32."""
    v = np.asarray(vertices, dtype=np.float64).reshape(-1, 3)
    t = np.asarray(triangles, dtype=np.int64).reshape(-1, 3)
    e = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    lo = v.min(axis=0) if len(v) else np.zeros(3)
    span = np.maximum((v.max(axis=0) - lo) if len(v) else np.ones(3), 1e-9)
    q = np.round((v - lo) / span * 65535).astype(np.uint16)
    idx_t = np.uint16 if len(v) <= 65535 else np.uint32
    rec = {"v": blob.add(q), "t": blob.add(t.astype(idx_t)), "e": blob.add(e.astype(idx_t)),
           "lo": lo.tolist(), "span": span.tolist(), "idx": 16 if idx_t is np.uint16 else 32,
           "triangles": len(t)}
    if face_ids is not None:
        rec["f"] = blob.add(np.asarray(face_ids, dtype=np.uint16))
    return rec


def _m12(m) -> list[float]:
    return [round(float(x), 6) for x in np.asarray(m, float).reshape(4, 4)[:3].reshape(12)]


# ---------------------------------------------------------------- snapshot


def joint_tree(graph) -> tuple[list[int], list[list]]:
    """Roots and the breadth-first tree of joint edges, the order jig.snapshot composes
    link motions in: [[parent link, child link, joint name, inverse (bool)], ...]."""
    roots = [k for k, g in enumerate(graph.link_grounded) if g]

    def reach(starts):
        seen = set(starts)
        q = deque(starts)
        while q:
            k = q.popleft()
            for _n, other in graph.edges.get(k, ()):
                if other not in seen:
                    seen.add(other)
                    q.append(other)
        return seen

    reached = reach(roots)
    for j in graph.joints.values():
        if j.type == "rigid":
            continue
        a = graph.link_of[graph.index[j.occurrence_two]]
        if a not in reached:
            roots.append(a)
            reached |= reach([a])
    tree, done, used = [], set(), set()
    for r in roots:
        if r in done:
            continue
        done.add(r)
        q = deque([r])
        while q:
            k = q.popleft()
            for name, other in graph.edges.get(k, ()):
                if name in used or other in done:
                    continue
                used.add(name)
                done.add(other)
                j = graph.joints[name]
                forward = graph.link_of[graph.index[j.occurrence_one]] == other
                tree.append([k, other, name, not forward])
                q.append(other)
    return roots, tree


def tree_placements(snap, tree, pose) -> list[np.ndarray]:
    """Placements from the exported tree (the viewer's algorithm, in Python, for tests)."""
    from jig.snapshot.kinematics import joint_delta

    g = snap.graph
    T = [np.eye(4) for _ in g.link_members]
    for parent, child, name, inverse in tree:
        d = joint_delta(g.joints[name], pose[name]) if name in (pose or {}) else None
        if d is None:
            T[child] = T[parent]
        else:
            T[child] = T[parent] @ (np.linalg.inv(d) if inverse else d)
    saved = snap.placements(None)
    return [T[g.link_of[i]] @ saved[i] for i in range(len(saved))]


def _joints(snap) -> list[dict]:
    out = []
    for j in snap.motion.joints:
        if j.suppressed or j.type == "rigid":
            continue
        dofs = []
        for d in j.dofs:
            if d.kind == "rotate":
                dofs.append({"kind": "rotate", "name": d.name, "axis": list(d.axis),
                             "origin": list(d.origin_mm), "value": d.value_deg,
                             "min": d.min_deg, "max": d.max_deg})
            else:
                dofs.append({"kind": "slide", "name": d.name, "axis": list(d.axis),
                             "value": d.value_mm, "min": d.min_mm, "max": d.max_mm})
        out.append({"name": j.name, "type": j.type, "dofs": dofs,
                    "moves": len(snap.moved_by(j.name)) if j.name in snap.graph.joints else 0})
    return out


def _finding_marks(snap, report_path) -> list[dict]:
    doc = json.loads(Path(report_path).read_text(encoding="utf-8"))
    found = doc.get("findings") if isinstance(doc, dict) else None
    if found is None:
        raise JigError("bad_report", "no findings list in the report", path=str(report_path))
    out = []
    for f in found:
        pose = f.get("pose") or {}
        try:
            ids, lo, hi = snap.world_boxes(pose)
        except JigError:
            ids, lo, hi = snap.world_boxes(None)
            pose = {}
        index = {o: k for k, o in enumerate(ids)}
        ks = [index[p] for p in f.get("parts", []) if p in index]
        if not ks:
            continue
        if len(ks) >= 2:
            a0, a1, b0, b1 = lo[ks[0]], hi[ks[0]], lo[ks[1]], hi[ks[1]]
            i0, i1 = np.maximum(a0, b0), np.minimum(a1, b1)
            where = np.where(i0 <= i1, (i0 + i1) / 2, (np.clip((b0 + b1) / 2, a0, a1)
                                                        + np.clip((a0 + a1) / 2, b0, b1)) / 2)
        else:
            where = (lo[ks[0]] + hi[ks[0]]) / 2
        out.append({"id": f.get("id"), "severity": f.get("severity"), "check": f.get("check"),
                    "summary": f.get("summary", ""), "parts": f.get("parts", []),
                    "names": f.get("names", []), "pose": pose,
                    "at": [round(float(x), 3) for x in where]})
    return out


def snapshot_scene(snap, *, pose=None, report=None,
                   exclude_tags=("reference",)) -> tuple[dict, bytes]:
    """Scene data for a loaded snapshot: (meta JSON dict, raw binary block)."""
    from jig.render.mesh import feature_edge_indices
    from jig.render.robot import component_mesh, material_of, subsystem_of

    blob = _Blob()
    meshes, mesh_index, inst = [], {}, []
    g = snap.graph
    saved = snap.placements(None)
    for p in snap.iter_occurrences(None, geometry_only=True, include_hidden=True,
                                   exclude_tags=tuple(exclude_tags or ())):
        cid = p.component.id
        if cid not in mesh_index:
            m = component_mesh(snap, cid)
            mesh_index[cid] = len(meshes)
            rec = _pack_mesh(blob, m.vertices, m.triangles, feature_edge_indices(m))
            rec["component"] = cid
            meshes.append(rec)
        k = g.index[p.id]
        tags = list(p.tags)
        inst.append({"id": p.id, "name": p.name, "mesh": mesh_index[cid], "m": _m12(saved[k]),
                     "hidden": bool(p.hidden), "sub": "field" if "field" in tags else
                     subsystem_of(snap, p.id), "mat": material_of(snap, p.id),
                     "link": int(g.link_of[k])})
    if not inst:
        raise JigError("nothing_to_draw", "the snapshot has no parts with geometry")
    ids, blo, bhi = snap.world_boxes(None)
    keep = {i["id"] for i in inst if i["sub"] != "field"} or {i["id"] for i in inst}
    sel = [k for k, o in enumerate(ids) if o in keep]
    lo_all, hi_all = blo[sel].min(axis=0), bhi[sel].max(axis=0)
    roots, tree = joint_tree(g)
    pose = dict(pose or {})
    for name in pose:
        if name not in snap.joints:
            raise JigError("unknown_joint", f"no joint named {name!r}", joint=name,
                           joints=sorted(snap.joints))
    meta = {"format": FORMAT, "version": VERSION, "kind": "snapshot",
            "title": snap.manifest.robot_name, "units": "mm", "up": snap.manifest.up_axis,
            "meshes": meshes, "instances": inst, "links": len(g.link_members), "roots": roots,
            "tree": tree, "joints": _joints(snap), "pose": pose,
            "bbox": [lo_all.tolist(), hi_all.tolist()], "holes": [], "faces": [],
            "findings": _finding_marks(snap, report) if report else []}
    return meta, blob.bytes()


# ---------------------------------------------------------------- one part


def _face_info(shape) -> list[dict]:
    import build123d as bd

    out = []
    for i, f in enumerate(shape.faces()):
        c = f.center()
        rec = {"id": f"F{i + 1}", "type": str(f.geom_type).split(".")[-1].lower(),
               "area_mm2": round(float(f.area), 3), "at": [round(v, 4) for v in tuple(c)]}
        if f.geom_type == bd.GeomType.PLANE:
            rec["normal"] = [round(v, 4) for v in tuple(f.normal_at(c))]
        elif f.geom_type == bd.GeomType.CYLINDER:
            rec["radius_mm"] = round(float(f.radius), 4)
        out.append(rec)
    return out


def load_part_shape(path) -> tuple[object, str]:
    """A .yaml part file (built natively), or a .brep / .step file."""
    p = Path(path)
    if not p.exists():
        raise JigError("file_not_found", f"no file at {p}", path=str(p))
    if p.suffix.lower() in (".yaml", ".yml"):
        from jig.part import build
        from jig.part.schema import read_yaml  # YAML 1.2 booleans, as the part loader reads

        data = read_yaml(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.pop("print_orientation", None)
        return build(data).shape(), (data.get("name") if isinstance(data, dict) else None) or p.stem
    from jig.render.mesh import load_shape

    return load_shape(p), p.stem


def part_scene(shape, name: str = "part", holes=None) -> tuple[dict, bytes]:
    """Scene data for one part: faces numbered F1.. (B-rep order) and holes H1.. (the
    drawings' and jig.measure's numbering)."""
    from jig.render.drawing import find_holes
    from jig.render.labels import hole_patterns
    from jig.render.mesh import feature_edge_indices, tessellate

    m = tessellate(shape)
    blob = _Blob()
    rec = _pack_mesh(blob, m.vertices, m.triangles, feature_edge_indices(m), m.face_ids)
    hole_list = holes if holes is not None else find_holes(shape)
    groups = {h: g["text"] for g in hole_patterns(hole_list) for h in g["ids"]}
    hs = [{"id": h["id"], "diameter_mm": round(float(h["diameter_mm"]), 4),
           "at": [round(float(x), 4) for x in h["center_mm"]],
           "axis": [round(float(x), 4) for x in h.get("axis", (0, 0, 1))],
           "ends": [[round(float(x), 4) for x in e] for e in h.get("ends_mm", [])],
           "group": groups.get(h["id"], "")} for h in hole_list]
    lo, hi = m.bbox
    meta = {"format": FORMAT, "version": VERSION, "kind": "part", "title": name, "units": "mm",
            "up": "+z", "meshes": [rec],
            "instances": [{"id": name, "name": name, "mesh": 0, "m": _m12(np.eye(4)),
                           "hidden": False, "sub": name, "mat": "", "link": 0}],
            "links": 1, "roots": [0], "tree": [], "joints": [], "pose": {},
            "bbox": [lo.tolist(), hi.tolist()], "holes": hs, "faces": _face_info(shape),
            "findings": []}
    return meta, blob.bytes()


def encode(meta: dict, raw: bytes) -> tuple[str, str]:
    """(JSON text, base64 of the zlib-compressed binary block)."""
    import base64

    meta = dict(meta, data_bytes=len(raw))
    return (json.dumps(meta, separators=(",", ":"), sort_keys=True),
            base64.b64encode(zlib.compress(raw, 9)).decode("ascii"))


def decode_mesh(meta: dict, raw: bytes, k: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Unpack mesh k from the binary block (for tests): vertices (mm), triangles, edges."""
    rec = meta["meshes"][k]
    it = np.uint16 if rec["idx"] == 16 else np.uint32

    def get(sec, dt):
        off, n = rec[sec]
        return np.frombuffer(raw, dtype=dt, count=n, offset=off)

    q = get("v", np.uint16).reshape(-1, 3).astype(np.float64)
    v = np.asarray(rec["lo"]) + q / 65535 * np.asarray(rec["span"])
    return v, get("t", it).reshape(-1, 3).astype(np.int64), get("e", it).reshape(-1, 2).astype(np.int64)
