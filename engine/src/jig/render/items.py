"""What a picture is drawn from: a list of items, each a shape, a file or a mesh."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from jig.core import JigError
from jig.render.mesh import Mesh, load_shape, load_stl, tessellate

PALETTE = ["#e8743b", "#3b7de8", "#2fa36b", "#c44fd0", "#d9b02c", "#1fb5c4", "#e04b6a",
           "#6b7a8f"]
CONTEXT_GREY = "#b9bec6"


@dataclass
class Item:
    """One thing to draw.

    geom: a build123d shape, a path to .brep/.step/.stl, a `Mesh`, or a snapshot part (an object
        with `full()` -> Mesh, `level_for(cell_mm)`, `picture(level)` -> Mesh and `closed`, as
        `jig.render.robot.SnapshotPart`), whose lighter picture meshes `mesh(cell_mm=)` can use.
    placement: optional 4x4 row-major matrix, part frame to robot frame (mm).
    """

    geom: Any
    name: str = ""
    color: Any = None
    opacity: float = 1.0
    placement: Any = None
    hidden: bool = False  # hidden in the CAD's saved view (still on the robot): drawn hatched
    group: str = ""  # subsystem or material, for colouring and legends
    ref: str = ""  # caller's id for it (a snapshot occurrence id)
    _shape: Any = None
    _mesh: Mesh | None = None
    _lods: dict | None = None

    @property
    def closed(self) -> bool:
        """The part's mesh is closed and outward-facing: its back faces need not be drawn."""
        return bool(getattr(self.geom, "closed", False))

    @property
    def shape(self):
        """The exact shape, placed; None for raw meshes."""
        if self._shape is None and not isinstance(self.geom, Mesh) and not hasattr(self.geom, "full"):
            g = self.geom
            if isinstance(g, (str, Path)):
                if Path(g).suffix.lower() == ".stl":
                    return None
                g = load_shape(g)
            if self.placement is not None:
                g = _place_shape(g, self.placement)
            self._shape = g
        return self._shape

    def fit_points(self) -> np.ndarray:
        """Points whose extremes in every direction are the drawn mesh's own (for framing): a
        snapshot part's convex-hull points when it has them, else the mesh's vertices."""
        g = self.geom
        hull = g.hull() if hasattr(g, "hull") else None
        if hull is None:
            return self.mesh().vertices
        if self.placement is None:
            return hull
        p = np.asarray(self.placement, float)
        return hull @ p[:3, :3].T + p[:3, 3]

    def mesh(self, tolerance_mm: float | None = None, *, cell_mm: float | None = None) -> Mesh:
        """The mesh to draw, placed. cell_mm: the largest detail that may be dropped (from the
        picture's scale); a snapshot part then gives its lighter picture mesh where one is fine
        enough, else the full coarse mesh."""
        g = self.geom
        if cell_mm is not None and hasattr(g, "picture"):
            k = g.level_for(cell_mm)
            if k is not None:
                self._lods = self._lods if self._lods is not None else {}
                m = self._lods.get(k)
                if m is None:
                    base = g.picture(k)
                    if base is not None:
                        m = base.transformed(self.placement) if self.placement is not None else base
                        self._lods[k] = m
                if m is not None:
                    return m
        if self._mesh is None:
            if hasattr(g, "full"):
                g = g.full()
            if isinstance(g, Mesh):
                m = g
            elif isinstance(g, (str, Path)) and Path(g).suffix.lower() == ".stl":
                m = load_stl(g)
            else:
                m = None
            if m is not None:
                self._mesh = m.transformed(self.placement) if self.placement is not None else m
            else:
                self._mesh = tessellate(self.shape, tolerance_mm)
        return self._mesh

    def rgb(self, default: str) -> np.ndarray:
        return parse_color(self.color if self.color is not None else default)

    @property
    def short_name(self) -> str:
        """The name without a trailing '(hidden)' marker or an instance suffix like ':2'."""
        n = HIDDEN_MARK.sub("", self.name).strip()
        return re.sub(r":\d+$", "", n)


HIDDEN_MARK = re.compile(r"\s*\(hidden[^)]*\)\s*$", re.IGNORECASE)
HIDDEN_WORDS = "hidden in CAD"


def _place_shape(shape, matrix):
    import build123d as bd
    from OCP.gp import gp_Trsf

    m = np.asarray(matrix, dtype=np.float64).reshape(4, 4)
    t = gp_Trsf()
    t.SetValues(*m[0], *m[1], *m[2])
    return shape.moved(bd.Location(t))


def parse_color(c) -> np.ndarray:
    """'#rrggbb', a colour name, or an RGB tuple (0..1 or 0..255) to RGB floats 0..1."""
    if isinstance(c, str):
        from PIL import ImageColor

        try:
            return np.array(ImageColor.getrgb(c)[:3], dtype=np.float64) / 255
        except ValueError as err:
            raise JigError("bad_color", f"unknown colour {c!r}", color=c) from err
    arr = np.asarray(c, dtype=np.float64).reshape(-1)[:3]
    return arr / 255 if arr.max() > 1 else arr


def as_items(things) -> list[Item]:
    """Accept one thing or a list: Item, shape, path, Mesh, or dict with keys
    geom/shape/mesh/path, name, color, opacity, placement, hidden, group.
    A name ending in "(hidden)" (as jig.audit labels parts) also marks the item hidden."""
    if things is None:
        return []
    if isinstance(things, (Item, Mesh, str, Path, dict)) or hasattr(things, "wrapped"):
        things = [things]
    out = []
    for i, t in enumerate(things):
        if isinstance(t, Item):
            out.append(t)
        elif isinstance(t, dict):
            geom = next((t[k] for k in ("geom", "shape", "mesh", "path") if k in t), None)
            if geom is None:
                raise JigError("bad_item", "an item needs one of geom, shape, mesh or path",
                               index=i, keys=sorted(t))
            out.append(Item(geom, t.get("name", ""), t.get("color"), t.get("opacity", 1.0),
                            t.get("placement"), bool(t.get("hidden", False)),
                            str(t.get("group", "") or ""), str(t.get("ref", "") or "")))
        else:
            name = Path(t).stem if isinstance(t, (str, Path)) else getattr(t, "label", "") or ""
            out.append(Item(t, name))
    for i, it in enumerate(out):
        if not it.name:
            it.name = f"part{i + 1}"
        if HIDDEN_MARK.search(it.name):  # jig.audit marks hidden parts "Name (hidden)"
            it.hidden = True
    return out
