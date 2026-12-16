# Funnel fence (build from spec)

approved-plan-fence.md is approved. Build the LEFT fence only, in Fusion, in a new document saved in `Jig/parts`. Use a builder subagent if you like. Don't touch any other document.

The approved plan follows.

---

# Funnel fence: approved plan (the user said "this is good" and "go build it")

A drop-in replacement for the two funnel wings where the intake feeds the transfer. Two mirror-image printed parts, PETG, one per side. Everything below was measured read-only in the robot copy.

## Measured facts

- Rail inner faces x = -107.74 and -204.26: the channel is 96.52 mm wide. The fence's throat face sits at x = -108.0 (0.26 mm inside the rail face, so the ball never meets a forward-facing step).
- Frame front at y = -222. Rail front edge at y = -182.0.
- Each fence bolts to the 6 mm inner wall with four M4 screws through an end plate, at y = -217 and z = -73.5, -93.7, -129.7, -143.5 (robot frame), and to the rail with two M4 screws through a tab, at y = -178 and z = -119 and -83.
- Star tips (radius 55.6 about the roller axis) clear the new fence top by 8.9 mm with the intake link horizontal.

## The part (part frame, mm; robot frame = part frame + (-156, -222, -159) for the LEFT part, x mirrored for the RIGHT part)

Coordinates (u, Y, Z): u runs across the robot from the inner wall (u = 156) toward the centre (u = 0), Y from the frame front backward, Z up from the bottom of the part.

- Wall, plan profile extruded Z 0 to 92: from N = (156, 0) a straight face, tangent to a circle of radius 4 centred at (52.0, 39.8), ending on the line u = 48 at (48.0, 39.8); wall 3.5 mm thick behind the face; end plate 4 mm thick (u 152 to 156) from Y 0 to 20.
- Face angle: 18.9° from the u axis (the old wings were 8°).
- Lip under the throat only: profile in Y-Z (16, 0) (16, 1) (31, 12) (39.8, 13.3) (39.8, 0), from u = 0 to 56.
- Tab for the rail screws: profile in Y-Z (36, 24) (48, 36) (48, 80) (36, 80), from u = 51.8 to 55.8. The sloped underside is a 45° print chamfer.
- Top relief so the stars clear: cut the region (u 99, Z 92) (136, 66) (152, 66) (152, 93) (99, 93). The end plate stays full height.
- End-plate holes: four M4 clearance holes along u at Y = 5, Z = 15.5, 29.3, 65.3, 85.5, through the end plate, with 8.8 mm head pockets from u = 126 to 152 on the same axes.
- Tab holes: two M4 clearance holes along u at Y = 44, Z = 40 and 76, through the tab only.
- Fits: M4 clearance hole 4.4 mm and head pocket 8.8 mm, as user parameters, so they can be changed after a fit test.
- Print orientation: bed face Z = 0, standing up. About 50 cm³ each. Fits the 256 mm bed.

## Names

- `Funnel fence - robot LEFT (+x) - PETG - print 1`
- `Funnel fence - robot RIGHT (-x) - PETG - print 1`

Save both in `Jig/parts`. The robot copy `bench-robot (copy)` is the active document now; it must not be modified.
