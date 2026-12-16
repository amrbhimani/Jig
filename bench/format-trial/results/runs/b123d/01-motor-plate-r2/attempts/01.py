from build123d import *
with BuildPart() as p:
    Box(48, 48, 6, align=(Align.CENTER, Align.CENTER, Align.MIN))
    edges = p.edges().filter_by(Axis.Z)
    chamfer(edges, 3)
    Cylinder(7, 6, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    with Locations((8,8),(8,-8),(-8,8),(-8,-8)):
        Cylinder(2.2, 6, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        with Locations((0,0,3)):
            Cylinder(3.75, 3, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    with Locations((16,16),(16,-16),(-16,16),(-16,-16)):
        Cylinder(2.2, 6, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
part = p.part
