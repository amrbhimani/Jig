"""The lines a person reads: findings and unknowns with repeats folded together.

The report keeps every finding and every unknown. This is a second view of the same list, in which

- clashes in the saved pose between the same two shapes, in the same or the mirrored arrangement and equally
  deep, are one line with a count and every place; so are those of the same two components at other places
  along one axis (rollers on a shaft), when equally deep;
- clashes in the saved pose between the pieces of one bought part (an assembly named by its goBILDA or REV
  number, no joint between the pieces) are one line for each arrangement of two pieces, equally deep: a warning,
  as they come from how the part is drawn unless its pieces were moved;
- findings (and unknowns) worded the same are one line with a count;
- within a severity, clashes measured under 0.1 mm deep come after all others (a depth that is not known counts
  as deep), and in each of the two halves lines whose parts are in view come first; clashes in the saved pose
  are ordered among themselves by shared volume, whether or not their depth is known.

"Equally deep" is within 0.05 mm, or, when a depth is not known, the same shared volume. Which parts are alike,
mirrored or bought is read from geometry, structure and part numbers. A clash with a part in `protect` (parts
asked about with --focus, new parts) always has a line of its own, as found. Nothing is dropped: the lines'
counts add up to the number of findings.

Needs only the snapshot and the findings, so a saved report can be read again without a new audit."""

from __future__ import annotations

import json
import re

import numpy as np

from jig.audit.report import SEVERITY_RANK

SHAPE_TOL = 0.01  # two components are the same shape when volume and second moments agree this closely
PLACE_TOL_MM = 0.05  # and two arrangements are alike when the pair's overall sizes do
REACH_TOL_MM = 0.25  # measured on the coarse meshes, which two copies of a part need not share
DEPTH_TOL_MM = 0.05  # and the clashes are equally deep
OVERLAP_TOL = 0.05  # or, when a depth is not known, share the same volume (a part known only as a mesh is a little off)
OVERLAP_TOL_MM3 = 0.05
SHALLOW_MM = 0.1  # a clash measured shallower than this is listed after the others of its severity
VENDORS = ("goBILDA", "REV")
ABOUT = "These lines are about the CAD: a clash in it can be a design problem, a modelling mistake, or already different on the real robot."


