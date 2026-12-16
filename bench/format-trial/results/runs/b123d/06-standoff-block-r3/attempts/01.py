from build123d import *
p = Box(20,20,30, align=(Align.CENTER,Align.CENTER,Align.MIN))
p = chamfer(p.faces().sort_by(Axis.Z)[-1].edges(), 1)
p -= Cylinder(1.7, 30, align=(Align.CENTER,Align.CENTER,Align.MIN))
p -= Pos(0,0,26.5) * Cylinder(3.25, 3.5, align=(Align.CENTER,Align.CENTER,Align.MIN))
for z in (10,20):
    p -= Pos(10,0,z) * Rot(0,-90,0) * Cylinder(1.25, 8, align=(Align.CENTER,Align.CENTER,Align.MIN))
part = p
