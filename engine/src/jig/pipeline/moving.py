"""What the fit stage cannot decide, said in its results rather than passed over.

- ``moving_contacts``: a new part and a part that moves against it (a joint moves one of the two and
  not the other) touch in the saved pose. The audit takes parts that touch as joined, so it measures
  no clearance between them, and the CAD cannot tell a bearing from a rub: the user is asked, unless
  the brief says the contact is meant.
- ``positions_not_checked``: a joint locked at one value in the CAD moves parts that could reach a new
  part in another position. The new part is not on that joint, so nothing else says so.
  The same for a suppressed joint, and for a named pose the CAD cannot be put in.
- ``not_measured``: motion beside a new part that nothing measured, so that its clearance is unknown and
  not a pass: a closed loop (a linkage), which Jig cannot move, and a part whose geometry the import
  could not read, which was never compared with it (or may not have been: a part whose coarse mesh has a gap
  in a snapshot prepared before exact part boxes were kept).
- ``differs_nearby``: a robot part the team marked as different from the real robot (itself, or an
  assembly it belongs to) that a new part mounts to, touches, or comes near. What was measured against
  it was measured against the CAD. Every placed part's style check carries what it mounts to and
  touches, so this does not depend on the brief asking for a clearance.

- ``accepted_not_swept``: an accepted risk that nobody measured through the motion: an accepted overlap of parts
  that a joint moves apart (its size was measured where it was accepted), or the accepted parts of a
  linkage or an unread neighbour.

Only ``not_measured`` changes a check's status."""

from __future__ import annotations

import re

import numpy as np

from jig.core import JigError

LOCKED_EPS = 1e-9
_BEARING = re.compile(r"\b(bearing|bushing)s?\b")
# words a bearing's own name is made of; any other word ("holder", "block", "ring", "v2") is a doubt
_BEARING_WORDS = frozenset({
    "ball", "flanged", "flange", "roller", "needle", "thrust", "linear", "radial", "angular", "contact", "deep",
    "groove", "sleeve", "plain", "bronze", "oilite", "oil", "embedded", "impregnated", "sealed", "shielded", "steel",
    "stainless", "hex", "rex", "round", "through", "bore", "short", "long", "id", "od", "mm", "in", "inch",
    "thickness", "series", "pack", "x", "the", "of",
})


def is_bearing(component) -> bool:
    """Is this bought or modelled part itself a bearing, beyond doubt? Its name may hold only a bearing's
    own words, sizes and numbers: a bearing block, holder or cap rubs like anything else. A vendor part
    number for a bearing answers for a name that does not say bearing at all, never against one that
    says something more."""
    name = component.name.lower()
    left = [w for w in re.findall(r"[a-z0-9]+", _BEARING.sub(" ", name))
            if w not in _BEARING_WORDS and (w.isalpha() or re.fullmatch(r"v\d+|rev\w*", w))]
    if _BEARING.search(name):
        return not left
    pn = component.part_number
    return pn is not None and pn.kind == "bearing" and not left


def _moved(ov, joint: str) -> set[str] | None:
    """What this joint moves; None when it cannot be moved on its own (a closed loop)."""
    try:
        return set(ov.moved_by(joint))
    except JigError:
        return None


def _free_joints(ov) -> list:
    return [j for j in ov.motion.joints if j.type != "rigid" and not j.suppressed]


def between(ov, a: str, b: str) -> list[str]:
    """The joints that move one of the two parts and not the other. When no single joint does, the
    closed-loop joints on either part's link."""
    out, loops = [], []
    g = ov.graph
    la, lb = g.link_index(a), g.link_index(b)
    if la == lb:
        return []
    for j in _free_joints(ov):
        m = _moved(ov, j.name)
        if m is None:
            ends = {g.link_index(o) for o in (j.occurrence_one, j.occurrence_two) if o in ov.occurrences}
            if ends & {la, lb}:
                loops.append(j.name)
        elif (a in m) != (b in m):
            out.append(j.name)
    return out or loops


def _under(ov, occ: str, named: str) -> bool:
    """Is occ the named occurrence, or inside it (a subassembly stands for its parts)?"""
    o = occ
    while o is not None:
        if o == named:
            return True
        o = ov.occurrences[o].parent
    return False


