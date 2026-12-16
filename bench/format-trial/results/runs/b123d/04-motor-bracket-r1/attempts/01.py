from build123d import *

plate = Box(56, 40, 4, align=(Align.CENTER, Align.CENTER, Align.MIN))
plate = fillet(plate.edges().filter_by(Axis.Z), 4)

with BuildPart() as bp:
    add(plate)
    with BuildSketch(Plane.XY.offset(0)):
        with GridLocations(8, 8, 5, 3):
            Circle(2.2)
        with Locations((0, 15), (0, -15)):
            SlotCenterToCenter(24, 4.4)
    extrude(amount=4, mode=Mode.SUBTRACT)
    for x in (-26, 26):
        with Locations((x, 0, 4)):
            Box(4, 12, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))
part = bp.part
