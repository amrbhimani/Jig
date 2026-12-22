"""The lines a person reads: findings and unknowns with repeats folded together.

The report keeps every finding and every unknown. This is a second view of the same list, in which

- clashes between the same two shapes in the same or the mirrored arrangement are one line, with a
  count and every place;
- clashes between the pieces of one bought part (an assembly with a goBILDA or REV part number) are one
  line for that part, a note: they come from how the part is drawn;
- findings (and unknowns) worded the same are one line with a count;
- lines whose parts are all in view come before lines with a hidden part.

Which parts are alike, mirrored or bought is read from geometry, structure and part numbers, never from
the names a team gave. A clash with a part in `protect` (the audit's focus, new parts) always has a line
of its own, as found. Nothing is dropped: the lines' counts add up to the number of findings.

Needs only the snapshot and the findings, so a saved report can be read again without a new audit."""

from __future__ import annotations

import json

import numpy as np

from jig.audit.report import SEVERITY_RANK

SHAPE_TOL = 0.01  # two components are the same shape when volume and second moments agree this closely
PLACE_TOL_MM = 0.05  # and two arrangements are alike when the pair's overall sizes do
OVERLAP_TOL = 0.03  # and the shared volumes agree this closely (a part known only as a mesh is a little off)
OVERLAP_TOL_MM3 = 0.05
VENDORS = ("goBILDA", "REV")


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
            vol, c, s = m
            P = self.placement(o, pose)
            out.append((vol, P[:3, :3] @ c + P[:3, 3], P[:3, :3] @ s @ P[:3, :3].T, _spreads(s)))
        out.sort(key=lambda m: (round(m[0], 1), m[3].tolist()))
        (va, ca, sa, ea), (vb, cb, sb, eb) = out
        w = va / (va + vb)
        mid = w * ca + (1 - w) * cb
        both = w * (sa + np.outer(ca - mid, ca - mid)) + (1 - w) * (sb + np.outer(cb - mid, cb - mid))
        return np.array([va, vb]), np.concatenate([ea, eb, [np.linalg.norm(ca - cb)], _spreads(both)])


def _moments(v: np.ndarray, t: np.ndarray) -> tuple | None:
    """(volume, centre, covariance) of the solid inside a closed triangle mesh."""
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
    return abs(vol), mid + o, s - np.outer(mid, mid)


def _spreads(cov: np.ndarray) -> np.ndarray:
    return np.sqrt(np.clip(np.linalg.eigvalsh((cov + cov.T) / 2), 0.0, None))


def _volume(f: dict) -> float:
    return float((f.get("numbers") or {}).get("overlap_volume_mm3", 0.0))


def _is_clash(f: dict) -> bool:
    return f["check"] == "interference" and len(f["parts"]) == 2 and "overlap_volume_mm3" in (f.get("numbers") or {})


def alike(snap, findings: list[dict], shapes: Shapes | None = None) -> list[int]:
    """For each clash the number of its group: the same two shapes, in the same arrangement or its mirror
    image, in the same pose, sharing the same volume."""
    shapes = shapes or Shapes(snap)
    groups: list[tuple] = []
    out = []
    for f in findings:
        a, b = f["parts"]
        pose = f.get("pose") or {}
        occ = snap.occurrences
        sig = shapes.pair(a, b, pose)
        tag = (f["severity"], json.dumps(pose, sort_keys=True), "" if sig is not None else (occ[a].component, occ[b].component, a, b))
        v = _volume(f)
        for i, (t, s, w) in enumerate(groups):
            if t == tag and abs(v - w) <= max(OVERLAP_TOL_MM3, OVERLAP_TOL * max(v, w)) and _same(sig, s):
                out.append(i)
                break
        else:
            out.append(len(groups))
            groups.append((tag, sig, v))
    return out


def _same(p, q) -> bool:
    if p is None or q is None:
        return False
    (vp, lp), (vq, lq) = p, q
    return bool(np.all(np.abs(vp - vq) <= SHAPE_TOL * np.maximum(vp, vq)) and np.all(np.abs(lp - lq) <= PLACE_TOL_MM + SHAPE_TOL / 4 * np.maximum(lp, lq)))


def bought_assembly(snap, a: str, b: str) -> str | None:
    """The outermost occurrence with a goBILDA or REV part number that holds both parts (or is one of
    them and holds the other), or None."""
    occ, comps = snap.occurrences, snap.components

    def up(o):
        out = []
        while o is not None:
            out.append(o)
            o = occ[o].parent
        return out

    ua, ub = up(a), set(up(b))
    found = None
    for o in ua:
        pn = comps[occ[o].component].part_number
        if o in ub and pn is not None and pn.vendor in VENDORS:
            found = o
    return found


