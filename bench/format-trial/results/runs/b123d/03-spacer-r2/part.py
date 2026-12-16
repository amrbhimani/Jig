from build123d import *
with BuildPart() as p:
    Cylinder(8, 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
    Cylinder(5, 8, align=(Align.CENTER, Align.CENTER, Align.MIN))
    top = p.faces().sort_by(Axis.Z)[-1]
    chamfer(top.edges().sort_by(SortBy.LENGTH)[-1], 0.5)
    Cylinder(2.6, 8, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
part = p.part
