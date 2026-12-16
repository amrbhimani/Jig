from build123d import *
with BuildPart() as bp:
    with BuildSketch():
        Rectangle(56, 40)
        fillet(vertices(), radius=4)
    extrude(amount=4)
    with BuildSketch(Plane.XY.offset(4)):
        with Locations((-16,-8),(-16,0),(-16,8),(-8,-8),(-8,0),(-8,8),(0,-8),(0,0),(0,8),(8,-8),(8,0),(8,8),(16,-8),(16,0),(16,8)):
            Circle(2.2)
        with Locations((0,15),(0,-15)):
            SlotCenterToCenter(24, 4.4)
    extrude(amount=-4, mode=Mode.SUBTRACT)
    with BuildSketch(Plane.XY.offset(4)):
        with Locations((26,0),(-26,0)):
            Rectangle(4, 12)
    extrude(amount=20)
part = bp.part
