from build123d import *
import math
pts=[(0,0),(14.5,0),(14.5,1.5),(12,4),(12,16),(14.5,18.5),(14.5,20),(0,20)]
with BuildPart() as bp:
    with BuildSketch(Plane.XZ):
        Polygon(*pts, align=None)
    revolve(axis=Axis.Z)
    with BuildSketch(Plane.XY):
        RegularPolygon(radius=7.2/math.sqrt(3), side_count=6)
    extrude(amount=20, mode=Mode.SUBTRACT)
    es=bp.edges().filter_by(lambda e: max(abs(v.Z-z) for v in e.vertices() for z in [0 if abs(e.center().Z)<1 else 20])<1e-6 and e.center().Z in (0,20) or False)
    es=[e for e in bp.edges() if (abs(e.center().Z)<1e-6 or abs(e.center().Z-20)<1e-6) and max(math.hypot(v.X,v.Y) for v in e.vertices())<5]
    chamfer(es,0.4)
part=bp.part
print(len(es))
