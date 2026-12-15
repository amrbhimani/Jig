"""Every example part against a volume and bounding box computed by hand (closed form)."""

import math
from pathlib import Path

import pytest

from jig.part import build

PARTS = Path(__file__).parents[2] / "examples" / "parts"
pi = math.pi


def circ(d):
    return pi * d * d / 4


def check(name, volume, bbox, faces=None, rel=1e-6):
    r = build(PARTS / name)
    s = r.summary()
    assert s["volume_mm3"] == pytest.approx(volume, rel=rel), name
    assert s["bbox_mm"] == pytest.approx(bbox, abs=1e-6), name
    if faces is not None:
        assert s["faces"] == faces
    return r


def test_motor_bracket():
    plate = 56 * 40 * 4
    fillets = 4 * (4 * 4 - circ(8) / 4) * 4  # r=4 corner: square minus quarter circle
    holes = 15 * circ(4.4) * 4  # 5 x 3 on the 8 mm grid
    slots = 2 * (24 * 4.4 + circ(4.4)) * 4
    tabs = 2 * 4 * 12 * 20
    check("motor-bracket.yaml", plate - fillets - holes - slots + tabs, [-28, -20, 0, 28, 20, 24], faces=41)


def test_motor_plate():
    plate = 48 * 48 * 6
    shaft = circ(14) * 6
    motor = 4 * (circ(4.4) * 6 + (circ(7.5) - circ(4.4)) * 3)
    corner = 4 * circ(4.4) * 6
    chamfers = 4 * (3 * 3 / 2) * 6
    check("motor-plate.yaml", plate - shaft - motor - corner - chamfers, [-24, -24, 0, 24, 24, 6])


def frustum(h, r1, r2):
    return pi * h / 3 * (r1 * r1 + r1 * r2 + r2 * r2)


def lens(r, d, big_r):
    """Area of a circle of radius r at distance d from the centre of a circle of radius big_r, inside it."""
    a1 = r * r * math.acos((d * d + r * r - big_r * big_r) / (2 * d * r))
    a2 = big_r * big_r * math.acos((d * d + big_r * big_r - r * r) / (2 * d * big_r))
    a3 = 0.5 * math.sqrt((-d + r + big_r) * (d + r - big_r) * (d - r + big_r) * (d + r + big_r))
    return a1 + a2 - a3


def test_pulley_blank():
    rf, ro, L, z0 = 29 / 2, 23.865 / 2, 19.8, 3.6
    h = rf - ro
    rim = z0 - h
    body = 2 * (pi * rf * rf * rim + frustum(h, rf, ro)) + pi * ro * ro * (L - 2 * z0)
    af = 7.2
    hex_area = math.sqrt(3) / 2 * af * af
    grooves = 16 * lens(1.8, 11.3824, ro) * (L - 2 * z0)
    c = 0.4
    perimeter = 6 * af / math.sqrt(3)
    # chamfer on a hole edge: triangle c*c/2 swept along the loop through its centroid (c/3 out)
    chamfer = 2 * (c * c / 2) * (perimeter + 2 * (c / 3) * 6 * math.tan(pi / 6))
    check("pulley-blank.yaml", body - hex_area * L - grooves - chamfer, [-rf, -rf, 0, rf, rf, L])


def test_spacer():
    spacer = (circ(10) - circ(5.2)) * 8
    flange = (circ(16) - circ(10)) * 2
    c = 0.5
    chamfer = (c * c / 2) * 2 * pi * (5 - c / 3)
    r = check("spacer.yaml", spacer + flange - chamfer, [-8, -8, 0, 8, 8, 8])
    assert list(r.bodies) == ["Spacer"]


def test_fence_wall():
    th = math.radians(18.9)
    n = (-math.sin(th), -math.cos(th))
    cx, cy = 52, 39.8
    t = (cx + 4 * n[0], cy + 4 * n[1])
    tp = (cx + 0.5 * n[0], cy + 0.5 * n[1])
    ya = t[1] - (152 - t[0]) * math.tan(th)
    yap = tp[1] - (152 - tp[0]) * math.tan(th)
    quad = [(152, ya), t, tp, (152, yap)]
    area = 0.5 * abs(sum(quad[i][0] * quad[(i + 1) % 4][1] - quad[(i + 1) % 4][0] * quad[i][1] for i in range(4)))
    sweep = math.radians(251.1 - 180)
    area += sweep / 2 * (4 * 4 - 0.5 * 0.5)
    wall = area * 92
    plate = 4 * 20 * 92 - 4 * circ(4.4) * 4
    relief = (16 + 53) / 2 * 26 * (3.5 / math.cos(th))
    check("fence-wall.yaml", wall + plate - relief, [48, 0, 0, 156, 39.8, 92], rel=1e-5)


def test_electronics_cup():
    outer = (30 * 20 - (4 - pi) * 9) * 15
    cavity = (26 * 16 - (4 - pi) * 1) * 13
    sink = frustum(1.5, 3.2, 1.7) + circ(3.4) * 0.5
    check("electronics-cup.yaml", outer - cavity - 2 * sink, [-15, -10, 0, 15, 10, 15])


def test_loft_fallback_builds_natively():
    r = build(PARTS / "loft-fallback.yaml")
    s = r.summary()
    assert s["bbox_mm"] == pytest.approx([-10, -10, 0, 10, 10, 15], abs=1e-6)
    # the loft (ruled square-to-circle) sits between a 10 mm square and a 10 mm circle
    neck = s["volume_mm3"] - 20 * 20 * 3
    assert circ(10) * 12 < neck < 100 * 12
    assert r.features[-1].fusion["fusion_supported"] is False


def test_coverage_block():
    base = 60 * 30 * 10
    blind = 3 * circ(6) * 4                  # three flat-bottom holes
    boss = 0.5 * pi * 6 ** 2 * 5            # half-round boss, revolve 180 degrees
    foot = 40 * 3 * 2                       # extruded downward (reverse)
    half_pins = 6 * 0.5 * circ(8) * 10      # pockets cut by the pins, which are kept as bodies
    pins = 6 * circ(8) * 10
    pocket = 8 * 4 * 3 - 4 * (1 - pi / 4) * 1 * 3   # pocket minus its four corner fillets
    side = 2 * circ(3) * 8                  # side hole and its mirror
    volume = base - blind + boss + foot - half_pins + pins - pocket - side
    r = check("coverage-block.yaml", volume, [-30, -19, -2, 30, 19, 15])
    assert r.summary()["bodies"] == 7
    assert sorted(r.state.bodies) == sorted(["Base", "Pin", "Pin copies 1", "Pin copies 2", "Pin mirror 1",
                                             "Pin mirror 2", "Pin mirror 3"])
    assert len(r.features) >= 20
