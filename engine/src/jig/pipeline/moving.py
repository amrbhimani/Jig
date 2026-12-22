"""What a clearance check cannot decide about moving parts, said in its result rather than passed over.

- ``moving_contacts``: a new part and a part that moves against it (a joint moves one of the two and
  not the other) touch in the saved pose. The audit takes parts that touch as joined, so it measures
  no clearance between them, and the CAD cannot tell a bearing from a rub: the user is asked, unless
  the brief says the contact is meant.
- ``positions_not_checked``: a joint locked at one value in the CAD moves parts that could reach a new
  part in another position. The new part is not on that joint, so nothing else says so.

- ``accepted_not_swept``: an accepted overlap of parts that a joint moves apart. Its size was measured where it
  was accepted, not through the motion.

None changes the check's status."""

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


def _between(ov, a: str, b: str) -> list[str]:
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
        joints = _between(ov, new, other)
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


def _nearest_radius(T: np.ndarray, d) -> float:
    """How near the triangles come to the joint's axis line."""
    _, e, f = _basis(d.axis)
    q = np.stack([(T - np.asarray(d.origin_mm, dtype=float)) @ e, (T - np.asarray(d.origin_mm, dtype=float)) @ f], axis=-1)  # (n,3,2)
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
    return _nearest_radius(N, d) <= far + margin


def positions_not_checked(ctx, r, unknowns: list[dict], focus: list[str], named_joints: set[str]) -> list[dict]:
    """Joints locked at one value whose parts could reach a new part that is not on them."""
    ov = ctx.ov
    said = {j for u in unknowns if u.get("kind") == "pose_not_modelled" for j in u.get("joints") or []}
    pad = float(getattr(ov.manifest, "mesh_tolerance_mm", None) or 0.5)
    margin = r.min_mm + 2 * pad  # both parts are known here by their coarse meshes
    meshes: dict[str, np.ndarray] = {}

    def mesh(occ):
        if occ not in meshes:
            meshes[occ] = _mesh(ov, occ)
        return meshes[occ]

    def solid(occ) -> bool:
        o = ov.occurrences[occ]
        g = ov.components[o.component].geometry
        return g is not None and g.mesh is not None and not {"removed", "reference", "field"} & set(o.tags)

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
    return out


def texts(results: list[dict], key: str) -> list[dict]:
    """[{ids, text}] of what the checks carry under key, each text once with the checks it came from."""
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


KEYS = ("moving_contacts", "positions_not_checked", "accepted_not_swept")
