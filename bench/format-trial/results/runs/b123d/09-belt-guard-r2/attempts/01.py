from build123d import *
outer = Box(80, 25, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))
top_edges = outer.edges().filter_by(Axis.Y).filter_by_position(Axis.Z, 29, 31)
outer = chamfer(top_edges, 4)
inner = Box(74, 25, 27, align=(Align.CENTER, Align.CENTER, Align.MIN))
part = outer - inner
for x in (-25, 25):
    part = part - Pos(x, 0, 27) * Cylinder(2.2, 3, align=(Align.CENTER, Align.CENTER, Align.MIN))
