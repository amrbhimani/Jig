from build123d import *

block = Box(30, 20, 12, align=(Align.CENTER, Align.CENTER, Align.MIN))

tab = Pos(20, 0, 0) * Box(10, 20, 4, align=(Align.CENTER, Align.CENTER, Align.MIN))
tab = tab - Pos(20, 0, 0) * Cylinder(2.2, 4, align=(Align.CENTER, Align.CENTER, Align.MIN))
tab_left = mirror(tab, Plane.YZ)

body = block + tab + tab_left

rod = Pos(0, 0, 12) * Rot(X=90) * Cylinder(5, 20, align=(Align.CENTER, Align.CENTER, Align.CENTER))
part = body - rod