def _meant(ctx, r, new: str, other: str) -> str | None:
    """Why this contact is taken as meant, or None: the brief says so, or the robot part it touches is
    itself a bearing. The new part's own name never answers: it is the part in question."""
    brief, ov = ctx.brief, ctx.ov
    ids = {occ: pid for pid, occ in ov.new_occurrences.items()}
    pid, qid = ids[new], ids.get(other)

    def is_other(name: str) -> bool:
        return name == qid or (name in ov.occurrences and _under(ov, other, name))

    for c in r.intended_contacts:
        if (c.part == pid and is_other(c.occurrence)) or (qid is not None and c.part == qid and c.occurrence == pid):
            return f"meant ({c.reason})"
    for q in brief.requirements:
        if q.kind == "interface" and ((q.part == pid and is_other(q.occurrence)) or q.part == qid and _under(ov, new, q.occurrence)):
            return f"interface {q.id}"
    for i in brief.interfaces:
        if pid in i.parts and qid in i.parts:
            return f"shared interface {i.id}"
    for a in brief.accepted:
        if a.requirement == r.id and pid in a.parts and any(is_other(x) for x in a.parts if x != pid):
            return f"accepted risk {a.id}"
    if qid is None and is_bearing(ov.components[ov.occurrences[other].component]):
        return f"{ov.occurrences[other].name} is a bearing"
    return None


def moving_contacts(ctx, r, contacts: list[dict], focus: list[str], named_joints: set[str]) -> tuple[list[dict], list[dict]]:
    """(contacts to ask about, contacts taken as meant, with why) among the audit's touching pairs."""
    ov, fs = ctx.ov, set(focus)
    ask, meant = [], []
    for c in sorted(contacts, key=lambda c: c["parts"]):
        a, b = c["parts"]
        new, other = (a, b) if a in fs else (b, a)
        if new not in fs:
            continue
        joints = between(ov, new, other)
        if not r.include_nearby_joints:  # only the named motions count
            joints = [j for j in joints if j in named_joints]
        if not joints:
            continue
        row = {"parts": [new, other], "names": [ov.occurrences[new].name, ov.occurrences[other].name], "joints": joints, "contact": c["kind"],
               **({"gap_mm": c["gap_mm"]} if "gap_mm" in c else {"overlap_volume_mm3": c["overlap_volume_mm3"]})}
        why = _meant(ctx, r, new, other)
        if why is not None:
            meant.append({**row, "meant": why})
            continue
        n, o = row["names"]
        js = ", ".join(joints)
        moves = _moved(ov, joints[0])
        if moves is None:
            row["text"] = f"{n} touches {o}, and they move against each other with {js}: a bearing, or a rub?"
        elif other in moves:
            row["text"] = f"{n} touches {o}, which moves with {js}: a bearing, or a rub?"
        else:
            row["text"] = f"{n} moves with {js} and touches {o}, which does not: a bearing, or a rub?"
        ask.append(row)
    return ask, meant


# ---------------------------------------------------------------- joints locked at one value


def _mesh(ov, occ: str) -> np.ndarray:
    """The part's triangles (n,3,3), robot frame, saved pose."""
    v, t = ov.local_mesh(ov.occurrences[occ].component)
    P = np.asarray(ov.placement(occ))
    return (np.asarray(v, dtype=float) @ P[:3, :3].T + P[:3, 3])[np.asarray(t, dtype=np.int64)]


def _basis(axis) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    u = np.asarray(axis, dtype=float)
    u = u / np.linalg.norm(u)
    e = np.cross(u, np.eye(3)[int(np.argmin(np.abs(u)))])
    e = e / np.linalg.norm(e)
    return u, e, np.cross(u, e)


def nearest_radius(T: np.ndarray, axis, origin) -> float:
    """How near the triangles come to a line."""
    _, e, f = _basis(axis)
    rel = T - np.asarray(origin, dtype=float)
    q = np.stack([rel @ e, rel @ f], axis=-1)  # (n,3,2)
    a, b = q, np.roll(q, -1, axis=1)
    ab = b - a
    s = np.clip(-(a * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-30), 0.0, 1.0)
    edge = float(np.linalg.norm(a + s[..., None] * ab, axis=-1).min())
    side = a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]  # the axis passes through a triangle when all three agree
    return 0.0 if bool(((side > 0).all(1) | (side < 0).all(1)).any()) else edge


