"""Hand-computed answer key for the format trial: closed-form volumes and bounding boxes."""
import json
from math import pi, sqrt

def cyl(d, h): return pi * (d / 2) ** 2 * h
def frustum(r1, r2, h): return pi * h / 3 * (r1 * r1 + r1 * r2 + r2 * r2)
def hex_area(af): return sqrt(3) / 2 * af * af
def box_top_chamfer(a, b, c):
    """Material removed by chamfering the 4 edges around one a x b face of a box by c."""
    return a * b * c - c / 6 * ((a - 2 * c) * (b - 2 * c) + a * b + 4 * (a - c) * (b - c))
def rrect(a, b, r): return a * b - (4 - pi) * r * r

K = {}
# 01 motor plate
v = 48 * 48 * 6 - 4 * (3 * 3 / 2 * 6) - cyl(14, 6)
v -= 4 * (cyl(7.5, 3) + cyl(4.4, 3)) + 4 * cyl(4.4, 6)
K["01-motor-plate"] = (v, [-24, -24, 0, 24, 24, 6])
# 02 pulley blank: revolve, minus hex prism, minus hex-frustum chamfers at both ends
v = 2 * cyl(29, 1.5) + 2 * frustum(14.5, 12, 2.5) + cyl(24, 12) - hex_area(7.2) * 20
a1, a2, h = hex_area(7.2 + 2 * 0.4), hex_area(7.2), 0.4   # chamfer opens the flats by 0.4 each side
v -= 2 * (h / 3 * (a1 + a2 + sqrt(a1 * a2)) - a2 * h)
K["02-pulley-blank"] = (v, [-14.5, -14.5, 0, 14.5, 14.5, 20])
# 03 spacer: Pappus for the chamfer ring (triangle area c^2/2 at radius 5 - c/3)
v = pi * (5**2 - 2.6**2) * 8 + pi * (8**2 - 5**2) * 2 - 2 * pi * (5 - 0.5 / 3) * 0.5**2 / 2
K["03-spacer"] = (v, [-8, -8, 0, 8, 8, 8])
# 04 motor bracket
v = 56 * 40 * 4 - 15 * cyl(4.4, 4) - 2 * (24 * 4.4 + pi * 2.2**2) * 4
v -= 4 * (4 * 4 - pi * 16 / 4) * 4
v += 2 * 4 * 12 * 20
K["04-motor-bracket"] = (v, [-28, -20, 0, 28, 20, 24])
# 05 fence wall
v = 120 * 3.5 * 60 + pi * 1.75**2 / 2 * 60 + 4 * 20 * 60 - 4 * cyl(4.4, 4) - (30 * 20 / 2 + 30 * 20) * 3.5
K["05-fence-wall"] = (v, [-1.75, 0, 0, 124, 20, 60])
# 06 standoff block
v = 20 * 20 * 30 - box_top_chamfer(20, 20, 1) - cyl(6.5, 3.5) - cyl(3.4, 26.5) - 2 * cyl(2.5, 8)
K["06-standoff-block"] = (v, [-10, -10, 0, 10, 10, 30])
# 07 electronics cup: offset of a rounded box keeps r - t inside
v = rrect(50, 34, 5) * 22 - rrect(46, 30, 3) * 20 - 4 * cyl(3.4, 2)
K["07-electronics-cup"] = (v, [-25, -17, 0, 25, 17, 22])
# 08 servo horn adapter
v = cyl(40, 5) + cyl(14, 4) - cyl(6, 9) - 6 * cyl(3.2, 5)
K["08-servo-horn-adapter"] = (v, [-20, -20, 0, 20, 20, 9])
# 09 belt guard
v = (80 * 30 - 74 * 27) * 25 - 2 * (4 * 4 / 2) * 25 - 2 * cyl(4.4, 3)
K["09-belt-guard"] = (v, [-40, -12.5, 0, 40, 12.5, 30])
# 10 two-tab clamp
v = 30 * 20 * 12 + 2 * 10 * 20 * 4 - 2 * cyl(4.4, 4) - pi * 5**2 / 2 * 20
K["10-two-tab-clamp"] = (v, [-25, -10, 0, 25, 10, 12])

if __name__ == "__main__":
    print(json.dumps({k: {"volume_mm3": round(v, 3), "bbox_mm": b} for k, (v, b) in K.items()}, indent=1))