class Shapes:
    """Volume, centre and second moments of components, from their coarse meshes."""

    def __init__(self, snap) -> None:
        self.snap = snap
        self._local: dict[str, tuple | None] = {}
        self._placed: dict[str, tuple] = {}

    def local(self, cid: str) -> tuple | None:
        if cid not in self._local:
            try:
                v, t = self.snap.local_mesh(cid)
                self._local[cid] = _moments(np.asarray(v, dtype=float), np.asarray(t).reshape(-1, 3))
            except Exception:  # noqa: BLE001 - no mesh to compare: the part is only like itself
                self._local[cid] = None
        return self._local[cid]

    def placement(self, occ: str, pose: dict) -> np.ndarray:
        key = json.dumps(pose, sort_keys=True)
        if key not in self._placed:
            ids = [o.id for o in self.snap.structure.occurrences]
            self._placed[key] = ({o: i for i, o in enumerate(ids)}, self.snap.placements(pose or None))
        idx, all_ = self._placed[key]
        return np.asarray(all_[idx[occ]], dtype=float).reshape(4, 4)

    def pair(self, a: str, b: str, pose: dict) -> tuple | None:
        """Numbers of two placed parts that no rotation, move or mirror image changes: each one's volume and
        spreads, the distance between centres, and the spreads of the two taken together."""
        occ = self.snap.occurrences
        out = []
        for o in (a, b):
            m = self.local(occ[o].component)
            if m is None:
                return None
            vol, c, s, lean = m
            P = self.placement(o, pose)
            out.append((vol, P[:3, :3] @ c + P[:3, 3], P[:3, :3] @ s @ P[:3, :3].T, _spreads(s), P[:3, :3] @ lean))
        out.sort(key=lambda m: (round(m[0], 1), m[3].tolist()))
        (va, ca, sa, ea, la), (vb, cb, sb, eb, lb) = out
        w = va / (va + vb)
        mid = w * ca + (1 - w) * cb
        both = w * (sa + np.outer(ca - mid, ca - mid)) + (1 - w) * (sb + np.outer(cb - mid, cb - mid))
        d = ca - cb  # the leans tell a part from the same part turned end for end
        far = [np.linalg.norm(d), np.linalg.norm(d + la), np.linalg.norm(d - lb), np.linalg.norm(d + la - lb), np.linalg.norm(la), np.linalg.norm(lb)]
        return np.array([va, vb]), np.concatenate([ea, eb, far, _spreads(both)]), self._reach(a, b, pose)

    def _reach(self, a: str, b: str, pose: dict) -> np.ndarray:
        """How near and how far each part's points come to the other's centre: its two ends are told apart by it."""
        occ, out = self.snap.occurrences, []
        for o, other in ((a, b), (b, a)):
            v = np.asarray(self.snap.local_mesh(occ[o].component)[0], dtype=float)
            P, Q = self.placement(o, pose), self.placement(other, pose)
            c = Q[:3, :3] @ self.local(occ[other].component)[1] + Q[:3, 3]
            r = np.linalg.norm(v @ P[:3, :3].T + P[:3, 3] - c, axis=1)
            out.append((float(r.min()), float(r.max())))
        return np.array(sorted(out)).ravel()

    def along(self, one: tuple[str, str], two: tuple[str, str], pose: dict) -> bool:
        """Whether two pairs of the same two components have one component centred on a main axis of the other, and
        differ only by moving it along that axis or turning it about it: rollers at other places on one shaft."""
        occ = self.snap.occurrences
        for (a1, b1), (a2, b2) in ((one, two), (one, two[::-1]), (one[::-1], two), (one[::-1], two[::-1])):
            if occ[a1].component != occ[a2].component or occ[b1].component != occ[b2].component:
                continue
            m = self.local(occ[a1].component)
            if m is None or self.local(occ[b1].component) is None:
                continue
            r1, r2 = (np.linalg.inv(self.placement(a, pose)) @ self.placement(b, pose) for a, b in ((a1, b1), (a2, b2)))
            cb = self.local(occ[b1].component)[1]
            p1, p2 = (r[:3, :3] @ cb + r[:3, 3] - m[1] for r in (r1, r2))  # b's centre from a's, in a's frame
            turn = r2[:3, :3] @ r1[:3, :3].T
            for u in np.linalg.eigh(m[2])[1].T:
                off = p2 - turn @ p1
                on = all(np.linalg.norm(p - (p @ u) * u) < PLACE_TOL_MM for p in (p1, p2))  # b sits on that axis itself
                if on and np.linalg.norm(turn @ u - u) < 1e-4 and np.linalg.norm(off - (off @ u) * u) < PLACE_TOL_MM:
                    return True
        return False


def _moments(v: np.ndarray, t: np.ndarray) -> tuple | None:
    """(volume, centre, covariance, lean) of the solid inside a closed triangle mesh. The lean is a length and
    direction (from the third moments) towards the part's more spread-out end; zero for a symmetric part."""
    if not len(t):
        return None
    o = v.mean(axis=0)
    a, b, c = v[t[:, 0]] - o, v[t[:, 1]] - o, v[t[:, 2]] - o
    d = np.einsum("ij,ij->i", a, np.cross(b, c)) / 6.0
    vol = float(d.sum())
    if abs(vol) < 1e-9:
        return None
    mid = ((a + b + c) / 4.0 * d[:, None]).sum(axis=0) / vol
    s = sum(np.einsum("i,ij,ik->jk", d, p, q) for p in (a, b, c) for q in (a, b, c))
    s = (s + sum(np.einsum("i,ij,ik->jk", d, p, p) for p in (a, b, c))) / 20.0 / vol
    cov = s - np.outer(mid, mid)
    a, b, c, z = a - mid, b - mid, c - mid, np.broadcast_to(-mid, a.shape)
    q = (a + b + c + z) / 4.0  # a rule exact for third moments: the centre and four inner points of each tetrahedron
    third = -0.8 * np.einsum("i,ij,ij,ik->k", d, q, q, q)
    for p in (a, b, c, z):
        x = (a + b + c + z + 2.0 * p) / 6.0
        third = third + 0.45 * np.einsum("i,ij,ij,ik->k", d, x, x, x)
    return abs(vol), mid + o, cov, third / vol / max(float(np.trace(cov)), 1e-9)