def _could_reach(T: np.ndarray, d, N: np.ndarray, margin: float) -> bool:
    """Could triangles T, moved by this dof to any position, come within margin of N? Errs towards
    yes: a turn is taken as the full disc out to T's furthest point, a slide as endless."""
    u, e, f = _basis(d.axis)
    if d.kind == "slide":
        for w in (e, f):
            t, n = T @ w, N @ w
            if t.min() > n.max() + margin or n.min() > t.max() + margin:
                return False
        return True
    o = np.asarray(d.origin_mm, dtype=float)
    t, n = (T - o) @ u, (N - o) @ u
    if t.min() > n.max() + margin or n.min() > t.max() + margin:
        return False
    rel = (T - o).reshape(-1, 3)
    far = float(np.linalg.norm(rel - np.outer(rel @ u, u), axis=1).max())
    return nearest_radius(N, d.axis, o) <= far + margin


class _Near:
    """The meshes and distances the checks below share."""

    def __init__(self, ctx, r) -> None:
        self.ov = ctx.ov
        pad = float(getattr(self.ov.manifest, "mesh_tolerance_mm", None) or 0.5)
        self.margin = (r.min_mm if r is not None else 0.0) + 2 * pad  # both parts are known here by their coarse meshes
        self._mesh: dict[str, np.ndarray] = {}
        self._gapped: dict[str, bool] = {}

    def mesh(self, occ: str) -> np.ndarray:
        if occ not in self._mesh:
            self._mesh[occ] = _mesh(self.ov, occ)
        return self._mesh[occ]

    def on_robot(self, occ: str) -> bool:
        return not {"removed", "reference", "field"} & set(self.ov.occurrences[occ].tags)

    def solid(self, occ: str) -> bool:
        return self.on_robot(occ) and not self.unread(occ) and self.ov.components[self.ov.occurrences[occ].component].geometry is not None

    def unread(self, occ: str) -> bool:
        """Has the part bodies or a geometry file, but nothing the audit could compare?"""
        from jig.snapshot.summary import needs_geometry

        c = self.ov.components[self.ov.occurrences[occ].component]
        g = c.geometry
        return needs_geometry(c) and (g is None or g.mesh is None or g.mesh.triangle_count == 0)

    def gapped(self, occ: str) -> bool:
        """Is the part's box only that of a coarse mesh with a gap (a snapshot of format 1.0)? Then pairs
        near it may never have been looked at (the audit's part_box_not_known)."""
        cid = self.ov.occurrences[occ].component
        if cid not in self._gapped:
            from jig.audit import trimesh

            g = self.ov.components[cid].geometry
            old = g is not None and g.mesh is not None and not g.mesh_only and (g.box_min_mm is None or g.box_max_mm is None)
            if old:
                v, t = self.ov.local_mesh(cid)
                old = not trimesh.closed(np.asarray(v, dtype=float)[np.asarray(t, dtype=np.int64)])
            self._gapped[cid] = old
        return self._gapped[cid]

    def gap(self, a: str, P: np.ndarray) -> float:
        """Between the saved pose's boxes of part a and of points P."""
        T = self.mesh(a).reshape(-1, 3)
        return float(np.linalg.norm(np.maximum(0.0, np.maximum(T.min(axis=0) - P.max(axis=0), P.min(axis=0) - T.max(axis=0)))))


