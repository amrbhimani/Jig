"""Drawing on finished pictures: text, labels with leaders, dimension lines, scale bar, axes."""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

INK = (28, 31, 36)
MUTED = (96, 102, 112)
ACCENT = (200, 30, 60)


@lru_cache(maxsize=16)
def font(size: int = 16):
    """Pillow's built-in scalable font (bundled, so pictures are the same on every machine)."""
    return ImageFont.load_default(size=size)


def to_image(color: np.ndarray) -> Image.Image:
    return Image.fromarray((np.clip(color, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


# The bundled font has no superscript digits: they are drawn as small raised digits instead.
SUPERSCRIPT = {"\u00b9": "1", "\u00b2": "2", "\u00b3": "3"}
SUP_SCALE = 0.62  # superscript size, as a fraction of the text size
SUP_RAISE = 0.40  # how far its baseline sits above the text's, as a fraction of the text size


def _runs(s: str) -> list[tuple[str, bool]]:
    """[(text, is_superscript), ...] in order, superscript characters replaced by plain digits."""
    out: list[tuple[str, bool]] = []
    for ch in s:
        sup = ch in SUPERSCRIPT
        c = SUPERSCRIPT.get(ch, ch)
        if out and out[-1][1] == sup:
            out[-1] = (out[-1][0] + c, sup)
        else:
            out.append((c, sup))
    return out


def _sup_size(size: int) -> int:
    return max(6, round(size * SUP_SCALE))


def text_size(text: str, size: int) -> tuple[int, int]:
    if not any(ch in SUPERSCRIPT for ch in text):
        l, t, r, b = font(size).getbbox(text)
        return r - l, b - t
    width = sum(font(_sup_size(size) if sup else size).getlength(t) for t, sup in _runs(text))
    plain = "".join(t for t, sup in _runs(text) if not sup) or "0"
    _l, t, _r, b = font(size).getbbox(plain)
    return round(width), b - t


def text(draw: ImageDraw.ImageDraw, xy, s: str, size: int = 16, fill=INK, anchor="la",
         halo: bool = True) -> None:
    """Text with a white halo so it stays readable over lines and shading. Superscript digits
    (mm³, mm²) are drawn as small raised digits, which the bundled font lacks."""
    kw = {"fill": fill}
    if halo:
        kw.update(stroke_width=max(2, size // 7), stroke_fill=(255, 255, 255))
    if not any(ch in SUPERSCRIPT for ch in s):
        draw.text(xy, s, font=font(size), anchor=anchor, **kw)
        return
    runs = _runs(s)
    f = font(size)
    width = sum(font(_sup_size(size) if sup else size).getlength(t) for t, sup in runs)
    x = xy[0] - {"l": 0.0, "m": width / 2, "r": width}[anchor[0]]
    # The baseline that the given vertical anchor puts the plain text on.
    baseline = xy[1] + f.getbbox("Hg", anchor="l" + anchor[1])[1] - f.getbbox("Hg", anchor="ls")[1]
    for t, sup in runs:
        fs = font(_sup_size(size)) if sup else f
        y = baseline - SUP_RAISE * size if sup else baseline
        draw.text((x, y), t, font=fs, anchor="ls", **kw)
        x += fs.getlength(t)


def arrow_head(draw, tip, tail, size=9.0, fill=INK) -> None:
    tip, tail = np.asarray(tip, float), np.asarray(tail, float)
    d = tip - tail
    n = np.linalg.norm(d)
    if n < 1e-9:
        return
    d /= n
    p = np.array([-d[1], d[0]])
    base = tip - d * size
    pts = [tuple(tip), tuple(base + p * size * 0.38), tuple(base - p * size * 0.38)]
    draw.polygon(pts, fill=fill)


def dimension(draw, p1, p2, label: str, offset_px: float = 0.0, size: int = 15, fill=INK,
              extension: bool = True) -> None:
    """Dimension line between two pixel points, pushed sideways by `offset_px`, with arrows
    and the label centred on it."""
    p1, p2 = np.asarray(p1, float), np.asarray(p2, float)
    d = p2 - p1
    n = np.linalg.norm(d)
    if n < 1e-6:
        return
    perp = np.array([-d[1], d[0]]) / n
    a, b = p1 + perp * offset_px, p2 + perp * offset_px
    if extension and abs(offset_px) > 2:
        for p, q in ((p1, a), (p2, b)):
            draw.line([tuple(p + perp * np.sign(offset_px) * 3), tuple(q + perp * np.sign(offset_px) * 5)],
                      fill=MUTED, width=1)
    draw.line([tuple(a), tuple(b)], fill=fill, width=2)
    arrow_head(draw, a, b, fill=fill)
    arrow_head(draw, b, a, fill=fill)
    m = (a + b) / 2
    tw, th = text_size(label, size)
    if tw + 24 < n:  # room on the line: centre the label on it, line broken behind it
        draw.rectangle([m[0] - tw / 2 - 4, m[1] - th / 2 - 4, m[0] + tw / 2 + 4,
                        m[1] + th / 2 + 4], fill=(255, 255, 255))
        text(draw, tuple(m), label, size, fill, anchor="mm")
    else:  # short line: label beside it, on the side away from the part
        side = perp if offset_px >= 0 else -perp
        if side[1] > 0:
            side = -side
        text(draw, tuple(m + side * (th * 0.6 + 10)), label, size, fill, anchor="mm")


def scale_bar(draw, frame_scale_px_per_mm: float, width: int, height: int,
              size: int = 14) -> None:
    """A bar of a round length (1, 2, 5 x 10^n mm) about 1/6 of the picture wide."""
    target = width / 6 / frame_scale_px_per_mm
    exp = 10 ** np.floor(np.log10(target))
    length = max(m * exp for m in (1, 2, 5) if m * exp <= target) if target >= exp else exp
    px = length * frame_scale_px_per_mm
    x0, y0 = 16, height - 18
    draw.line([(x0, y0), (x0 + px, y0)], fill=INK, width=3)
    for x in (x0, x0 + px):
        draw.line([(x, y0 - 5), (x, y0 + 1)], fill=INK, width=2)
    lab = f"{length:g} mm"
    text(draw, (x0 + px / 2, y0 - 7), lab, size, anchor="mb")


def axis_triad(draw, camera, origin=(60, 60), length=34, size=13) -> None:
    """X (red), Y (green), Z (blue) arrows showing how the view is turned."""
    o = np.asarray(origin, float)
    axes = [("X", (1, 0, 0), (210, 50, 50)), ("Y", (0, 1, 0), (40, 150, 60)),
            ("Z", (0, 0, 1), (50, 90, 210))]
    order = sorted(axes, key=lambda a: -float(camera.project(np.array(a[1], float))[2]))
    for name, v, col in order:  # far axes first
        c = camera.project(np.array(v, float))
        d = np.array([c[0], -c[1]])
        if np.linalg.norm(d) < 0.15:  # pointing at or away from the viewer
            draw.ellipse([tuple(o - 4), tuple(o + 4)], outline=col, width=2)
            text(draw, tuple(o + np.array([-9, 9])), name, size, col, anchor="rt")
            continue
        tip = o + d * length
        draw.line([tuple(o), tuple(tip)], fill=col, width=3)
        arrow_head(draw, tip, o, 8, col)
        text(draw, tuple(tip + d / np.linalg.norm(d) * 10), name, size, col, anchor="mm")


def legend(draw, entries: list[tuple[str, tuple]], x: int, y: int, size: int = 15) -> None:
    """Colour swatches with names, top-left at (x, y)."""
    for i, (name, rgb) in enumerate(entries):
        yy = y + i * (size + 8)
        draw.rectangle([x, yy, x + size, yy + size], fill=tuple(int(c) for c in rgb),
                       outline=INK)
        text(draw, (x + size + 8, yy + size / 2), name, size, anchor="lm")


def title(draw, s: str, width: int, size: int = 18) -> None:
    text(draw, (width / 2, 10), s, size, anchor="ma")


class LabelPlacer:
    """Places callout labels near their anchors without overlapping each other or the
    lines already drawn. `busy` is a boolean mask (H, W) of pixels to avoid."""

    def __init__(self, busy: np.ndarray, margin: int = 4):
        self.busy = busy
        self.boxes: list[tuple[int, int, int, int]] = []
        self.margin = margin
        h, w = busy.shape
        self.integral = np.zeros((h + 1, w + 1), np.int64)
        self.integral[1:, 1:] = busy.astype(np.int64).cumsum(0).cumsum(1)

    def _ink(self, box) -> int:
        h, w = self.busy.shape
        x0, y0, x1, y1 = (int(np.clip(box[0], 0, w)), int(np.clip(box[1], 0, h)),
                          int(np.clip(box[2], 0, w)), int(np.clip(box[3], 0, h)))
        ii = self.integral
        return int(ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0])

    def free(self, box) -> bool:
        return not any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3])
                       for b in self.boxes)

    def reserve(self, box) -> None:
        """Mark a box as taken (small texts drawn elsewhere)."""
        self.boxes.append(tuple(float(v) for v in box))

    def _crosses(self, ax, ay, box) -> bool:
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        for t in (0.25, 0.4, 0.55, 0.7, 0.85):
            x, y = ax + (cx - ax) * t, ay + (cy - ay) * t
            if any(b[0] < x < b[2] and b[1] < y < b[3] for b in self.boxes[-60:]):
                return True
        return False

    def place(self, anchor, tw: int, th: int, center=None,
              bounds=None) -> tuple[float, float, float, float]:
        """Return the label box (x0, y0, x1, y1) chosen for a text of size tw x th, inside
        `bounds` (x0, y0, x1, y1; default the whole picture), clear of every placed box."""
        h, w = self.busy.shape
        bx0, by0, bx1, by1 = bounds if bounds is not None else (0, 0, w, h)
        ax, ay = float(anchor[0]), float(anchor[1])
        if center is None:
            center = ((bx0 + bx1) / 2, (by0 + by1) / 2)
        base = np.arctan2(ay - center[1], ax - center[0])
        best, best_cost = None, None
        m = self.margin
        for dist in (28, 44, 64, 90, 120, 160, 210, 270):
            for k in range(16):
                ang = base + (np.pi / 8) * ((k + 1) // 2) * (1 if k % 2 else -1)
                cx, cy = ax + np.cos(ang) * dist, ay + np.sin(ang) * dist
                box = (cx - tw / 2 - m, cy - th / 2 - m, cx + tw / 2 + m, cy + th / 2 + m)
                if box[0] < bx0 + 2 or box[1] < by0 + 2 or box[2] > bx1 - 2 or box[3] > by1 - 2:
                    continue
                if not self.free(box):
                    continue
                gap_x = max(box[0] - ax, 0, ax - box[2])
                gap_y = max(box[1] - ay, 0, ay - box[3])
                if np.hypot(gap_x, gap_y) < 12:  # keep the anchor dot and leader in sight
                    continue
                cost = self._ink(box) * 4 + dist * 0.6 + abs(k) * 2
                if self._crosses(ax, ay, box):
                    cost += 400
                if best_cost is None or cost < best_cost:
                    best, best_cost = box, cost
            if best is not None and best_cost < 120:
                break
        if best is None:  # crowded: the first free slot down the sides of the bounds
            bw, bh = tw + 2 * m, th + 2 * m
            for x in (bx1 - bw - 6, bx0 + 6):
                y = by0 + 6
                while y + bh < by1 - 2:
                    box = (x, y, x + bw, y + bh)
                    if self.free(box):
                        best = box
                        break
                    y += bh / 2
                if best is not None:
                    break
            if best is None:
                best = (bx1 - bw - 6, by0 + 6, bx1 - 6, by0 + 6 + bh)
        self.boxes.append(best)
        return best


def callout(draw, placer: LabelPlacer, anchor, label: str, size: int = 15, fill=ACCENT,
            dashed: bool = False, bounds=None) -> None:
    """A label in a small box with a leader line to its anchor point."""
    tw, th = text_size(label, size)
    box = placer.place(anchor, tw + 6, th + 6, bounds=bounds)
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    ax, ay = anchor
    # leader from anchor to the nearest point of the box
    ex = np.clip(ax, box[0], box[2])
    ey = np.clip(ay, box[1], box[3])
    if dashed:
        _dashed(draw, (ax, ay), (ex, ey), fill)
    else:
        draw.line([(ax, ay), (ex, ey)], fill=fill, width=2)
    draw.ellipse([ax - 3.5, ay - 3.5, ax + 3.5, ay + 3.5], fill=fill)
    draw.rounded_rectangle(box, radius=4, fill=(255, 255, 255), outline=fill, width=2)
    text(draw, (cx, cy), label, size, fill, anchor="mm", halo=False)


def _dashed(draw, p, q, fill, dash=6.0, gap=4.0, width=2) -> None:
    p, q = np.asarray(p, float), np.asarray(q, float)
    n = np.linalg.norm(q - p)
    if n < 1e-6:
        return
    d = (q - p) / n
    s = 0.0
    while s < n:
        e = min(s + dash, n)
        draw.line([tuple(p + d * s), tuple(p + d * e)], fill=fill, width=width)
        s = e + gap


def grid(images: list[Image.Image], cols: int, captions: list[str] | None = None,
         caption_size: int = 18, pad: int = 6) -> Image.Image:
    """Tile pictures into a sheet with a caption over each tile."""
    w, h = images[0].size
    rows = (len(images) + cols - 1) // cols
    cap = caption_size + 12 if captions else 0
    sheet = Image.new("RGB", (cols * w + (cols + 1) * pad, rows * (h + cap) + (rows + 1) * pad),
                      (225, 228, 233))
    d = ImageDraw.Draw(sheet)
    for i, im in enumerate(images):
        r, c = divmod(i, cols)
        x, y = pad + c * (w + pad), pad + r * (h + cap + pad)
        if captions:
            d.rectangle([x, y, x + w - 1, y + cap - 1], fill=(255, 255, 255))
            text(d, (x + w / 2, y + cap / 2), captions[i], caption_size, anchor="mm", halo=False)
        sheet.paste(im, (x, y + cap))
    return sheet


def wrap(s: str, width_px: int, size: int, max_lines: int = 4) -> list[str]:
    """Split text into lines no wider than `width_px`; the last line ends in '...' only when
    even `max_lines` lines cannot hold it all."""
    words = s.split()
    lines: list[str] = []
    cur = ""
    for wd in words:
        trial = f"{cur} {wd}".strip()
        if text_size(trial, size)[0] <= width_px or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        last = " ".join(lines[max_lines - 1:])
        while last and text_size(last + " ...", size)[0] > width_px:
            last = last.rsplit(" ", 1)[0] if " " in last else last[:-1]
        lines = lines[:max_lines - 1] + [last + " ..."]
    return lines


def caption_band(img: Image.Image, s: str, size: int = 20, max_lines: int = 4,
                 color=INK, extend: bool = False) -> tuple[Image.Image, int]:
    """Write `s` in a white band across the top, wrapped over several lines. extend=True adds
    the band above the picture (taller picture); otherwise it covers the top of the picture.
    Returns (picture, band height in px)."""
    w, h = img.size
    lines = wrap(s, w - 28, size, max_lines)
    lh = size + 6
    band = len(lines) * lh + 14
    if extend:
        out = Image.new("RGB", (w, h + band), (255, 255, 255))
        out.paste(img, (0, band))
    else:
        out = img
    d = ImageDraw.Draw(out)
    d.rectangle([0, 0, w, band - 1], fill=(255, 255, 255))
    for i, ln in enumerate(lines):
        text(d, (14, 7 + i * lh), ln, size, color, anchor="la", halo=False)
    d.line([(0, band - 1), (w, band - 1)], fill=MUTED)
    return out, band
