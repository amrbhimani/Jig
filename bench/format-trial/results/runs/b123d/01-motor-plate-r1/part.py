from build123d import *

with BuildPart() as bp:
    Box(48, 48, 6, align=(Align.CENTER, Align.CENTER, Align.MIN))
    edges = bp.edges().filter_by(Axis.Z)
    chamfer(edges, 3)
    with Locations((0, 0, 6)):
        Cylinder(7, 6, mode=Mode.SUBTRACT, align=(Align.CENTER, Align.CENTER, Align.MAX))
    for x in (-8, 8):
        for y in (-8, 8):
            with Locations((x, y, 0)):
                Cylinder(2.2, 6, mode=Mode.SUBTRACT, align=(Align.CENTER, Align.CENTER, Align.MIN))
            with Locations((x, y, 6)):
                Cylinder(3.75, 3, mode=Mode.SUBTRACT, align=(Align.CENTER, Align.CENTER, Align.MAX))
    for x in (-16, 16):
        for y in (-16, 16):
            with Locations((x, y, 0)):
                Cylinder(2.2, 6, mode=Mode.SUBTRACT, align=(Align.CENTER, Align.CENTER, Align.MIN))
part = bp.part
