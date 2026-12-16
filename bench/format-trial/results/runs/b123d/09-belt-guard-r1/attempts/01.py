from build123d import *

with BuildPart() as bp:
    with BuildSketch(Plane.XZ):
        with Locations((0, 15)):
            Rectangle(80, 30)
        with Locations((0, 13.5)):
            Rectangle(74, 27, mode=Mode.SUBTRACT)
    extrude(amount=12.5, both=True)
    top_edges = bp.edges().filter_by(Axis.Y).filter_by_position(Axis.Z, 29.9, 30.1)
    outer = top_edges.filter_by_position(Axis.X, 39.9, 40.1) + top_edges.filter_by_position(Axis.X, -40.1, -39.9)
    chamfer(outer, 4)
    with Locations((-25, 0, 30), (25, 0, 30)):
        Hole(2.2, depth=3)
part = bp.part
