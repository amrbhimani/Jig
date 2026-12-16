from build123d import *
with BuildPart() as p:
    with BuildSketch():
        Rectangle(50,34)
        fillet(vertices(), 5)
    extrude(amount=22)
    with BuildSketch(Plane.XY.offset(2)):
        Rectangle(46,30)
        fillet(vertices(), 3)
    extrude(amount=20, mode=Mode.SUBTRACT)
    with Locations((17,10),(-17,10),(17,-10),(-17,-10)):
        Hole(1.7)
part = p.part
