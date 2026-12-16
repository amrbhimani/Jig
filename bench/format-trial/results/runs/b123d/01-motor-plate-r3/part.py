from build123d import *
with BuildPart() as bp:
    Box(48, 48, 6, align=(Align.CENTER, Align.CENTER, Align.MIN))
    chamfer(bp.edges().filter_by(Axis.Z), 3)
    with Locations((0, 0, 0)):
        Hole(7)
    with Locations((8,8,6),(8,-8,6),(-8,8,6),(-8,-8,6)):
        CounterBoreHole(2.2, 3.75, 3)
    with Locations((16,16,6),(16,-16,6),(-16,16,6),(-16,-16,6)):
        Hole(2.2)
part = bp.part
