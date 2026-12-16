"""Grouping holes into patterns, so a drawing gives one callout per pattern
("H1 to H15: 15 x dia 4.4 on an 8 mm grid") instead of one per hole."""

from __future__ import annotations

import re

import numpy as np

from jig.render.raster import unit

MIN_PATTERN = 3  # fewer holes than this are labelled one by one


def _id_num(hid: str) -> tuple[str, int]:
    m = re.match(r"^(.*?)(\d+)$", str(hid))
    return (m.group(1), int(m.group(2))) if m else (str(hid), -1)


def id_ranges(ids: list[str]) -> str:
    """'H1 to H15', or 'H1 to H5, H8 to H12, H20' when the numbers have gaps."""
    nums = sorted((_id_num(i) for i in ids), key=lambda t: (t[0], t[1]))
    if any(n < 0 for _, n in nums):
        return ", ".join(ids)
    runs: list[list[tuple[str, int]]] = []
    for p, n in nums:
        if runs and runs[-1][-1][0] == p and runs[-1][-1][1] == n - 1:
            runs[-1].append((p, n))
        else:
            runs.append([(p, n)])
    parts = []
    for r in runs:
        a, b = r[0], r[-1]
        if len(r) == 1:
            parts.append(f"{a[0]}{a[1]}")
        elif len(r) == 2:
            parts.append(f"{a[0]}{a[1]}, {b[0]}{b[1]}")
        else:
            parts.append(f"{a[0]}{a[1]} to {b[0]}{b[1]}")
    return ", ".join(parts)


def _dia(v: float) -> str:
    return f"{v:.1f}" if abs(v - round(v, 1)) < 1e-6 else f"{v:.2f}"


def _fmt(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".") if abs(v - round(v, 1)) < 1e-6 else f"{v:.2f}"


def _a(v: float) -> str:
    """'an' before numbers said with a vowel sound (8, 11, 18, 80...), else 'a'."""
    s = _fmt(v)
    return "an" if s.startswith(("8", "11.", "18.")) or s in ("11", "18") else "a"


def hole_patterns(holes: list[dict], tol_ratio: float = 0.02) -> list[dict]:
    """Group holes that form a regular pattern: same diameter, parallel axes, and joined to
    each other at one pitch (a row or a grid). Returns one dict per group, singles included:

    {"ids", "holes", "diameter_mm", "axis", "pitch_mm" (None for one hole), "kind"
     ("single" | "row" | "grid" | "set"), "counts" (holes per direction for a full grid),
     "text"}  sorted by the first hole's position in the list given."""
    order = {id(h): i for i, h in enumerate(holes)}
    by_size: dict[tuple, list[dict]] = {}
    for h in holes:
        ax = unit(np.asarray(h.get("axis", (0, 0, 1)), float))
        if ax[np.argmax(np.abs(ax))] < 0:
            ax = -ax
        key = (h.get("part"), round(float(h["diameter_mm"]), 2), *np.round(ax, 3))
        by_size.setdefault(key, []).append(h)
    groups = []
    for key, hs in by_size.items():
        ax = np.array(key[2:], float)
        pts = np.array([h["center_mm"] for h in hs], float)
        n = len(hs)
        if n < MIN_PATTERN:
            groups += [_group([h], ax, None) for h in hs]
            continue
        # project into the plane square to the axis; ignore depth along the axis
        p = pts - np.outer(pts @ ax, ax)
        d = np.linalg.norm(p[:, None] - p[None], axis=2)
        np.fill_diagonal(d, np.inf)
        pitch = float(np.median(d.min(axis=1)))
        near = np.abs(d - pitch) <= tol_ratio * pitch + 1e-3
        comp = -np.ones(n, int)  # connected components through pitch-length links
        for s in range(n):
            if comp[s] >= 0:
                continue
            comp[s] = s
            stack = [s]
            while stack:
                k = stack.pop()
                for j in np.flatnonzero(near[k] & (comp < 0)):
                    comp[j] = s
                    stack.append(j)
        for c in np.unique(comp):
            idx = np.flatnonzero(comp == c)
            if len(idx) < MIN_PATTERN:
                groups += [_group([hs[i]], ax, None) for i in idx]
            else:
                groups.append(_group([hs[i] for i in idx], ax, pitch, p[idx]))
    groups.sort(key=lambda g: order[id(g["holes"][0])])
    return groups


def _group(hs: list[dict], ax, pitch, flat=None) -> dict:
    ids = [h["id"] for h in hs]
    dia = float(hs[0]["diameter_mm"])
    g = {"ids": ids, "holes": hs, "diameter_mm": dia, "axis": ax.tolist(), "pitch_mm": pitch,
         "kind": "single", "counts": None}
    if len(hs) == 1:
        g["text"] = f"{ids[0]} dia {_dia(dia)}"
        return g
    # row or grid: count distinct positions along the two in-plane directions of the links
    c = flat - flat.mean(axis=0)
    _u, s, vt = np.linalg.svd(c, full_matrices=False)
    coords = c @ vt[:2].T
    cols = len(np.unique(np.round(coords[:, 0] / pitch)))
    rows = len(np.unique(np.round(coords[:, 1] / pitch))) if s[1] > 1e-6 * max(s[0], 1) else 1
    if rows == 1 or cols == 1:
        g["kind"], g["counts"] = "row", [len(hs)]
        where = f"in a row at {_fmt(pitch)} mm pitch"
    elif rows * cols == len(hs):
        g["kind"], g["counts"] = "grid", sorted([cols, rows], reverse=True)
        where = f"on {_a(pitch)} {_fmt(pitch)} mm grid ({g['counts'][0]} x {g['counts'][1]})"
    else:
        g["kind"] = "set"
        where = f"on {_a(pitch)} {_fmt(pitch)} mm grid"
    g["text"] = f"{id_ranges(ids)}: {len(hs)} x dia {_dia(dia)} {where}"
    return g