def positions_not_checked(ctx, r, unknowns: list[dict], focus: list[str], named_joints: set[str]) -> list[dict]:
    """Joints locked at one value or suppressed, and named poses that cannot be set, whose parts could
    reach a new part that is not on them."""
    ov, near_ = ctx.ov, _Near(ctx, r)
    said = {j for u in unknowns if u.get("kind") == "pose_not_modelled" for j in u.get("joints") or []}
    mesh, solid, margin = near_.mesh, near_.solid, near_.margin
    out = []
    for j in _free_joints(ov):
        if j.name in said or (not r.include_nearby_joints and j.name not in named_joints):
            continue
        for d in j.dofs:
            lo, hi, value, unit = ((d.min_deg, d.max_deg, d.value_deg, "deg") if d.kind == "rotate" else (d.min_mm, d.max_mm, d.value_mm, "mm"))
            if lo is None or hi is None or hi - lo > LOCKED_EPS:
                continue
            moved = _moved(ov, j.name)
            if moved is None:
                continue  # a closed loop: the audit's own unknown (joint_not_movable_alone)
            near: set[str] = set()
            movers: set[str] = set()
            for occ in sorted(moved):
                if not solid(occ):
                    continue
                hit = {n for n in focus if n not in moved and _could_reach(mesh(occ), d, mesh(n), margin)}
                if hit:
                    near |= hit
                    movers.add(occ)
            if not near:
                continue
            new = [ov.occurrences[n].name for n in sorted(near)]
            names = [ov.occurrences[m].name for m in sorted(movers)]
            what = f"{names[0]}" + (f" and {len(names) - 1} more parts" if len(names) > 1 else "")
            out.append({"joint": j.name, "dof": d.name, "value": value, "unit": unit, "moves": names[:20], "moves_count": len(names), "new_parts": new,
                        "text": f"{j.name} is locked at {value:g} {unit} in the CAD. In another position {what} could reach {', '.join(new)}: "
                                f"those positions were not checked."})
    if r.include_nearby_joints:
        out += _suppressed(ov, near_, focus) + _poses_not_set(ov, near_, unknowns, focus)
    return out


def _movers_text(names: list[str]) -> str:
    return names[0] + (f" and {len(names) - 1} more parts" if len(names) > 1 else "")


def _suppressed(ov, near: _Near, focus: list[str]) -> list[dict]:
    g, out = ov.graph, []
    for j in ov.motion.joints:
        if not j.suppressed or j.type == "rigid":
            continue
        ends = [o for o in (j.occurrence_one, j.occurrence_two) if o in ov.occurrences]
        links = [g._reach([g.link_index(o)], skip=None) for o in ends]
        sides = [{m for x in side for m in g.link_members[x]} for side in links if not any(g.link_grounded[x] for x in side)]
        if len(sides) == 2 and sides[0] == sides[1]:
            sides = []
        if not sides:  # with its joint suppressed the part counts as fixed to its assembly: take it and what is in it
            end = next((o for o in ends if not ov.occurrences[o].grounded), None)
            sides = [{o for o in ov.occurrences if _under(ov, o, end)}] if end else []
        movers, hit = set(), set()
        for members in sides:
            for n in focus:
                if n in members:  # how the new part itself moves is not in the CAD
                    hit.add(n)
                    continue
                for occ in sorted(members):
                    if occ not in focus and near.solid(occ) and (not j.dofs or any(_could_reach(near.mesh(occ), d, near.mesh(n), near.margin) for d in j.dofs)):
                        hit.add(n)
                        movers.add(occ)
        if not hit:
            continue
        new, names = [ov.occurrences[n].name for n in sorted(hit)], [ov.occurrences[m].name for m in sorted(movers)]
        what = f"{_movers_text(names)} could reach {', '.join(new)}" if names else f"{', '.join(new)} could move with it"
        out.append({"joint": j.name, "suppressed": True, "moves": names[:20], "moves_count": len(names), "new_parts": new,
                    "text": f"{j.name} is suppressed in the CAD, so how its parts move is not known. In another position {what}: that was not checked."})
    return out


def _poses_not_set(ov, near: _Near, unknowns: list[dict], focus: list[str]) -> list[dict]:
    from jig.pipeline.reach import Reach, can_reach

    out = []
    for p in ov.team.poses:
        try:
            ov.placements(p.values)
            continue
        except JigError as e:
            why = e.message
        if any(u.get("kind") == "named_pose_not_modelled" and repr(p.name) in u.get("summary", "") for u in unknowns):
            continue  # it moves the new part, or names a joint that is gone: the audit's own unknown
        g = Reach(ov, {j for j in p.values if j in ov.joints})
        hit, movers = set(), set()
        for n in focus:
            ways = g.ways(g.node(n))
            for occ in ov.occurrences:
                if occ != n and g.node(occ) in ways and near.solid(occ) and can_reach(ways[g.node(occ)], near.mesh(occ).reshape(-1, 3), near.mesh(n), near.margin):
                    hit.add(n)
                    movers.add(occ)
        if hit:
            new, names = [ov.occurrences[n].name for n in sorted(hit)], [ov.occurrences[m].name for m in sorted(movers)]
            out.append({"pose": p.name, "moves": names[:20], "moves_count": len(names), "new_parts": new,
                        "text": f"The team's {p.kind} pose {p.name!r} cannot be set in the CAD ({why}). In it {_movers_text(names)} could reach "
                                f"{', '.join(new)}: that pose was not checked."})
    return out


