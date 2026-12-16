from build123d import *
outer = Box(80,25,30,align=(Align.CENTER,Align.CENTER,Align.MIN))
inner = Box(74,25,27,align=(Align.CENTER,Align.CENTER,Align.MIN))
part = outer - inner
edges = part.edges().filter_by(Axis.Y).filter_by_position(Axis.Z,29.9,30.1)
edges = [e for e in edges if abs(abs(e.center().X)-40)<0.1]
part = chamfer(edges,4)
for x in (-25,25):
    part -= Pos(x,0,28.5)*Cylinder(2.2,10)
