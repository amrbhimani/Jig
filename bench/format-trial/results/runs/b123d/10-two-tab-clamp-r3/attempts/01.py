from build123d import *
block = Box(30, 20, 12, align=(Align.CENTER, Align.CENTER, Align.MIN))
tab = Pos(20, 0, 0) * Box(10, 20, 4, align=(Align.CENTER, Align.CENTER, Align.MIN))
tab -= Pos(20, 0, 0) * Cylinder(2.2, 4, align=(Align.CENTER, Align.CENTER, Align.MIN))
both = tab + mirror(tab, Plane.YZ)
part = block + both
part -= Pos(0, 0, 12) * (Rot(90, 0, 0) * Cylinder(5, 20, align=(Align.CENTER, Align.CENTER, Align.CENTER)))