def _spreads(cov: np.ndarray) -> np.ndarray:
    return np.sqrt(np.clip(np.linalg.eigvalsh((cov + cov.T) / 2), 0.0, None))


def _volume(f: dict) -> float:
    return float((f.get("numbers") or {}).get("overlap_volume_mm3", 0.0))


def _depth(f: dict) -> float | None:
    return (f.get("numbers") or {}).get("overlap_depth_mm")


def _is_clash(f: dict) -> bool:
    return f["check"] == "interference" and len(f["parts"]) == 2 and "overlap_volume_mm3" in (f.get("numbers") or {}) and not f.get("pose")


def _same_volume(f: dict, g: dict) -> bool:
    v, w = _volume(f), _volume(g)
    return abs(v - w) <= max(OVERLAP_TOL_MM3, OVERLAP_TOL * max(v, w))


def _equally_deep(f: dict, g: dict) -> bool:
    d, e = _depth(f), _depth(g)
    return abs(d - e) <= DEPTH_TOL_MM if d is not None and e is not None else _same_volume(f, g)


def alike(snap, findings: list[dict], shapes: Shapes | None = None) -> list[int]:
    """For each clash the number of its group: the same two shapes, in the same arrangement or its mirror
    image, equally deep."""
    shapes = shapes or Shapes(snap)
    groups: list[tuple] = []
    out = []
    for f in findings:
        a, b = f["parts"]
        pose = f.get("pose") or {}
        occ = snap.occurrences
        sig = shapes.pair(a, b, pose)
        tag = (f["severity"], json.dumps(pose, sort_keys=True), "" if sig is not None else (occ[a].component, occ[b].component, a, b))
        for i, (t, s, g) in enumerate(groups):
            if t == tag and _equally_deep(f, g) and _same(sig, s):
                out.append(i)
                break
        else:
            out.append(len(groups))
            groups.append((tag, sig, f))
    return out


def _same(p, q) -> bool:
    if p is None or q is None:
        return False
    (vp, lp, rp), (vq, lq, rq) = p, q
    return bool(np.all(np.abs(rp - rq) <= REACH_TOL_MM) and np.all(np.abs(vp - vq) <= SHAPE_TOL * np.maximum(vp, vq)) and np.all(np.abs(lp - lq) <= PLACE_TOL_MM + SHAPE_TOL / 4 * np.maximum(lp, lq)))


# what vendor files, copies and mirror images add to the number in a component's name
_EXTRAS = re.compile(r"\((?:mirror|\d+|w\.? ?hardware)\)|\bv\d+(?:\.\d+)*\b|\.(?:step|stp|f3d)\b|\b(?:assembly|assy|simple|gobilda|rev)\b", re.IGNORECASE)
_SIZE = re.compile(r"\d+(?:\.\d+)?(?:mm|cm|m|in|t|kg|rpm|deg|x|:1|%)?|m\d+|mm|rpm|id|od|x|and|to|with|flat", re.IGNORECASE)


def named_by_its_number(comp) -> bool:
    """Whether a component is named by its goBILDA or REV number and at most the vendor's own description of that
    part: "5203-2402-0014 assembly(Mirror)" is, "Lift on 1120-0015-0384 channel" is the team's own."""
    from jig.parts.library import lookup

    pn = comp.part_number
    if pn is None or pn.vendor not in VENDORS or not comp.name.strip().lower().removeprefix("gobilda ").startswith(pn.matched_text.lower()):
        return False
    rest = _EXTRAS.sub(" ", comp.name.lower().removeprefix("gobilda ")[len(pn.matched_text):])
    entry = lookup(pn.sku)
    known = set(re.findall(r"[a-z]+", f"{pn.description or ''} {pn.kind or ''} {entry.name if entry else ''} hole tooth bore series".lower()))
    return all(w in known or w.rstrip("s") in known or _SIZE.fullmatch(w) for w in re.findall(r"[a-z0-9.:%]+", rest) if w.strip(".:"))


def bought_assembly(snap, a: str, b: str) -> str | None:
    """The outermost occurrence of a bought part, named by its number, that holds both parts (or is one of them
    and holds the other), or None."""
    occ, comps = snap.occurrences, snap.components
    ub, found = set(_up(occ, b)), None
    for o in _up(occ, a):
        if o in ub and named_by_its_number(comps[occ[o].component]):
            found = o
    return found