# ---------------------------------------------------------------- motion nothing measured


def not_measured(ctx, r, focus: list[str]) -> tuple[list[dict], list[dict]]:
    """(what makes the clearance unknown, in the shape of the audit's unmeasured unknowns; the same where
    an accepted risk of this requirement names every part of it)."""
    ov, near = ctx.ov, _Near(ctx, r)
    rows = _loops(ov, near, r, focus) + _unread(ov, near, r, focus)
    pids = {occ: pid for pid, occ in ov.new_occurrences.items()}
    risks = [a for a in ctx.brief.accepted if a.requirement == r.id]
    left, accepted = [], []
    for u in rows:
        new, others = u["parts"][0], u["all_parts"]
        by = {}
        for o in others:
            for a in risks:
                if pids[new] in a.parts and any(x == pids.get(o) or (x in ov.occurrences and _under(ov, o, x)) for x in a.parts if x != pids[new]):
                    by[o] = a
                    break
        (accepted if len(by) == len(others) else left).append({**u, "accepted_by": list({a.id: a for a in by.values()}.values())})
    for u in rows + left + accepted:
        u.pop("all_parts", None)
    for u in left:
        u.pop("accepted_by")
    return left, accepted


def _row(ov, kind: str, reason: str, new: str, others: list[str], joints: list[str], text: str) -> dict:
    parts = [new, *others]
    return {"check": "fit", "kind": kind, "summary": text, "parts": parts[:40], "names": [ov.occurrences[p].name for p in parts[:40]],
            "joints": joints, "numbers": {"parts": len(parts)}, "reason": reason, "all_parts": others}


def _loops(ov, near: _Near, r, focus: list[str]) -> list[dict]:
    """New parts that parts moved by a closed loop could come near (or that such a loop moves)."""
    from jig.pipeline.reach import Reach, can_reach

    g = Reach(ov)
    loop = g.in_loops()
    if not loop:
        return []
    group = _loop_groups(g, loop)
    out = []
    for n in focus:
        at = g.node(n)
        ways = g.ways(at)
        found: dict[int, list[str]] = {}
        for occ in ov.occurrences:
            k = g.node(occ)
            if occ == n or k == at or not near.solid(occ):
                continue
            through = [x for x in g.between(at, k) if x in loop]
            if through and can_reach(ways.get(k, []), near.mesh(occ).reshape(-1, 3), near.mesh(n), near.margin):
                found.setdefault(group[through[0]], []).append(occ)
        for i, occs in sorted(found.items()):
            joints = sorted(x for x in loop if group[x] == i)
            occs.sort(key=lambda o, n=n: (near.gap(n, near.mesh(o).reshape(-1, 3)), o))
            gap = near.gap(n, near.mesh(occs[0]).reshape(-1, 3))
            seen = _poses_of(ov, joints)
            two = next((x for x in (_grounds(ov, j) for j in joints) if x), None)
            fixed = (f"The loop closes through {ov.occurrences[two[0]].name} and {ov.occurrences[two[1]].name}, both grounded in the CAD: if only one of them is "
                     "really fixed, unground the other in Fusion and import again. ") if two else ""
            me, them = ov.occurrences[n].name, ov.occurrences[occs[0]].name
            text = (f"{', '.join(joints)} form a closed loop, which Jig cannot move, and it could bring {them}"
                    + (f" (and {len(occs) - 1} more parts)" if len(occs) > 1 else "") + f" within {r.min_mm:g} mm of {me}; as drawn {them} is nearest, about "
                    f"{gap:.0f} mm away. " + fixed + (f"Only the named poses {', '.join(seen)} were checked. " if seen else "")
                    + "To settle it, check the linkage's worst positions as named poses (a value for every joint of the loop, exact enough to keep it closed), "
                    "or measure the closest approach on the robot and record it as an accepted risk")
            row = _row(ov, "closed_loop_not_swept", "a closed loop cannot be moved", n, occs, joints, text)
            out.append({**row, **({"poses_checked": seen} if seen else {})})
    return out


