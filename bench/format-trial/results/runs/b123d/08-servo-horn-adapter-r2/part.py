from build123d import *
import math
with BuildPart() as bp:
    Cylinder(20, 5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    with Locations((0, 0, 5)):
        Cylinder(7, 4, align=(Align.CENTER, Align.CENTER, Align.MIN))
    Cylinder(3, 9, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    for i in range(6):
        a = math.radians(60*i)
        with Locations((15*math.cos(a), 15*math.sin(a), 0)):
            Cylinder(1.6, 5, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
part = bp.part
