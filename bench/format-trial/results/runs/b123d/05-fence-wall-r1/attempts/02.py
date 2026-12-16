from build123d import *
wall = Pos(60,1.75,30)*Box(120,3.5,60)
wall += Pos(0,1.75,30)*Cylinder(1.75,60)
# relief cut, profile in XZ, extruded through Y
pts=[(60,60),(90,40),(120,40),(120,61),(60,61)]
cutter = extrude(Plane.XZ*Polygon(*pts,align=None), 6)  # XZ normal is -Y
cutter = Pos(0,5,0)*cutter
wall -= cutter
plate = Pos(122,10,30)*Box(4,20,60)
part = wall + plate
for z in (10,25,40,55):
    part -= Pos(122,12,z)*Rot(0,90,0)*Cylinder(2.2,10)
