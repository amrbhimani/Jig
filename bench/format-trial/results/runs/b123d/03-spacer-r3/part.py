from build123d import *
with BuildPart() as bp:
    Cylinder(8, 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
    Cylinder(5, 8, align=(Align.CENTER, Align.CENTER, Align.MIN))
    top = bp.faces().sort_by(Axis.Z)[-1]
    chamfer(top.edges(), 0.5)
    Cylinder(2.6, 8, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
part = bp.part
