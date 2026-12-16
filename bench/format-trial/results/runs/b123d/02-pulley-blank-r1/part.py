from build123d import *
pts=[(0,0),(14.5,0),(14.5,1.5),(12,4),(12,16),(14.5,18.5),(14.5,20),(0,20)]
with BuildPart() as bp:
    with BuildSketch(Plane.XZ):
        Polygon(*pts, align=None)
    revolve(axis=Axis.Z)
    with BuildSketch(Plane.XY):
        RegularPolygon(7.2/3**0.5, 6)
    extrude(amount=20, mode=Mode.SUBTRACT)
    es=bp.edges().filter_by(lambda e: e.bounding_box().size.Z<1e-6 and e.bounding_box().max.X<5)
    chamfer(es, 0.4)
part=bp.part
