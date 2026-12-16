from build123d import *

with BuildPart() as bp:
    Box(20, 20, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))
    # chamfer the four top-face edges
    top_edges = bp.edges().filter_by(Axis.Z, reverse=True).filter_by_position(Axis.Z, 29.9, 30.1)
    chamfer(top_edges, 1)
    # through hole + counterbore from top
    Cylinder(1.7, 30, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    with Locations((0, 0, 30)):
        Cylinder(3.25, 3.5, align=(Align.CENTER, Align.CENTER, Align.MAX), mode=Mode.SUBTRACT)
    # blind holes in +X face
    for z in (10, 20):
        with Locations(Plane(origin=(10, 0, z), z_dir=(-1, 0, 0))):
            Cylinder(1.25, 8, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
part = bp.part
