from build123d import *
pts=[(0,0),(14.5,0),(14.5,1.5),(12,4),(12,16),(14.5,18.5),(14.5,20),(0,20)]
with BuildPart() as bp:
    with BuildSketch(Plane.XZ):
        Polygon(*pts, align=None)
    revolve(axis=Axis.Z)
    with BuildSketch(Plane.XY):
        RegularPolygon(radius=3.6, side_count=6, major_radius=False)
    extrude(amount=20, mode=Mode.SUBTRACT)
    es=bp.edges().filter_by(GeomType.LINE).filter_by(lambda e: abs(e.center().Z)<1e-6 or abs(e.center().Z-20)<1e-6)
    chamfer(es, 0.4)
part=bp.part
