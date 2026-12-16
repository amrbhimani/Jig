from build123d import *
wall = Box(120,3.5,60,align=Min.__class__ and (Align.MIN,Align.MIN,Align.MIN))
end = Pos(0,1.75,0)*Cylinder(1.75,60,align=(Align.CENTER,Align.CENTER,Align.MIN))
wall = wall + end
# profile in XZ, extruded along Y
with BuildSketch(Plane.XZ) as sk:
    Polygon((-2,0),(120,0),(120,40),(90,40),(60,60),(-2,60),align=None)
prof = extrude(sk.sketch, amount=-3.5)  # XZ normal is -Y; negative goes +Y
wall = wall & prof
plate = Pos(120,0,0)*Box(4,20,60,align=(Align.MIN,Align.MIN,Align.MIN))
part = wall + plate
for z in (10,25,40,55):
    part = part - Pos(120,12,z)*Rot(0,90,0)*Cylinder(2.2,4,align=(Align.CENTER,Align.CENTER,Align.MIN))