def finding_lines(snap, findings: list[dict], protect=()) -> list[dict]:
    """The lines for the findings, most serious first."""
    protect = set(protect)
    lines: list[dict] = []
    free, inside, worded = [], {}, {}
    for f in findings:
        if set(f["parts"]) & protect:
            lines.append(_line([f]))
        elif _is_clash(f):
            home = bought_assembly(snap, *f["parts"])
            if home is None:
                free.append(f)
            else:
                pn = snap.components[snap.occurrences[home].component].part_number
                inside.setdefault((pn.vendor, pn.sku), []).append((home, f))
        else:
            worded.setdefault((f["check"], f["severity"], f["summary"]), []).append(f)
    for fs in worded.values():
        lines.append(_line(fs))
    groups: dict[int, list[dict]] = {}
    for f, g in zip(free, alike(snap, free)):
        groups.setdefault(g, []).append(f)
    for fs in groups.values():
        lines.append(_line(fs, "same parts, same or mirrored arrangement"))
    for (vendor, sku), rows in inside.items():
        lines.append(_inside(snap, vendor, sku, rows))
    order = {f["id"]: i for i, f in enumerate(findings)}  # the report's own ranking, within each severity
    lines.sort(key=lambda x: (SEVERITY_RANK[x["severity"]], x["hidden_involved"], min(order[i] for i in x["findings"])))
    for i, x in enumerate(lines, 1):
        lines[i - 1] = {"line": i, **x}
    return lines


def _line(fs: list[dict], how: str = "") -> dict:
    # shown as the one with nothing hidden, then a measured depth, then the order of the report
    first = min(range(len(fs)), key=lambda i: (bool(fs[i]["hidden_involved"]), "overlap_depth_mm" not in fs[i]["numbers"] and _is_clash(fs[i]), i))
    f = fs[first]
    fs = [f, *(x for i, x in enumerate(fs) if i != first)]
    hidden = sum(bool(x["hidden_involved"]) for x in fs)
    text = f["summary"].rstrip()
    if len(fs) > 1:
        text += f" The same at {len(fs) - 1} more place{'s' if len(fs) > 2 else ''}{f' ({how})' if how else ''}" + (f"; {hidden} of the {len(fs)} have a hidden part." if hidden else ".")
    elif hidden and "(hidden)" not in text:
        text += " (One of the parts is hidden.)"
    keep = {k: f[k] for k in ("check", "severity", "confidence", "summary", "numbers", "limit", "pose", "picture") if k in f}
    return {**keep, "summary": text, "count": len(fs), "hidden_involved": bool(f["hidden_involved"]), "findings": [x["id"] for x in fs],
            "places": [{"parts": x["parts"], "hidden": bool(x["hidden_involved"])} for x in fs]}


def _inside(snap, vendor: str, sku: str, rows: list[tuple[str, dict]]) -> dict:
    fs = sorted((f for _, f in rows), key=lambda f: -_volume(f))
    homes = sorted({h for h, _ in rows})
    big = fs[0]
    n = len(fs)
    text = (f"Inside the bought part {vendor} {sku}{f' ({len(homes)} of them)' if len(homes) > 1 else ''}: {n} overlap{'s' if n > 1 else ''} between its own pieces, "
            f"the largest {volume_text(_volume(big))} ({big['names'][0]} and {big['names'][1]}). They come from how the part is drawn, unless its pieces were moved.")
    return {"check": "interference", "severity": "note", "confidence": big["confidence"], "summary": text,
            "numbers": {"largest_overlap_volume_mm3": _volume(big)}, "limit": {}, "pose": big.get("pose") or {}, "picture": big.get("picture"),
            "count": n, "hidden_involved": all(f["hidden_involved"] for f in fs), "findings": [f["id"] for f in fs],
            "severity_of_each": {s: sum(f["severity"] == s for f in fs) for s in SEVERITY_RANK if any(f["severity"] == s for f in fs)},
            "places": [{"parts": f["parts"], "hidden": bool(f["hidden_involved"])} for f in fs], "bought_part": homes}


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


def read(snap, report, protect=()) -> dict:
    """{"findings": lines, "unknowns": lines} of a Report, or of a saved report's dict."""
    d = report if isinstance(report, dict) else {"findings": report.findings, "unknowns": report.unknowns}
    protect = set(protect) | {o for o in snap.occurrences if getattr(snap, "is_new", lambda _o: False)(o)}
    return {"findings": finding_lines(snap, d["findings"], protect), "unknowns": unknown_lines(d["unknowns"])}
