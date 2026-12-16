from build123d import *
with BuildPart() as bp:
    with BuildSketch():
        Rectangle(50, 34)
        fillet(vertices(), radius=5)
    extrude(amount=22)
    with BuildSketch(Plane.XY.offset(2)):
        Rectangle(46, 30)
        fillet(vertices(), radius=3)
    extrude(amount=20, mode=Mode.SUBTRACT)
    with Locations((17,10),(17,-10),(-17,10),(-17,-10)):
        Hole(1.7, depth=2)
part = bp.part