def _up(occ, o) -> list[str]:
    out = []
    while o is not None:
        out.append(o)
        o = occ[o].parent
    return out


class Joints:
    """Which joints move which parts, to tell whether one can move two parts apart."""

    def __init__(self, snap) -> None:
        self.sides: list[set[str] | None] = []
        for j in snap.motion.joints:
            if j.type == "rigid" or not j.dofs:
                continue
            try:
                self.sides.append(set(snap.moved_by(j.name)))
            except Exception:  # noqa: BLE001 - suppressed, or in a closed loop: what it moves is not known
                self.sides.append(None)
            self.ends = [*getattr(self, "ends", []), (j.occurrence_one, j.occurrence_two)]
        self.occ = snap.occurrences

    def apart(self, a: str, b: str) -> bool:
        for side, ends in zip(self.sides, getattr(self, "ends", [])):
            if side is not None:
                if (a in side) != (b in side):
                    return True
            elif any(e in _up(self.occ, a) or e in _up(self.occ, b) for e in ends):
                return True
        return False


def finding_lines(snap, findings: list[dict], protect=()) -> list[dict]:
    """The lines for the findings, most serious first."""
    protect = set(protect)
    shapes, joints = Shapes(snap), Joints(snap)
    lines: list[dict] = []
    free, inside, worded = [], {}, {}
    for f in findings:
        if set(f["parts"]) & protect:
            lines.append(_line([f]))
        elif _is_clash(f):
            home = bought_assembly(snap, *f["parts"])
            if home is None or joints.apart(*f["parts"]):
                free.append(f)
            else:
                pn = snap.components[snap.occurrences[home].component].part_number
                inside.setdefault((pn.vendor, pn.sku), []).append((home, f))
        else:
            worded.setdefault((f["check"], f["severity"], f["summary"]), []).append(f)
    lines += [_line(fs) for fs in worded.values()]
    groups: dict[int, list[dict]] = {}
    for f, g in zip(free, alike(snap, free, shapes)):
        groups.setdefault(g, []).append(f)
    lines += [_line(fs, how) for fs, how in _along_axes(shapes, list(groups.values()))]
    for (vendor, sku), rows in inside.items():
        same: dict[int, list] = {}
        for row, g in zip(rows, alike(snap, [f for _, f in rows], shapes)):
            same.setdefault(g, []).append(row)
        lines += [_inside(vendor, sku, rs) for rs in same.values()]
    order = _order(findings)
    lines.sort(key=lambda x: (SEVERITY_RANK[x["severity"]], x["shallow"], x["hidden_involved"], min(order[i] for i in x["findings"])))
    return [{"line": i, **x} for i, x in enumerate(lines, 1)]


def _along_axes(shapes: Shapes, groups: list[list[dict]]) -> list[tuple[list[dict], str]]:
    """Groups of the same two components at other places along one axis, put together."""
    out: list[tuple[list[dict], str]] = []
    for fs in groups:
        for i, (gs, _) in enumerate(out):
            f, g = fs[0], gs[0]
            if f["severity"] == g["severity"] and _equally_deep(f, g) and _same_volume(f, g) and shapes.along(tuple(g["parts"]), tuple(f["parts"]), {}):
                out[i] = (gs + fs, "same parts, along one axis or mirrored")
                break
        else:
            out.append((list(fs), "same parts, same or mirrored arrangement"))
    return out


def _order(findings: list[dict]) -> dict[str, int]:
    """Each finding's place: the report's own ranking, but with the places its saved-pose clashes take given to them
    by shared volume. The report ranks a clash by its depth when that is known, else by its volume: two
    different units."""
    places = [i for i, f in enumerate(findings) if _is_clash(f)]
    out = {f["id"]: i for i, f in enumerate(findings)}
    for sev in SEVERITY_RANK:
        mine = [i for i in places if findings[i]["severity"] == sev]
        out.update({findings[k]["id"]: i for i, k in zip(mine, sorted(mine, key=lambda k: -round(_volume(findings[k]), 4)))})
    return out