def _grounds(ov, joint: str) -> list[str] | None:
    try:
        ov.moved_by(joint)
    except JigError as e:
        return e.data.get("grounded")
    return None


def _loop_groups(g, loop: set[str]) -> dict[str, int]:
    """Loop joints by linkage: those that share a moving link."""
    still = {g._find(x) for x in g.g.roots}
    group = {x: i for i, x in enumerate(sorted(loop))}
    for node, edges in g.edges.items():
        names = [x for x, _ in edges if x in loop]
        if node in still or not names:
            continue
        low = min(group[x] for x in names)
        old = {group[x] for x in names}
        group = {x: low if i in old else i for x, i in group.items()}
    return group


def _poses_of(ov, joints: list[str]) -> list[str]:
    """The named poses that move this loop and can be set: the audit has checked those."""
    out = []
    for p in ov.team.poses:
        if not set(p.values) & set(joints):
            continue
        try:
            ov.placements(p.values)
        except JigError:
            continue
        out.append(repr(p.name))
    return out


def _source_box(ov, occ: str) -> tuple[np.ndarray, np.ndarray] | None:
    """The part's box as the source CAD gave it (part frame), or None."""
    s = ov.components[ov.occurrences[occ].component].source
    return None if s is None else (np.asarray(s.bbox_min_mm, dtype=float), np.asarray(s.bbox_max_mm, dtype=float))


def unread_in(ctx, solid) -> list[str]:
    """Robot parts the import could not read that may stand in this space (a driver's path, a keep-out
    zone), saved pose, in words. A part whose size is not known either may be anywhere."""
    from build123d import Location, Plane

    from jig import measure
    from jig.pipeline.partcheck import box_solid

    ov, out = ctx.ov, []
    near = _Near(ctx, None)
    for o in ov.occurrences:
        if ov.is_new(o) or not near.on_robot(o) or not (near.unread(o) or near.gapped(o)):
            continue
        name, box = ov.occurrences[o].name, _source_box(ov, o)
        if not near.unread(o):
            name += " (its mesh in this old snapshot has a gap: run `jig snapshot prepare`)"
        if box is None:
            out.append(f"{name} (its size is not known either)")
            continue
        M = np.asarray(ov.placement(o))
        placed = Location(Plane(origin=tuple(M[:3, 3]), x_dir=tuple(M[:3, 0]), z_dir=tuple(M[:3, 2]))) * box_solid(*(box[0] - near.margin, box[1] + near.margin))
        if measure.min_distance(placed, solid)["distance_mm"] <= 0.0:
            out.append(name)
    return out


def _unread(ov, near: _Near, r, focus: list[str]) -> list[dict]:
    """New parts that may be near a robot part whose geometry the import could not read. How big that
    part is comes from the source CAD's own box, when it gave one."""
    from jig.pipeline.reach import Reach, can_reach

    missing = [o for o in ov.occurrences if not ov.is_new(o) and near.on_robot(o) and (near.unread(o) or near.gapped(o))]
    if not missing:
        return []
    g, out = Reach(ov), []
    for n in focus:
        at = g.node(n)
        ways = g.ways(at)
        me = ov.occurrences[n].name
        for o in missing:
            them = ov.occurrences[o].name
            box = _source_box(ov, o)
            kind, reason = "neighbour_not_read", "a neighbour's geometry could not be read"
            lead = f"The geometry of {them} could not be read at the import, so {me} was never compared with it. "
            fix = " Import it again, or measure it on the robot"
            if not near.unread(o):
                kind, reason = "neighbour_box_not_known", "a neighbour's mesh has a gap in an old snapshot"
                lead = f"The snapshot was prepared by an older version and the mesh of {them} has a gap, so {me} may not have been compared with it there. "
                fix = f" Run `jig snapshot prepare {ov.root}` and check again"
            if box is None:
                text = f"{lead}Its size is not known either, so how near it is cannot be said.{fix}"
            else:
                lo, hi = box
                P = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
                M = np.asarray(ov.placement(o))
                P = P @ M[:3, :3].T + M[:3, 3]
                gap, k = near.gap(n, P), g.node(o)
                moves = k != at and bool(g.between(at, k))
                if gap > near.margin and not (moves and can_reach(ways.get(k, []), P, near.mesh(n), near.margin)):
                    continue
                where = f"as drawn it is about {gap:.0f} mm away" if gap > 0 else "as drawn their boxes meet"
                text = f"{lead}By its size in the source CAD, {where}{', and its joints could bring it nearer' if moves else ''}.{fix}"
            out.append(_row(ov, kind, reason, n, [o], [], text))
    return out


