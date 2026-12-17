"""CPU z-buffer rasteriser in numpy: orthographic camera, smooth shading, feature edges.

No GPU, no display, no VTK. Triangles are expanded into candidate pixels in vectorised
chunks, depth-tested with `np.minimum.at`, then shaded once per pixel. Pictures are drawn
at `ssaa` times the final size and box-filtered down, which smooths edges and lines.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from jig.render.mesh import Mesh

CHUNK_FRAGMENTS = 1 << 20  # caps temporary memory at roughly 100 MB per chunk


def unit(v) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v)
    return v / n if n else v


@dataclass
class Camera:
    """Orthographic camera. `direction` points from the eye into the scene."""

    direction: np.ndarray
    up: np.ndarray = field(default_factory=lambda: np.array([0.0, 0.0, 1.0]))

    def __post_init__(self) -> None:
        d = unit(self.direction)
        u = np.asarray(self.up, dtype=np.float64)
        r = np.cross(d, u)
        if np.linalg.norm(r) < 1e-9:  # looking straight along `up`: pick another up
            r = np.cross(d, [0.0, 1.0, 0.0] if abs(d[1]) < 0.9 else [1.0, 0.0, 0.0])
        r = unit(r)
        self.direction, self.right, self.up = d, r, np.cross(r, d)
        self.basis = np.stack([self.right, self.up, self.direction])  # rows: x, y, depth

    def project(self, points: np.ndarray) -> np.ndarray:
        """World (.., 3) to camera (.., 3): x right, y up, depth into the scene (mm)."""
        return np.asarray(points) @ self.basis.T


VIEWS = {
    "iso": Camera(np.array([-1.0, 1.0, -1.0])),
    "front": Camera(np.array([0.0, 1.0, 0.0])),
    "top": Camera(np.array([0.0, 0.0, -1.0]), np.array([0.0, 1.0, 0.0])),
    "right": Camera(np.array([-1.0, 0.0, 0.0])),
    "back": Camera(np.array([0.0, -1.0, 0.0])),
    "left": Camera(np.array([1.0, 0.0, 0.0])),
    "bottom": Camera(np.array([0.0, 0.0, 1.0]), np.array([0.0, -1.0, 0.0])),
}


@dataclass
class Frame:
    """Maps camera mm to pixels: px = (x - cx) * scale + W/2, py = H/2 - (y - cy) * scale."""

    cx: float
    cy: float
    scale: float  # px per mm
    width: int
    height: int

    def to_px(self, cam_xy: np.ndarray) -> np.ndarray:
        cam_xy = np.asarray(cam_xy, dtype=np.float64)
        out = np.empty(cam_xy.shape[:-1] + (2,))
        out[..., 0] = (cam_xy[..., 0] - self.cx) * self.scale + self.width / 2
        out[..., 1] = self.height / 2 - (cam_xy[..., 1] - self.cy) * self.scale
        return out

    def scaled(self, k: float) -> Frame:
        return Frame(self.cx, self.cy, self.scale * k, round(self.width * k),
                     round(self.height * k))


def fit_frame(cam_pts: np.ndarray, width: int, height: int, margin_px: float = 24) -> Frame:
    """Frame that fits camera-space points (.., 2+) inside the picture with a margin."""
    lo, hi = cam_pts[:, :2].min(axis=0), cam_pts[:, :2].max(axis=0)
    span = np.maximum(hi - lo, 1e-6)
    scale = min((width - 2 * margin_px) / span[0], (height - 2 * margin_px) / span[1])
    c = (lo + hi) / 2
    return Frame(float(c[0]), float(c[1]), float(scale), width, height)


@dataclass
class Layer:
    """One drawable: a world-space mesh with colour (RGB 0..1), opacity and edge style."""

    mesh: Mesh
    color: np.ndarray
    opacity: float = 1.0
    edge_color: tuple[float, float, float] | None = (0.12, 0.13, 0.15)
    edge_opacity: float = 1.0
    hatch: bool = False  # diagonal light stripes: a part hidden in the CAD's saved view
    cull_back: bool = False  # closed, outward-facing mesh: faces turned away are never seen

    def __post_init__(self) -> None:
        self.color = np.asarray(self.color, dtype=np.float64)
        dark = float(self.color @ np.array([0.299, 0.587, 0.114])) < 0.3
        if dark and self.edge_color == (0.12, 0.13, 0.15):  # dark part: light edges
            self.edge_color = (0.72, 0.74, 0.78)


@dataclass
class Raster:
    color: np.ndarray  # (H, W, 3) float 0..1
    depth: np.ndarray  # (H, W) camera depth, inf where empty (nearest opaque surface)
    frame: Frame
    camera: Camera
    owner: np.ndarray  # (H, W) index into the layer list of the nearest opaque layer, -1 = none
    ink: np.ndarray  # (H, W) bool, where edges were drawn
    ghost_owner: np.ndarray | None = None  # (H, W) nearest see-through layer in front, -1 = none


def _chunks(counts: np.ndarray, limit: int):
    """Split a run of items into consecutive groups whose counts sum to at most `limit`
    (a single item larger than the limit forms its own group)."""
    cum = np.cumsum(counts)
    s = 0
    while s < len(counts):
        base = cum[s - 1] if s > 0 else 0
        e = max(int(np.searchsorted(cum, base + limit, side="right")), s + 1)
        yield s, e
        s = e


def _rasterize(sv: np.ndarray, tris: np.ndarray, w: int, h: int,
               keep=None) -> tuple[np.ndarray, np.ndarray]:
    """Nearest triangle per pixel. sv: (N, 3) pixel x, pixel y, depth. Returns (tid, zbuf).

    Scanline spans: each triangle is cut into pixel rows, each row into its exact covered
    pixel run, so the work is proportional to covered pixels (not bounding boxes).
    `keep(px, py, z) -> bool mask` can drop fragments (clip planes)."""
    zbuf = np.full(w * h, np.inf, dtype=np.float32)  # float32: ample for mm-scale depths
    tid = np.full(w * h, -1, dtype=np.int32)
    if len(tris) == 0:
        return tid.reshape(h, w), zbuf.reshape(h, w)
    a, b, c = sv[tris[:, 0]], sv[tris[:, 1]], sv[tris[:, 2]]
    ys = np.stack([a[:, 1], b[:, 1], c[:, 1]], axis=1)
    xs = np.stack([a[:, 0], b[:, 0], c[:, 0]], axis=1)
    y0 = np.clip(np.ceil(ys.min(axis=1) - 0.5), 0, h).astype(np.int64)
    y1 = np.clip(np.floor(ys.max(axis=1) - 0.5), -1, h - 1).astype(np.int64)
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    onscreen = (xs.max(axis=1) >= 0) & (xs.min(axis=1) <= w)
    ok = (y1 >= y0) & (np.abs(det) > 1e-12) & onscreen
    idx = np.flatnonzero(ok)
    if len(idx) == 0:
        return tid.reshape(h, w), zbuf.reshape(h, w)
    sd = np.where(ok, det, 1.0)
    dzdx = ((b[:, 2] - a[:, 2]) * (c[:, 1] - a[:, 1]) - (c[:, 2] - a[:, 2]) * (b[:, 1] - a[:, 1])) / sd
    dzdy = ((c[:, 2] - a[:, 2]) * (b[:, 0] - a[:, 0]) - (b[:, 2] - a[:, 2]) * (c[:, 0] - a[:, 0])) / sd
    edges = [(a, b), (b, c), (c, a)]
    nrows = (y1 - y0 + 1)[idx]
    for rs, re_ in _chunks(nrows, CHUNK_FRAGMENTS):
        ti, nr = idx[rs:re_], nrows[rs:re_]
        rt = np.repeat(ti, nr)
        ry = y0[rt] + (np.arange(int(nr.sum())) - np.repeat(np.cumsum(nr) - nr, nr))
        yc = ry + 0.5
        xmin = np.full(len(rt), np.inf)
        xmax = np.full(len(rt), -np.inf)
        for p, q in edges:
            py_, qy_ = p[rt, 1], q[rt, 1]
            dy = qy_ - py_
            with np.errstate(divide="ignore", invalid="ignore"):
                tt = (yc - py_) / dy
            hit = (dy != 0) & (tt >= -1e-9) & (tt <= 1 + 1e-9)
            x = p[rt, 0] + np.clip(tt, 0, 1) * (q[rt, 0] - p[rt, 0])
            xmin = np.where(hit, np.minimum(xmin, x), xmin)
            xmax = np.where(hit, np.maximum(xmax, x), xmax)
        good = np.isfinite(xmin)
        xl = np.clip(np.ceil(np.where(good, xmin, 0) - 0.5 - 1e-7), 0, w).astype(np.int64)
        xr = np.clip(np.floor(np.where(good, xmax, -1) - 0.5 + 1e-7), -1, w - 1).astype(np.int64)
        cnt = np.where(good, np.maximum(xr - xl + 1, 0), 0)
        for fs, fe in _chunks(cnt, CHUNK_FRAGMENTS):
            c_ = cnt[fs:fe]
            n = int(c_.sum())
            if n == 0:
                continue
            row = np.repeat(np.arange(fs, fe), c_)
            px = xl[row] + (np.arange(n) - np.repeat(np.cumsum(c_) - c_, c_))
            py = ry[row]
            t = rt[row]
            fx, fy = px + 0.5, py + 0.5
            z = a[t, 2] + dzdx[t] * (fx - a[t, 0]) + dzdy[t] * (fy - a[t, 1])
            pix = py * w + px
            if keep is not None:
                k = keep(fx, fy, z)
                pix, z, t = pix[k], z[k], t[k]
            z = z.astype(np.float32)
            np.minimum.at(zbuf, pix, z)
            win = z <= zbuf[pix]
            tid[pix[win]] = t[win]
    return tid.reshape(h, w), zbuf.reshape(h, w)


LIGHT = unit([-0.45, 0.55, -1.0])  # camera space, pointing towards the light
FILL = unit([0.6, -0.2, -0.8])
HALF = unit(LIGHT + np.array([0.0, 0.0, -1.0]))


def _shade(sv, tris, normals, colors, tid, camera: Camera, back_color=None):
    """Smooth shading of the pixels covered by `tid`, in bounded chunks.

    Returns (flat pixel indices, (P, 3) float32 colours, flat triangle ids)."""
    _h, w = tid.shape
    flat = np.flatnonzero(tid.reshape(-1) >= 0)
    t_all = tid.reshape(-1)[flat]
    out = np.zeros((len(flat), 3), np.float32)
    if len(flat) == 0:
        return flat, out, t_all
    # Barycentric weights are affine in pixel position: l = A x + B y + C per triangle.
    a, b, c = sv[tris[:, 0]], sv[tris[:, 1]], sv[tris[:, 2]]
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    det = np.where(det == 0, 1e-12, det)
    a1, b1 = (c[:, 1] - a[:, 1]) / det, -(c[:, 0] - a[:, 0]) / det
    c1 = -(a1 * a[:, 0] + b1 * a[:, 1])
    a2, b2 = -(b[:, 1] - a[:, 1]) / det, (b[:, 0] - a[:, 0]) / det
    c2 = -(a2 * a[:, 0] + b2 * a[:, 1])
    coef_all = np.stack([a1, b1, c1, a2, b2, c2], axis=1).astype(np.float32)
    cam_n = (normals @ camera.basis.T).astype(np.float32)
    col_all = np.asarray(colors, np.float32)
    lit = np.stack([LIGHT, FILL, HALF], axis=1).astype(np.float32)
    back_all = det > 0  # front faces wind clockwise in pixel space (y down)
    step = CHUNK_FRAGMENTS
    for s in range(0, len(flat), step):
        f = flat[s:s + step]
        t = t_all[s:s + step]
        fy = (f // w).astype(np.float32) + 0.5
        fx = (f % w).astype(np.float32) + 0.5
        coef = coef_all[t]
        l1 = np.clip(coef[:, 0] * fx + coef[:, 1] * fy + coef[:, 2], 0, 1)
        l2 = np.clip(coef[:, 3] * fx + coef[:, 4] * fy + coef[:, 5], 0, 1)
        l0 = np.clip(1 - l1 - l2, 0, 1)
        tv = tris[t]
        n = (l0[:, None] * cam_n[tv[:, 0]] + l1[:, None] * cam_n[tv[:, 1]]
             + l2[:, None] * cam_n[tv[:, 2]])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        n *= np.where(n[:, 2:3] > 0, -1.0, 1.0).astype(np.float32)  # two-sided lighting
        d = np.clip(n @ lit, 0, None)
        sp = d[:, 2:3] * d[:, 2:3]
        sp *= sp
        sp *= sp
        sp = sp * sp * sp  # ** 48: a tight highlight, cheaper than pow
        shade = col_all[t] * (0.32 + 0.58 * d[:, 0:1] + 0.18 * d[:, 1:2]) + 0.22 * sp
        if isinstance(back_color, str):  # "layer": inside of a cut in the part's own colour
            b = back_all[t]
            shade[b] = col_all[t][b] * 0.5 + 0.06
        elif back_color is not None:
            shade[back_all[t]] = back_color
        out[s:s + step] = np.clip(shade, 0, 1)
    return flat, out, t_all


def _clip_segments(p: np.ndarray, z: np.ndarray, w: int, h: int):
    """Liang-Barsky clip of pixel segments p (K, 2, 2) with depths z (K, 2) to the picture."""
    p0, d = p[:, 0], p[:, 1] - p[:, 0]
    t0, t1 = np.zeros(len(p)), np.ones(len(p))
    for k, lo, hi in ((0, -1.0, w + 1.0), (1, -1.0, h + 1.0)):
        dk = d[:, k]
        with np.errstate(divide="ignore", invalid="ignore"):
            ta, tb = (lo - p0[:, k]) / dk, (hi - p0[:, k]) / dk
        tmin, tmax = np.minimum(ta, tb), np.maximum(ta, tb)
        par = dk == 0
        inside = (p0[:, k] >= lo) & (p0[:, k] <= hi)
        t0 = np.where(par, np.where(inside, t0, 2.0), np.maximum(t0, tmin))
        t1 = np.where(par, np.where(inside, t1, -1.0), np.minimum(t1, tmax))
    keep = t0 <= t1
    t0, t1, p0, d = t0[keep], t1[keep], p0[keep], d[keep]
    zk = z[keep]
    dz = zk[:, 1] - zk[:, 0]
    pc = np.stack([p0 + d * t0[:, None], p0 + d * t1[:, None]], axis=1)
    zc = np.stack([zk[:, 0] + dz * t0, zk[:, 0] + dz * t1], axis=1)
    return pc, zc


def _edge_mask(segs_cam: np.ndarray, frame: Frame, zbuf: np.ndarray, width_px: float,
               tol_mm: float) -> np.ndarray:
    """Boolean mask of visible edge pixels. segs_cam: (K, 2, 3) camera-space segments.

    Each segment is sampled every half pixel; a sample is visible unless the z-buffer holds
    a surface more than `tol_mm` in front of it."""
    h, w = zbuf.shape
    mask = np.zeros((h, w), dtype=bool)
    if len(segs_cam) == 0:
        return mask
    p, zs = _clip_segments(frame.to_px(segs_cam[..., :2]), segs_cam[..., 2], w, h)
    cnt_all = np.ceil(np.linalg.norm(p[:, 1] - p[:, 0], axis=1) / 0.5).astype(np.int64) + 1
    for a, b in _chunks(cnt_all, CHUNK_FRAGMENTS):
        cnt = cnt_all[a:b]
        seg = np.repeat(np.arange(a, b), cnt)
        first = np.repeat(np.cumsum(cnt) - cnt, cnt)
        s = (np.arange(int(cnt.sum())) - first) / np.maximum(cnt_all[seg] - 1, 1)
        xy = p[seg, 0] + (p[seg, 1] - p[seg, 0]) * s[:, None]
        z = zs[seg, 0] + (zs[seg, 1] - zs[seg, 0]) * s
        ix, iy = np.floor(xy[:, 0]).astype(np.int64), np.floor(xy[:, 1]).astype(np.int64)
        ok = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
        ix, iy, z = ix[ok], iy[ok], z[ok]
        vis = z <= zbuf[iy, ix] + tol_mm  # not behind the nearest surface at this pixel
        mask[iy[vis], ix[vis]] = True
    return dilate(mask, width_px)


def dilate(mask: np.ndarray, width_px: float) -> np.ndarray:
    r = max(round(width_px) - 1, 0)
    if r == 0:
        return mask
    out = mask.copy()
    h, w = mask.shape
    for dy in range(-((r + 1) // 2), r // 2 + 1):
        for dx in range(-((r + 1) // 2), r // 2 + 1):
            if dx == 0 and dy == 0:
                continue
            ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
            xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
            out[yd, xd] |= mask[ys, xs]
    return out


def _merge(layers: list[Layer]):
    verts, tris, normals, colors, owner = [], [], [], [], []
    off = 0
    for i, layer in enumerate(layers):
        m = layer.mesh
        verts.append(m.vertices)
        normals.append(m.normals)
        tris.append(m.triangles + off)
        colors.append(np.broadcast_to(layer.color, (len(m.triangles), 3)))
        owner.append(np.full(len(m.triangles), i))
        off += len(m.vertices)
    cat = (lambda xs, shape: np.concatenate(xs) if xs else np.zeros(shape))
    return (cat(verts, (0, 3)), cat(tris, (0, 3)).astype(np.int64), cat(normals, (0, 3)),
            cat(colors, (0, 3)), cat(owner, (0,)).astype(np.int64))


def _hatch(img: np.ndarray, mask: np.ndarray, period: float, width: float) -> None:
    """Light diagonal stripes over the masked pixels (hidden parts)."""
    yy, xx = np.nonzero(mask)
    on = ((xx - yy) % period) < width
    yy, xx = yy[on], xx[on]
    img[yy, xx] = img[yy, xx] * 0.35 + 0.65


def merge_layers(layers: list[Layer]) -> dict:
    """The layers' meshes joined once, for drawing several views of the same layers (pass as
    `render(merged=)`; read only, so views drawn in parallel can share it)."""
    opaque = [ly for ly in layers if ly.opacity >= 0.999]
    ghosts = [ly for ly in layers if ly.opacity < 0.999]
    styles: dict[tuple, list[np.ndarray]] = {}
    for ly in layers:  # one edge mask per edge style, not per layer
        if ly.edge_color is None or len(ly.mesh.triangles) == 0:
            continue
        a = ly.edge_opacity * (ly.opacity if ly.opacity < 0.999 else 1.0)
        styles.setdefault((tuple(ly.edge_color), round(a, 3)), []).append(ly.mesh.feature_edges())
    return {"opaque": _merge(opaque) if opaque else None,
            "ghosts": _merge(ghosts) if ghosts else None,
            "edges": {k: np.concatenate(v) for k, v in styles.items()}}


def render(layers: list[Layer], camera: Camera, frame: Frame, *, ssaa: int = 2,
           background=(1.0, 1.0, 1.0), edge_width_px: float = 1.6, clip=None,
           back_color=None, merged: dict | None = None) -> Raster:
    """Draw layers into an RGB float image of frame.width x frame.height.

    clip: optional (point, normal) in world mm; geometry on the normal's side is cut away.
    back_color: RGB for faces seen from behind (inside of a cut), "layer" for a darker shade
        of each part's own colour, or None for normal shading.
    merged: `merge_layers(layers)`, when the same layers are drawn in several views.
    """
    if merged is None:
        merged = merge_layers(layers)
    hf = frame.scaled(ssaa)
    w, h = hf.width, hf.height
    bg = np.asarray(background, dtype=np.float64)
    img = np.empty((h, w, 3), np.float32)
    img[:] = bg

    keep = None
    if clip is not None:
        p0, nrm = np.asarray(clip[0], float), unit(clip[1])
        cam_p0, cam_n = camera.project(p0), camera.project(nrm)

        def keep(fx, fy, z):
            cx = (fx - w / 2) / hf.scale + hf.cx
            cy = (h / 2 - fy) / hf.scale + hf.cy
            return ((cx - cam_p0[0]) * cam_n[0] + (cy - cam_p0[1]) * cam_n[1]
                    + (z - cam_p0[2]) * cam_n[2]) <= 0

    opaque_idx = [i for i, ly in enumerate(layers) if ly.opacity >= 0.999]
    opaque = [layers[i] for i in opaque_idx]
    ghost_idx = [i for i, ly in enumerate(layers) if ly.opacity < 0.999]
    ghosts = [layers[i] for i in ghost_idx]
    ghost_px = np.full((h, w), -1, dtype=np.int32)
    zbuf = np.full((h, w), np.inf, dtype=np.float32)
    owner_px = np.full((h, w), -1, dtype=np.int32)
    if opaque:
        v, t, n, col, own = merged["opaque"]
        cam = camera.project(v)
        sv = np.column_stack([hf.to_px(cam[:, :2]), cam[:, 2]])
        cull = np.array([ly.cull_back for ly in opaque], dtype=bool)
        if clip is None and back_color is None and cull.any():
            # Back faces of closed parts lie behind their own front faces: skip them (about half
            # the triangles) unless a cut can show the inside.
            a, b, c = sv[t[:, 0]], sv[t[:, 1]], sv[t[:, 2]]
            det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
            front = ~(cull[own] & (det > 0))
            t, col, own = t[front], col[front], own[front]
        tid, zbuf = _rasterize(sv, t, w, h, keep)
        flat, shaded, tt = _shade(sv, t, n, col, tid, camera, back_color)
        img.reshape(-1, 3)[flat] = shaded
        owner_px.reshape(-1)[flat] = np.asarray(opaque_idx)[own[tt]]
        hatched = [i for i in opaque_idx if layers[i].hatch]
        if hatched:
            _hatch(img, np.isin(owner_px, hatched), 7 * ssaa, 2.2 * ssaa)
    if ghosts:
        v, t, n, col, owner = merged["ghosts"]
        cam = camera.project(v)
        sv = np.column_stack([hf.to_px(cam[:, :2]), cam[:, 2]])
        tid_g, z_g = _rasterize(sv, t, w, h, keep)
        tid_g[z_g >= zbuf] = -1
        flat, shaded, tg = _shade(sv, t, n, col, tid_g, camera, back_color)
        ghost_px.reshape(-1)[flat] = np.asarray(ghost_idx)[owner[tg]]
        alpha = np.array([ly.opacity for ly in ghosts], np.float32)[owner[tg]][:, None]
        dst = img.reshape(-1, 3)
        dst[flat] = shaded * alpha + dst[flat] * (1 - alpha)
    # Edges: depth-tested against opaque surfaces; ghost edges drawn fainter.
    span = float(np.ptp(zbuf[np.isfinite(zbuf)])) if np.isfinite(zbuf).any() else 1.0
    tol = 2.0 / hf.scale + 1e-4 * span
    ink = np.zeros((h, w), dtype=bool)
    for (ecol, a), segs in merged["edges"].items():
        segs_cam = camera.project(segs)
        mask = _edge_mask(segs_cam, hf, zbuf, edge_width_px * ssaa, tol)
        img[mask] = img[mask] * (1 - a) + np.asarray(ecol, np.float32) * a
        ink |= mask
    if ssaa > 1:
        img = img.reshape(frame.height, ssaa, frame.width, ssaa, 3).sum(axis=(1, 3)) / ssaa**2
        zbuf = zbuf.reshape(frame.height, ssaa, frame.width, ssaa).min(axis=(1, 3))
        ink = ink.reshape(frame.height, ssaa, frame.width, ssaa).any(axis=(1, 3))
        owner_px = owner_px[::ssaa, ::ssaa]
        ghost_px = ghost_px[::ssaa, ::ssaa]
    return Raster(img, zbuf, frame, camera, owner_px, ink, ghost_px)