def _shown(fs: list[dict]) -> dict:
    """What a line says of its findings, shown as the one with nothing hidden, then a known depth, then the first."""
    first = min(range(len(fs)), key=lambda i: (bool(fs[i]["hidden_involved"]), _depth(fs[i]) is None and _is_clash(fs[i]), i))
    f = fs[first]
    fs = [f, *(x for i, x in enumerate(fs) if i != first)]
    depths = [_depth(x) for x in fs]
    near = sorted({n for x in fs for n in x.get("approximate_parts") or []})
    return {**{k: f[k] for k in ("check", "severity", "confidence", "summary", "numbers", "limit", "pose", "picture") if k in f},
            **({"approximate": True, "approximate_parts": near} if any(x.get("approximate") for x in fs) else {}),
            "count": len(fs), "hidden_involved": bool(f["hidden_involved"]), "shallow": all(d is not None and d < SHALLOW_MM for d in depths),
            "findings": [x["id"] for x in fs],
            "places": [{"parts": x["parts"], "hidden": bool(x["hidden_involved"]), **({"overlap_depth_mm": d} if d is not None else {})} for x, d in zip(fs, depths)]}


def _line(fs: list[dict], how: str = "") -> dict:
    out = _shown(fs)
    hidden = sum(p["hidden"] for p in out["places"])
    text = out["summary"].rstrip()
    if len(fs) > 1:
        text += f" The same at {len(fs) - 1} more place{'s' if len(fs) > 2 else ''}{f' ({how})' if how else ''}" + (f"; {hidden} of the {len(fs)} have a hidden part." if hidden else ".")
    elif hidden and "(hidden)" not in text:
        text += " (One of the parts is hidden.)"
    return {**out, "summary": text}


def _inside(vendor: str, sku: str, rows: list[tuple[str, dict]]) -> dict:
    fs = sorted((f for _, f in rows), key=lambda f: (-(_depth(f) or 0.0), -_volume(f)))
    homes = sorted({h for h, _ in rows})
    n, big = len(fs), max(fs, key=_volume)
    known = [_depth(f) for f in fs if _depth(f) is not None]
    deep = f"up to {max(known):.2f} mm deep" if len(known) == n else f"up to {volume_text(_volume(big))}, depth not measured" + (f" for {n - len(known)} of them" if known else "")
    text = (f"Inside the bought part {vendor} {sku}{f' ({len(homes)} of them)' if len(homes) > 1 else ''}: {n} overlap{'s' if n > 1 else ''} between its own pieces, "
            f"{deep} ({fs[0]['names'][0]} and {fs[0]['names'][1]}). They come from how the part is drawn, unless its pieces were moved.")
    out = _shown(fs)
    return {**out, "severity": "warning", "summary": text,
            "numbers": {"largest_overlap_volume_mm3": _volume(big), **({"overlap_depth_mm": max(known)} if known else {})},
            "hidden_involved": all(f["hidden_involved"] for f in fs), "bought_part": homes,
            "severity_of_each": {s: sum(f["severity"] == s for f in fs) for s in SEVERITY_RANK if any(f["severity"] == s for f in fs)}}


def unknown_lines(unknowns: list[dict]) -> list[dict]:
    """The unknowns with the same wording as one line each, with a count and every place."""
    out: dict[tuple, list] = {}
    for u in unknowns:
        out.setdefault((u["check"], u["kind"], u["summary"], u.get("reason", "")), []).append(u)
    return [{"check": k[0], "kind": k[1], "summary": k[2], "reason": k[3], "count": len(us), "unknowns": [u["id"] for u in us],
             "places": [{"parts": u["parts"], "joints": u["joints"]} for u in us]} for k, us in out.items()]


def volume_text(v: float) -> str:
    """A shared volume with enough digits to be read: never 0.0 for one that is reported."""
    return f"{v:.1f} mm³" if v >= 0.05 else f"{v:.2g} mm³"


def depth_text(d: float) -> str:
    return f"{d:.2f} mm" if d >= 0.005 else f"{d:.1g} mm"


def read(snap, report, protect=()) -> dict:
    """{"about": what the lines are about, "findings": lines, "unknowns": lines} of a Report, or of a saved
    report's dict."""
    d = report if isinstance(report, dict) else {"findings": report.findings, "unknowns": report.unknowns}
    protect = set(protect) | {o for o in snap.occurrences if getattr(snap, "is_new", lambda _o: False)(o)}
    return {"about": ABOUT, "findings": finding_lines(snap, d["findings"], protect), "unknowns": unknown_lines(d["unknowns"])}
