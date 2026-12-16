from build123d import *
body = Cylinder(5, 8, align=(Align.CENTER, Align.CENTER, Align.MIN))
flange = Cylinder(8, 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
part = body + flange
top = part.faces().sort_by(Axis.Z)[-1]
part = chamfer(top.edges(), 0.5)
part = part - Cylinder(2.6, 8, align=(Align.CENTER, Align.CENTER, Align.MIN))
