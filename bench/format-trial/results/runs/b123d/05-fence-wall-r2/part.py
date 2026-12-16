from build123d import *

with BuildPart() as bp:
    with BuildSketch(Plane.XZ):
        Polygon((0,0),(120,0),(120,40),(90,40),(60,60),(0,60), align=None)
    extrude(amount=-3.5)
    with Locations((0,1.75,0)):
        Cylinder(1.75, 60, align=(Align.CENTER, Align.CENTER, Align.MIN))
    with Locations((122,10,30)):
        Box(4,20,60)
    for z in (10,25,40,55):
        with Locations((122,12,z)):
            Cylinder(2.2, 4, rotation=(0,90,0), mode=Mode.SUBTRACT)
part = bp.part
