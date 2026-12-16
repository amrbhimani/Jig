from build123d import *
with BuildPart() as bp:
    with BuildSketch():
        Rectangle(56, 40)
        fillet(vertices(), 4)
    extrude(amount=4)
    with BuildSketch(Plane.XY.offset(4)):
        with GridLocations(8, 8, 5, 3):
            Circle(2.2)
        with Locations((0, 15), (0, -15)):
            SlotCenterToCenter(24, 4.4)
    extrude(amount=-4, mode=Mode.SUBTRACT)
    with Locations((26, 0, 4), (-26, 0, 4)):
        Box(4, 12, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))
part = bp.part