# ---------------------------------------------------------------- parts marked as different

TOUCH_MM = 0.05  # the audit's contact tolerance
MAX_UNCERTAIN = 6  # what one mark makes uncertain, listed at most


def _marks(ov) -> dict[str, dict]:
    """The team's marks as they are on disk now (what the check's cache key was made from)."""
    from jig.snapshot import store

    return {d.occurrence: {"reason": d.reason, "noted_by": d.noted_by} for d in store.read_team(ov.root).differs if d.occurrence in ov.occurrences}


def _mark_of(ov, marks: dict, occ: str) -> str | None:
    """The nearest mark on this occurrence or an assembly it is in."""
    o = occ
    while o is not None:
        if o in marks:
            return o
        o = ov.occurrences[o].parent
    return None


def _differs_text(names: list[str], marked: str, reason: str, noted_by: str | None, uncertain: list[str]) -> str:
    who = f" ({noted_by})" if noted_by else ""
    more = f"; and {len(uncertain) - MAX_UNCERTAIN} more" if len(uncertain) > MAX_UNCERTAIN else ""
    return (f"{marked} is marked as different on the real robot{who}: \"{reason}\". Checked against the CAD only, for "
            f"{', '.join(names)}: {'; '.join(uncertain[:MAX_UNCERTAIN])}{more}.")


def differs_nearby(ctx, parts: list[str], *, reach_mm: float = TOUCH_MM, rep: dict | None = None, interface=None) -> list[dict]:
    """The marked robot parts these new parts mount to, touch or come within reach_mm of in the saved
    pose, with what that makes uncertain. rep: the audit's result, for the clearances it measured
    through the motions. interface: an interface requirement, for the part its holes line up with."""
    ov, brief = ctx.ov, ctx.brief
    marks = _marks(ov)
    focus = {ov.new_occurrences[p]: p for p in parts if p in ov.new_occurrences}
    if not marks or not focus:
        return []
    rows: dict[tuple[str, str], dict] = {}

    def note(new: str, occ: str, how: str, text: str) -> None:
        m = _mark_of(ov, marks, occ)
        if m is None or "removed" in ov.occurrences[occ].tags:
            return
        row = rows.setdefault((new, m), {"parts": [new, m], "names": [ov.occurrences[new].name, ov.occurrences[m].name], **marks[m], "how": [], "uncertain": []})
        if how not in row["how"]:
            row["how"].append(how)
        if text not in row["uncertain"]:
            row["uncertain"].append(text)

    def nm(occ: str) -> str:
        return ov.occurrences[occ].name

    if interface is not None:
        for new in focus:
            note(new, interface.occurrence, "mounts to", f"the holes that line up with {nm(interface.occurrence)} ({interface.id})")
    for new, pid in focus.items():
        at = brief.part(pid).placement.attach_to
        if at is not None:
            note(new, at, "mounts to", f"where it sits on {nm(at)}")
    measured: dict[tuple[str, str], float] = {}
    for c in (rep or {}).get("closest_all", []):
        a, b = c["parts"]
        for new, other in ((a, b), (b, a)):
            if new in focus and not ov.is_new(other):
                measured[(new, other)] = c["clearance_mm"]
                what = f"the {c['clearance_mm']:.2f} mm clearance to {nm(other)}" if c["clearance_mm"] > TOUCH_MM else f"its contact with {nm(other)}"
                note(new, other, "clearance measured to", what)
    for new, other, d in _saved_gaps(ov, focus, marks, max(reach_mm, TOUCH_MM)):
        if d is None:
            note(new, other, "near", f"how near {nm(other)} is (it could not be measured)")
        elif d <= TOUCH_MM:
            note(new, other, "touches", f"its contact with {nm(other)}")
        elif (new, other) not in measured:
            note(new, other, "near", f"the {d:.2f} mm gap to {nm(other)} as drawn")
    out = [rows[k] for k in sorted(rows)]
    for row in out:
        row["text"] = _differs_text(row["names"][:1], row["names"][1], row["reason"], row["noted_by"], row["uncertain"])
    return out


