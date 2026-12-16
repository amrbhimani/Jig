from build123d import *
b = Box(20,20,30, align=(Align.CENTER,Align.CENTER,Align.MIN))
b = chamfer(b.faces().sort_by(Axis.Z)[-1].edges(), 1)
b -= Cylinder(1.7, 30, align=(Align.CENTER,Align.CENTER,Align.MIN))
b -= Pos(0,0,30-3.5) * Cylinder(3.25, 3.5, align=(Align.CENTER,Align.CENTER,Align.MIN))
for z in (10,20):
    b -= Pos(10-4,0,z) * Rot(0,90,0) * Cylinder(1.25, 8)
part = b