def _saved_gaps(ov, focus, marks: dict, reach: float) -> list[tuple[str, str, float | None]]:
    """(new part, marked part, distance) for the marked parts within reach in the saved pose, nearest
    first; the distance is None when the kernel could not measure it."""
    ids, tree = ov.bvh(None)
    row = {o: i for i, o in enumerate(ids)}
    near = []
    for new in focus:
        k = row[new]
        for i in tree.query_box(tree.lo[k], tree.hi[k], reach):
            o = ids[i]
            if not ov.is_new(o) and "removed" not in ov.occurrences[o].tags and _mark_of(ov, marks, o) is not None:
                near.append((new, o))
    if not near:
        return []
    from jig.audit import contact
    from jig.audit.context import Ctx, Options

    actx = Ctx(ov, Options(workers=1))
    out = []
    for new, o in near:
        try:
            r = contact.distance(actx, new, o, np.asarray(ov.placement(new)), np.asarray(ov.placement(o)), reach)
        except RuntimeError:
            out.append((new, o, None))
            continue
        if r.exact and r.distance_mm <= reach:
            out.append((new, o, r.distance_mm))
    return sorted(out, key=lambda t: (t[2] is not None, t[2] or 0.0, t[0], t[1]))


def _merged(results: list[dict]) -> list[dict]:
    """differs_nearby of several checks: one line for each mark, whatever the number of checks."""
    by: dict[str, dict] = {}
    for res in results:
        for row in res.get("differs_nearby") or []:
            m = by.setdefault(row["parts"][1], {"ids": [], "names": [], "uncertain": [], "row": row})
            for key, values in (("ids", [res["id"]]), ("names", row["names"][:1]), ("uncertain", row["uncertain"])):
                m[key] += [v for v in values if v not in m[key]]
    return [{"ids": m["ids"], "text": _differs_text(m["names"], m["row"]["names"][1], m["row"]["reason"], m["row"]["noted_by"], m["uncertain"])}
            for m in by.values()]


def texts(results: list[dict], key: str) -> list[dict]:
    """[{ids, text}] of what the checks carry under key, each text once with the checks it came from."""
    if key == "differs_nearby":
        return _merged(results)
    seen: dict[str, list[str]] = {}
    for res in results:
        for row in res.get(key) or []:
            seen.setdefault(row["text"], []).append(res["id"])
    return [{"ids": ids, "text": t} for t, ids in seen.items()]


def accepted_not_swept(ctx, missing: list[dict], accepted: set[frozenset]) -> tuple[list[dict], list[dict]]:
    """(what else was not measured, the accepted overlaps whose growth in motion was not). Parts that already overlap
    in the saved pose are not swept. When the overlap is an accepted risk that is known and said, not a reason
    to call the check unknown: its size in the saved and named poses was measured against what was accepted."""
    rest, said = [], []
    for u in missing:
        pairs = u.get("pairs") or ([u["parts"]] if len(u.get("parts") or []) == 2 and (u.get("numbers") or {}).get("pairs") == 1 else None)
        if u.get("kind") not in ("clashing_pairs_not_swept", "overlapping_pair_not_swept") or not pairs or not all(frozenset(p) in accepted for p in pairs):
            rest.append(u)
            continue
        joint = ", ".join(u.get("joints") or [])
        for p in pairs:
            names = [ctx.ov.occurrences[o].name for o in p]
            said.append({"joints": list(u.get("joints") or []), "parts": list(p), "names": names,
                         "text": f"The accepted overlap of {names[0]} and {names[1]} was measured in the saved and the named poses. "
                                 f"Whether it grows while {joint} moves was not checked."})
    return rest, said


KEYS = ("moving_contacts", "positions_not_checked", "accepted_not_swept", "differs_nearby")
