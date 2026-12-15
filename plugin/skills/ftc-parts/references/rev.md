# REV Robotics dimensions

Retrieved 2026-12-10. Every value is from the source in its row. 'not found' means no REV source was found; measure the vendor STEP in Fusion instead.

Notes on reading this file:
- "DR" = REV drawing PDF. Values in drawings are given as mm with inch in brackets; the mm value is copied here. REV drawing title blocks state the general tolerance: X ±0.50 mm, X.X ±0.10 mm, X.XX ±0.05 mm, angles ±2° (applies to every DR row below unless the drawing says otherwise).
- Where a drawing labels a dimension without naming the feature, the row says what the dimension line spans as drawn. Treat those as "read from the drawing", not as a REV-named feature.
- No unit conversions were done unless a row says so.

## Contents

1. [15mm extrusion and brackets](#1-15mm-extrusion-and-brackets)
2. [C Channel and U Channel](#2-c-channel-and-u-channel)
3. [M3 hardware](#3-m3-hardware)
4. [Shafts](#4-shafts)
5. [Bearings, hubs, shaft collars](#5-bearings-hubs-shaft-collars)
6. [Motors](#6-motors)
7. [Servos and servo horns](#7-servos-and-servo-horns)
8. [Electronics and battery](#8-electronics-and-battery)
9. [Power transmission](#9-power-transmission)
10. [Through Bore Encoder](#10-through-bore-encoder)
11. [Gaps](#gaps)

## 1. 15mm extrusion and brackets

### 15mm extrusion profile

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Profile outer size (height) | 15.0 | REV-41-1017 family | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Profile outer size (width) | 15.0 | REV-41-1017 family | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Slot opening width (gap between slot lips) | 3.5 | REV-41-1017 family | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Dimension spanning the side T-slot (drawing does not name it; dimension lines sit wider than the 3.5 opening, so it reads as the slot width behind the lips) | 5.7 | REV-41-1017 family | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Slot depth | not found | | |
| End holes (centre bore + 4 corner holes) | 5 x Ø2.5, "TAPPABLE TO M3" | REV-41-1017 family | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Corner-hole positions | not found (shown, not dimensioned) | | |
| Slots | on all four sides, accept M3 hardware | | [15mm Extrusion doc](https://docs.revrobotics.com/duo-build/structure/intro/15mm-extrusion) |
| What goes in the slot | M3 hex head screw slid along the slot (in place of a T-nut) | | [15mm Extrusion doc](https://docs.revrobotics.com/duo-build/structure/intro/15mm-extrusion) |
| End holes, docs wording | "5mm hole pitch", can be M3 tapped (wording unclear; see Gaps) | | [15mm Extrusion doc](https://docs.revrobotics.com/duo-build/structure/intro/15mm-extrusion) |
| Material | 6063-T5 aluminum | | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Length 120, 90° ends, clear | 120 | REV-41-1568 | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Length 150, 45° ends, clear | 150 | REV-41-1430 | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Length 225, 90° ends, clear | 225 | REV-41-1431 | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Length 420, 90° ends, clear | 420 | REV-41-1432 | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Length 1000, 90° ends, clear | 1000 | REV-41-1017 | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| Length 1000, 90° ends, black | 1000 | REV-41-1569 | [15mm Extrusion DR](https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf) |
| 15mm x 30mm extrusion, height x width | 15 x 30 | REV-41-1093 | [15mm Extrusions product page](https://www.revrobotics.com/15mm-extrusions/) |
| 15mm x 30mm extrusion lengths | 1 m (REV-41-1093 clear, REV-41-1586 black); 420 (REV-41-1587) | REV-41-1093, -1586, -1587 | [15mm Extrusions product page](https://www.revrobotics.com/15mm-extrusions/) |
| 15mm x 30mm slot / bore detail | not found (drawing exists, not read) | | [15mmx30mm Extrusion DR](https://www.revrobotics.com/content/docs/15mmx30mm-Extrusion-DR.pdf) |

### REV structure hole patterns (system-wide)

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Structural bracket hole pitch | M3 holes on an 8 mm pitch | | [Intro to Structure](https://docs.revrobotics.com/duo-build/structure/intro) |
| Motion Pattern | circular M3 hole pattern on a 16 mm diameter | | [Intro to Structure](https://docs.revrobotics.com/duo-build/structure/intro) |
| Extended Motion Pattern (C Channel, U Channel, Flat Plate) | modified circular M3 pattern on a 32 mm diameter | | [Intro to Structure](https://docs.revrobotics.com/duo-build/structure/intro) |
| Bearing seat (brackets) | 9 mm hole | | [Brackets doc](https://docs.revrobotics.com/duo-build/structure/brackets) |
| Bracket thickness, plastic | 3 | | [Brackets doc](https://docs.revrobotics.com/duo-build/structure/brackets) |
| Bracket thickness, metal | 2 | | [Brackets doc](https://docs.revrobotics.com/duo-build/structure/brackets) |

### 15mm Plastic 90 Degree Bracket

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Leg length (each leg, outer) | 46.5 | REV-41-1305 | [REV-41-1305 DR](https://www.revrobotics.com/content/docs/REV-41-1305-DR.pdf) |
| Leg width | 14.0 | REV-41-1305 | [REV-41-1305 DR](https://www.revrobotics.com/content/docs/REV-41-1305-DR.pdf) |
| Hole row centre from outer edge of leg | 7.0 | REV-41-1305 | [REV-41-1305 DR](https://www.revrobotics.com/content/docs/REV-41-1305-DR.pdf) |
| End hole centre from leg end | 7.5 | REV-41-1305 | [REV-41-1305 DR](https://www.revrobotics.com/content/docs/REV-41-1305-DR.pdf) |
| Hole pitch | 8.0 | REV-41-1305 | [REV-41-1305 DR](https://www.revrobotics.com/content/docs/REV-41-1305-DR.pdf) |
| Holes per leg (as drawn, corner hole shared) | 5 | REV-41-1305 | [REV-41-1305 DR](https://www.revrobotics.com/content/docs/REV-41-1305-DR.pdf) |
| Hole size | M3 CLEARANCE TYP. | REV-41-1305 | [REV-41-1305 DR](https://www.revrobotics.com/content/docs/REV-41-1305-DR.pdf) |
| Plate thickness | 3.0 | REV-41-1305 | [REV-41-1305 DR](https://www.revrobotics.com/content/docs/REV-41-1305-DR.pdf) |
| Raised features on underside (height) | 1.0 | REV-41-1305 | [REV-41-1305 DR](https://www.revrobotics.com/content/docs/REV-41-1305-DR.pdf) |
| Material | Nylon (PA66) | REV-41-1305 | [Plastic brackets product page](https://www.revrobotics.com/rev-41-1305/) |
| Hole grid spacing (product page) | 8mm | REV-41-1305 | [Plastic brackets product page](https://www.revrobotics.com/rev-41-1305/) |

### 15mm Metal 90 Degree Bracket V2

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Leg width | 15.0 | REV-41-1480 | [REV-41-1480 DR](https://www.revrobotics.com/content/docs/REV-41-1480-DR.pdf) |
| Hole row centre from leg edge | 7.5 | REV-41-1480 | [REV-41-1480 DR](https://www.revrobotics.com/content/docs/REV-41-1480-DR.pdf) |
| End hole centre from leg end | 4.0 | REV-41-1480 | [REV-41-1480 DR](https://www.revrobotics.com/content/docs/REV-41-1480-DR.pdf) |
| Hole pitch | 8.0 TYP. | REV-41-1480 | [REV-41-1480 DR](https://www.revrobotics.com/content/docs/REV-41-1480-DR.pdf) |
| Angle | 90.00° | REV-41-1480 | [REV-41-1480 DR](https://www.revrobotics.com/content/docs/REV-41-1480-DR.pdf) |
| Holes per leg (as drawn, corner hole shared) | 4 | REV-41-1480 | [REV-41-1480 DR](https://www.revrobotics.com/content/docs/REV-41-1480-DR.pdf) |
| Mounting holes | 3.4mm Diameter on 8mm Grid | REV-41-1480 | [Metal brackets product page](https://www.revrobotics.com/rev-41-1480/) |
| Thickness | 2mm | REV-41-1480 | [Metal brackets product page](https://www.revrobotics.com/rev-41-1480/) |
| Material | 6061 Aluminum | REV-41-1480 | [Metal brackets product page](https://www.revrobotics.com/rev-41-1480/) |

### 15mm Plastic Motion Bracket

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Width (bottom edge) | 39 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Height | 49 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Thickness | 3 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Underside raised features | 1 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Centre (bearing) hole | Ø9.10 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Motion-pattern holes | 6 x Ø3.40 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Motion-pattern hole offset (vertical, between hole rows as drawn) | 8 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Motion-pattern centre above bottom edge | 35 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Motion-pattern centre from left edge | 19.50 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Extrusion-mount holes (row of 4) | R1.70 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Extrusion-mount hole pitch | 8 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Last extrusion-mount hole from right edge | 7.50 | REV-41-1303 | [REV-41-1303 DR](https://www.revrobotics.com/content/docs/REV-41-1303-DR.pdf) |
| Motion pattern diameter (docs) | 16mm | | [Brackets doc](https://docs.revrobotics.com/duo-build/structure/brackets) |

### How 15mm extrusion and its brackets connect

Each face of the 15 mm square extrusion has a slot with a 3.5 mm opening. REV says to slide an M3 hex-head screw into the slot, head inside, in place of a T-nut. An M3 nut also fits the slot (the C Channel doc states this for its 15 mm slots). The slot runs the full length, so a fastener can sit at any point along the extrusion. Across the face, the fastener is always on the face centreline, 7.5 mm from either edge. REV brackets have M3 clearance holes (3.4 mm on the metal brackets) on an 8 mm grid. The hole row sits on the centreline of a leg that is 15 mm wide (metal, holes 7.5 mm from the edge) or 14 mm wide (plastic, holes 7.0 mm from the outer edge). So when a leg lies flat on an extrusion face with edges aligned, every hole sits over the slot. The bolt goes through the bracket hole into a nut or screw head in the slot. The plastic brackets have 1.0 mm raised features on the underside. The drawings do not name them. My guess is that they key into the slot, but check against the STEP.

To bolt a printed part to the extrusion:
- Put M3 clearance holes on a line 7.5 mm from the edge of the part that matches the extrusion face.
- Space the holes in multiples of 8 mm so the part also lines up with REV brackets.
- Leave room for the head or nut that sits inside the slot.

The extrusion ends have a centre hole and four corner holes, all Ø2.5 and tappable to M3, for end-on mounting. The corner-hole positions are not dimensioned, so measure them from the STEP. The slot depth is not published either, so get the maximum screw protrusion into the slot from the STEP. The only REV screw sold for the slot, the T-Slot Screw, is M3 x 8 mm.

## 2. C Channel and U Channel

REV sells both for FTC (DUO line).

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| C Channel height | 45mm | REV-41-1760 family | [C Channel product page](https://www.revrobotics.com/45mm-x-15mm-C-Channels/) |
| C Channel width | 15mm | REV-41-1760 family | [C Channel product page](https://www.revrobotics.com/45mm-x-15mm-C-Channels/) |
| C Channel lengths | 88 (-1772), 152 (-1770), 248 (-1767), 312 (-1765), 376 (-1763), 408 (-1762), 440 (-1761), 1 m (-1760) | REV-41-1760 to -1772 | [C Channel product page](https://www.revrobotics.com/45mm-x-15mm-C-Channels/) |
| C Channel material | 6063 aluminum | | [C Channel doc](https://docs.revrobotics.com/duo-build/structure/intro/15mm-x-45mm-c-channel) |
| C Channel 15mm-side slots | accept M3 hex-head bolts or nuts (no T-nut) | | [C Channel doc](https://docs.revrobotics.com/duo-build/structure/intro/15mm-x-45mm-c-channel) |
| C Channel mounting locations | every 16mm | | [C Channel doc](https://docs.revrobotics.com/duo-build/structure/intro/15mm-x-45mm-c-channel) |
| U Channel height | 45mm | REV-41-1740 family | [U Channel product page](https://www.revrobotics.com/45mm-u-channels/) |
| U Channel width | 45mm | REV-41-1740 family | [U Channel product page](https://www.revrobotics.com/45mm-u-channels/) |
| U Channel lengths | 24 (-1755), 56 (-1753), 88 (-1752), 152 (-1750), 248 (-1747), 312 (-1745), 376 (-1743), 408 (-1742), 440 (-1741), 1 m (-1740) | REV-41-1740 to -1755 | [U Channel product page](https://www.revrobotics.com/45mm-u-channels/) |
| U Channel material | 6063-T6 aluminum | | [U Channel product page](https://www.revrobotics.com/45mm-u-channels/) |
| U Channel top | Motion Pattern (M3 holes on 16mm circle) repeating; slots accept M3 hex-head bolts or nuts | | [U Channel doc](https://docs.revrobotics.com/duo-build/structure/intro/45mm-x-45mm-u-channel) |
| U Channel sides | Extended Motion Pattern | | [U Channel doc](https://docs.revrobotics.com/duo-build/structure/intro/45mm-x-45mm-u-channel) |
| U Channel mounting locations | every 16mm | | [U Channel doc](https://docs.revrobotics.com/duo-build/structure/intro/45mm-x-45mm-u-channel) |
| Channel centre-line holes | M3 holes on an 8mm pitch | | [Intro to Structure](https://docs.revrobotics.com/duo-build/structure/intro) |
| Channel hole triangle | equilateral triangle with 8mm sides | | [Intro to Structure](https://docs.revrobotics.com/duo-build/structure/intro) |
| Channel bearing seat | every 16mm a centre hole opens to a 9mm bearing seat | | [Intro to Structure](https://docs.revrobotics.com/duo-build/structure/intro) |
| Wall thickness (C and U) | not found | | |
| Channel hole diameter (exact) | not found ("M3") | | |
| Channel drawing PDF | not found (product pages list STEP and Onshape only) | | |

## 3. M3 hardware

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Hex cap screw thread | M3 x 0.5 | REV-41-1359 etc. | [M3 Hex Cap Screws](https://www.revrobotics.com/M3-Hex-Cap-Screws/) |
| Hex cap screw head | "5.5mm Hex Width, 2mm Height" | REV-41-1359 etc. | [M3 Hex Cap Screws](https://www.revrobotics.com/M3-Hex-Cap-Screws/) |
| Hex cap screw length definition | tip to underside of hex cap | | [M3 Hex Cap Screws](https://www.revrobotics.com/M3-Hex-Cap-Screws/) |
| Hex cap screw lengths | 6 (-1713), 8 (-1359), 10 (-1123), 16 (-1360), 20 (-1124), 25 (-1715), 35 (-1125) | REV-41-1713/1359/1123/1360/1124/1715/1125 | [M3 Hex Cap Screws](https://www.revrobotics.com/M3-Hex-Cap-Screws/) |
| Hex cap screw material | Corrosion Resistant Zinc Plated Steel | | [M3 Hex Cap Screws](https://www.revrobotics.com/M3-Hex-Cap-Screws/) |
| T-Slot Screw length | 8.0 | REV-41-1907 | [REV-41-1907 DR](https://www.revrobotics.com/content/docs/REV-41-1907-DR.pdf) |
| T-Slot Screw head, across flats | 3.2 (head is an elongated hex) | REV-41-1907 | [REV-41-1907 DR](https://www.revrobotics.com/content/docs/REV-41-1907-DR.pdf) |
| T-Slot Screw head, 5.5 dimension (across the opposite flat pair of the elongated hex) | 5.5 | REV-41-1907 | [REV-41-1907 DR](https://www.revrobotics.com/content/docs/REV-41-1907-DR.pdf) |
| T-Slot Screw thread | M3 x 0.5 | REV-41-1907 | [T-Slot Screw product page](https://www.revrobotics.com/rev-41-1907-pk25/) |
| T-Slot Screw head height | not found | | |
| M3 plain nut width | 5.5mm | REV-41-1126 | [M3 Nuts](https://www.revrobotics.com/M3-Nuts/) |
| M3 plain nut height | 2.4mm | REV-41-1126 | [M3 Nuts](https://www.revrobotics.com/M3-Nuts/) |
| M3 nyloc nut width (across flats) | 5.5 | REV-41-1361 | [REV-41-1361 DR](https://revrobotics.com/content/docs/REV-41-1361-DR.pdf) |
| M3 nyloc nut height, drawing | 4.0 | REV-41-1361 | [REV-41-1361 DR](https://revrobotics.com/content/docs/REV-41-1361-DR.pdf) |
| M3 nyloc nut height, product page (disagrees with drawing) | 4.4mm | REV-41-1361 | [M3 Nuts](https://www.revrobotics.com/M3-Nuts/) |
| Nut thread | M3 x 0.5 | REV-41-1126, -1361 | [M3 Nuts](https://www.revrobotics.com/M3-Nuts/) |
| Driver/wrench size for M3 hex heads and nuts | 5.5mm nut driver / wrench | REV-41-1119, REV-41-1374 | [M3 Hardware doc](https://docs.revrobotics.com/duo-build/structure/m3-hardware) |
| Allen sizes listed | 1.5, 2, 2.5 | | [M3 Hardware doc](https://docs.revrobotics.com/duo-build/structure/m3-hardware) |
| UltraPlanetary screws | M3 x 8mm Button Head (2), M3 x 40mm Cap Head (6) | REV-41-1609 | [REV-41-1600 DR](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| Set screw | M3 x 10mm nylon patch set screw | REV-41-1712 | [Fasteners category](https://www.revrobotics.com/ftc/hardware/fasteners/) |
| M3 washer | stainless; dimensions not found | REV-41-2886 | [Fasteners category](https://www.revrobotics.com/ftc/hardware/fasteners/) |
| Standoff hex, flat to flat | 5.5 | REV-41-1489 to -1495 | [M3 Standoffs DR](https://www.revrobotics.com/content/docs/M3-Hex-Standoffs-DR.pdf) |
| Standoff thread | M3 x 0.5mm (female) | REV-41-1489 to -1495 | [M3 Standoffs DR](https://www.revrobotics.com/content/docs/M3-Hex-Standoffs-DR.pdf) |
| Standoff thread depth | 10mm | REV-41-1489 to -1495 | [M3 Standoffs product page](https://www.revrobotics.com/rev-41-1492/) |
| Standoff lengths | 15 (-1489), 25 (-1490), 30 (-1491), 40 (-1492), 45 (-1493), 60 (-1494), 420 (-1495) | REV-41-1489 to -1495 | [M3 Standoffs DR](https://www.revrobotics.com/content/docs/M3-Hex-Standoffs-DR.pdf) |
| Standoff material | 6063 aluminum, black anodized | | [M3 Standoffs DR](https://www.revrobotics.com/content/docs/M3-Hex-Standoffs-DR.pdf) |
| Button head / countersunk screw head sizes | not found | | |

## 4. Shafts

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Hex shaft size | "5mm Hex" (REV does not say whether this is across flats) | REV-41-1347 etc. | [Hex shaft product page](https://www.revrobotics.com/rev-41-1347/) |
| Hex shaft across flats (explicit) | not found | | |
| Hex shaft across corners | not found | | |
| Hex shaft tolerance | not found ("precision ground" only) | | [Shaft doc](https://docs.revrobotics.com/duo-build/motion/intro/shaft) |
| Hex shaft material | Stainless Steel (SUS303) | | [Hex shaft product page](https://www.revrobotics.com/rev-41-1347/) |
| Hex shaft lengths | 75 (-1347), 90 (-1348), 135 (-1349), 400 (-1362) | REV-41-1347/1348/1349/1362 | [Hex shaft product page](https://www.revrobotics.com/rev-41-1347/) |
| Mating hex bore across flats, REV through-bore bearing (for reference) | 5.0 | REV-41-1326 / -1329 | [REV-41-1329 DR](https://www.revrobotics.com/content/docs/REV-41-1329-DR.pdf) |
| Mating hex bore, High Strength Hex Hub (for reference) | 5.05 | REV-41-1147 | [REV-41-1147 DR](https://revrobotics.com/content/docs/REV-41-1147-DR.pdf) |
| Hex spacers | Delrin, 5mm hex centre, 3 lengths (lengths/OD not found) | | [Shaft doc](https://docs.revrobotics.com/duo-build/motion/intro/shaft) |
| Other FTC shaft profiles | none found in the DUO docs. MAXSpline/Ultra 90 are ION/FRC (not checked). The Through Bore Encoder's default bore is 1/2in hex with a 5mm hex insert | | [TBE product page](https://www.revrobotics.com/rev-11-1271/) |

## 5. Bearings, hubs, shaft collars

REV's FTC 5 mm hex bearings are plastic (acetal) through-bore bearings. REV did not show a 5 mm hex flanged ball bearing in the DUO docs. For a ball bearing, REV sells an 8 x 12 flanged bearing plus a 5mm hex to 8mm insert.

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Through Bore Bearing Short: hex ID | 5.0 | REV-41-1326 | [REV-41-1326 DR](https://www.revrobotics.com/content/docs/REV-41-1326-DR.pdf) |
| Short: bearing OD | 9.0 | REV-41-1326 | [REV-41-1326 DR](https://www.revrobotics.com/content/docs/REV-41-1326-DR.pdf) |
| Short: flange OD | 13.0 | REV-41-1326 | [REV-41-1326 DR](https://www.revrobotics.com/content/docs/REV-41-1326-DR.pdf) |
| Short: flange thickness | 2.0 | REV-41-1326 | [REV-41-1326 DR](https://www.revrobotics.com/content/docs/REV-41-1326-DR.pdf) |
| Short: bearing (barrel) length | 3.0 | REV-41-1326 | [REV-41-1326 DR](https://www.revrobotics.com/content/docs/REV-41-1326-DR.pdf) |
| Through Bore Bearing Long: hex ID | 5.0 | REV-41-1329 | [REV-41-1329 DR](https://www.revrobotics.com/content/docs/REV-41-1329-DR.pdf) |
| Long: bearing OD | 9.0 | REV-41-1329 | [REV-41-1329 DR](https://www.revrobotics.com/content/docs/REV-41-1329-DR.pdf) |
| Long: flange OD | 13.0 | REV-41-1329 | [REV-41-1329 DR](https://www.revrobotics.com/content/docs/REV-41-1329-DR.pdf) |
| Long: flange thickness | 2.0 | REV-41-1329 | [REV-41-1329 DR](https://www.revrobotics.com/content/docs/REV-41-1329-DR.pdf) |
| Long: bearing (barrel) length | 9.0 | REV-41-1329 | [REV-41-1329 DR](https://www.revrobotics.com/content/docs/REV-41-1329-DR.pdf) |
| Through-bore bearings, product page (lists one set of values for both Short and Long; disagrees with the Long drawing) | Bearing surface OD 9mm, ID 5mm Hex, bearing surface width 3mm, overall width 5mm | REV-41-1326, -1329 | [Through Bore Bearing product page](https://www.revrobotics.com/rev-41-1326/) |
| Through-bore bearing material | Acetal (Delrin/POM) | | [Through Bore Bearing product page](https://www.revrobotics.com/rev-41-1326/) |
| Plastic bearing max OD / mating hole | max 9mm OD, fits 9mm hole | | [Bearings doc](https://docs.revrobotics.com/duo-build/motion/intro/bearings) |
| 8 x 12 flanged ball bearing ID | 8.0 | REV-49-1559 | [REV-49-1559 DR](https://www.revrobotics.com/content/docs/REV-49-1559-DR.pdf) |
| 8 x 12 bearing OD | 12.0 | REV-49-1559 | [REV-49-1559 DR](https://www.revrobotics.com/content/docs/REV-49-1559-DR.pdf) |
| 8 x 12 bearing flange OD | 13.6 | REV-49-1559 | [REV-49-1559 DR](https://www.revrobotics.com/content/docs/REV-49-1559-DR.pdf) |
| 8 x 12 bearing flange thickness | 0.8 | REV-49-1559 | [REV-49-1559 DR](https://www.revrobotics.com/content/docs/REV-49-1559-DR.pdf) |
| 8 x 12 bearing overall width | 3.5 | REV-49-1559 | [REV-49-1559 DR](https://www.revrobotics.com/content/docs/REV-49-1559-DR.pdf) |
| 5mm Hex to 8mm Bearing Insert | exists; dimensions not found | REV-41-1528 | [Bearings doc](https://docs.revrobotics.com/duo-build/motion/intro/bearings) |
| 15mm Metal Ball Bearing Mount V2 bore | 12mm ID hole | REV-41-1452 | [Bearings doc](https://docs.revrobotics.com/duo-build/motion/intro/bearings) |
| 5mm Hex Bearing Block | exists; dimensions not found | REV-41-1683 | [Bearings doc](https://docs.revrobotics.com/duo-build/motion/intro/bearings) |
| High Strength Hex Hub: hex bore (across the flats, as drawn) | 5.05 | REV-41-1147 | [REV-41-1147 DR](https://revrobotics.com/content/docs/REV-41-1147-DR.pdf) |
| Hex Hub flange OD | Ø21 | REV-41-1147 | [REV-41-1147 DR](https://revrobotics.com/content/docs/REV-41-1147-DR.pdf) |
| Hex Hub flange thickness | 3.20 | REV-41-1147 | [REV-41-1147 DR](https://revrobotics.com/content/docs/REV-41-1147-DR.pdf) |
| Hex Hub boss length | 7 | REV-41-1147 | [REV-41-1147 DR](https://revrobotics.com/content/docs/REV-41-1147-DR.pdf) |
| Hex Hub bolt circle | Ø16 | REV-41-1147 | [REV-41-1147 DR](https://revrobotics.com/content/docs/REV-41-1147-DR.pdf) |
| Hex Hub holes on bolt circle | 2 x Ø2.49 | REV-41-1147 | [REV-41-1147 DR](https://revrobotics.com/content/docs/REV-41-1147-DR.pdf) |
| Hex Hub pins | 2 x Ø3, protrude 5, set at 180° | REV-41-1147 | [REV-41-1147 DR](https://revrobotics.com/content/docs/REV-41-1147-DR.pdf) |
| Hex Hub retaining screws | M3 Hex Cap Screws REV-41-1360 from back side | REV-41-1147 | [Hex Hub product page](https://www.revrobotics.com/rev-41-1147/) |
| Shaft Collar bore | 6.0 | REV-41-1327 | [REV-41-1327 DR](https://revrobotics.com/content/docs/REV-41-1327-DR.pdf) |
| Shaft Collar OD | 13.0 | REV-41-1327 | [REV-41-1327 DR](https://revrobotics.com/content/docs/REV-41-1327-DR.pdf) |
| Shaft Collar width | 8.0 | REV-41-1327 | [REV-41-1327 DR](https://revrobotics.com/content/docs/REV-41-1327-DR.pdf) |
| Shaft Collar screw | M3 set screw (M3 thread also takes a hex cap bolt) | REV-41-1327 | [Shaft doc](https://docs.revrobotics.com/duo-build/motion/intro/shaft) |
| Slim Shaft Collar bore | 6.0 | REV-41-1629 | [REV-41-1629 DR](https://revrobotics.com/content/docs/REV-41-1629-DR.pdf) |
| Slim Shaft Collar OD | 11.3 | REV-41-1629 | [REV-41-1629 DR](https://revrobotics.com/content/docs/REV-41-1629-DR.pdf) |
| Slim Shaft Collar width | 4.5 | REV-41-1629 | [REV-41-1629 DR](https://revrobotics.com/content/docs/REV-41-1629-DR.pdf) |
| Slim Shaft Collar set screw | M3 x 0.5, 1.5 hex socket | REV-41-1629 | [REV-41-1629 DR](https://revrobotics.com/content/docs/REV-41-1629-DR.pdf) |
| Locking Motion Hub | exists; dimensions not found | REV-41-1719 | [Shaft doc](https://docs.revrobotics.com/duo-build/motion/intro/shaft) |

## 6. Motors

### HD Hex Motor (REV-41-1291) and UltraPlanetary (REV-41-1600)

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Motor body diameter, drawing | Ø38.8 | REV-41-1291 | [REV-41-1291 DR](https://www.revrobotics.com/content/docs/REV-41-1291-DR.PDF) |
| Motor body diameter, docs/product page (disagrees with drawing) | 37mm | REV-41-1291 | [HD Hex Motor doc](https://docs.revrobotics.com/duo-build/motion/motors/hd-hex-motor) |
| Motor length (face to back, excluding connector) | 74.0 | REV-41-1291 | [REV-41-1291 DR](https://www.revrobotics.com/content/docs/REV-41-1291-DR.PDF) |
| Face mounting holes | 2 x M3 x 0.5, 3.5 deep, TYP. | REV-41-1291 | [REV-41-1291 DR](https://www.revrobotics.com/content/docs/REV-41-1291-DR.PDF) |
| Face mounting hole spacing (centre to centre, diametrically opposite) | 25.0 | REV-41-1291 | [REV-41-1291 DR](https://www.revrobotics.com/content/docs/REV-41-1291-DR.PDF) |
| Face boss / pilot diameter | Ø13.0 | REV-41-1291 | [REV-41-1291 DR](https://www.revrobotics.com/content/docs/REV-41-1291-DR.PDF) |
| Motor output shaft (bare motor) | Ø3.2, press-on pinion | REV-41-1291 | [REV-41-1291 DR](https://www.revrobotics.com/content/docs/REV-41-1291-DR.PDF) |
| UltraPlanetary overall length, 0 cartridges (motor back to output face) | 90 | REV-41-1600 | [REV-41-1600 DR p.3](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| UltraPlanetary overall length, 1 cartridge | 100 | REV-41-1600 | [REV-41-1600 DR p.3](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| UltraPlanetary overall length, 2 cartridges | 110 | REV-41-1600 | [REV-41-1600 DR p.3](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| UltraPlanetary overall length, 3 cartridges | 120 | REV-41-1600 | [REV-41-1600 DR p.3](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| Output boss protrusion beyond those lengths (all configs) | 6 | REV-41-1600 | [REV-41-1600 DR p.3](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| Cartridge thickness | 10 (docs: "nominally 10mm") | REV-41-1601/1602/1603 | [REV-41-1601-1603 DR](https://revrobotics.com/content/docs/REV-41-1601-1603-DR.pdf) |
| Cartridge across flats | 38.0 | REV-41-1601/1602/1603 | [REV-41-1601-1603 DR](https://revrobotics.com/content/docs/REV-41-1601-1603-DR.pdf) |
| Cartridge M3 screw circle | Ø37.0 | REV-41-1601/1602/1603 | [REV-41-1601-1603 DR](https://revrobotics.com/content/docs/REV-41-1601-1603-DR.pdf) |
| Output cartridge thickness | 17 | REV-41-1604 | [REV-41-1600 DR p.2](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| Output boss diameter | Ø22 | REV-41-1604 | [REV-41-1600 DR p.2](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| Output boss protrusion | 6 | REV-41-1604 | [REV-41-1600 DR p.2](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| Output face, inner pattern | REV Motion Pattern, Ø16, M3x0.5, 7 deep | REV-41-1604 | [REV-41-1600 DR p.2](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| Output face, outer pattern | Ø32, M3x0.5, 10 deep | REV-41-1604 | [REV-41-1600 DR p.2](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| Output bore | Female 5mm Hex | REV-41-1604 | [REV-41-1600 DR p.2](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| Included output shaft | 5mm x 75mm Hex Shaft | REV-41-1347 | [REV-41-1600 DR p.1](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| Gear module / input-output gears | M0.55, 13 tooth | | [UltraPlanetary Features](https://docs.revrobotics.com/rev-crossover-products/ultraplanetary/features) |
| Cartridge ratios (nominal → actual) | 3:1 → 84/29 (2.89:1); 4:1 → 76/21 (3.61:1); 5:1 → 68/13 (5.23:1) | REV-41-1601/1602/1603 | [REV-41-1600 DR p.2](https://www.revrobotics.com/content/docs/REV-41-1600-DR.pdf) |
| UltraPlanetary mounting brackets | Flat REV-41-1624, Bent REV-41-1623, Long Reach REV-41-1625, Outside REV-41-1621; nominally 3mm thick 5052 aluminum | REV-41-1621/1623/1624/1625 | [UltraPlanetary Brackets](https://docs.revrobotics.com/rev-crossover-products/ultraplanetary/brackets) |
| UltraPlanetary bracket hole patterns | not found (drawings exist, e.g. REV-41-1621-DR, not read) | | |
| Legacy 20:1 / 40:1 Spur gearbox output | 5mm hex, 40mm long | REV-41-1064 / -1065 | [HD Hex Motor doc](https://docs.revrobotics.com/duo-build/motion/motors/hd-hex-motor) |
| Legacy Spur gearbox mounting holes | 10 x M3 tapped, use 5mm length or shorter bolt | REV-41-1064 / -1065 | [HD Hex Motor doc](https://docs.revrobotics.com/duo-build/motion/motors/hd-hex-motor) |
| Legacy 20:1 Planetary mounting holes | 14mm bolt circle | REV-41-1211 | [HD Hex Motor doc](https://docs.revrobotics.com/duo-build/motion/motors/hd-hex-motor) |
| Legacy 20:1 Planetary output | 5mm hex, 40mm long | REV-41-1211 | [HD Hex Motor doc](https://docs.revrobotics.com/duo-build/motion/motors/hd-hex-motor) |

### Core Hex Motor (REV-41-1300)

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Body length | 95.72 | REV-41-1300 | [REV-41-1300 DR](https://www.revrobotics.com/content/docs/REV-41-1300-DR.pdf) |
| Body height (face view) | 36.47 | REV-41-1300 | [REV-41-1300 DR](https://www.revrobotics.com/content/docs/REV-41-1300-DR.pdf) |
| Body thickness (face to face) | 34.50 | REV-41-1300 | [REV-41-1300 DR](https://www.revrobotics.com/content/docs/REV-41-1300-DR.pdf) |
| Output axis to bottom edge | 16.48 | REV-41-1300 | [REV-41-1300 DR](https://www.revrobotics.com/content/docs/REV-41-1300-DR.pdf) |
| Output-face mounting holes | 6 x Ø2.46 on Ø16 circle (the Motion Pattern) | REV-41-1300 | [REV-41-1300 DR](https://www.revrobotics.com/content/docs/REV-41-1300-DR.pdf) |
| Output hex bore (dimension "5" across the hex, as drawn) | 5 | REV-41-1300 | [REV-41-1300 DR](https://www.revrobotics.com/content/docs/REV-41-1300-DR.pdf) |
| Output | 5mm Female Hex; shaft can pass into or through | REV-41-1300 | [Core Hex product page](https://www.revrobotics.com/rev-41-1300/) |
| Mounting faces | two faces (both sides); motion pattern clocked for 12 motor angles | REV-41-1300 | [Core Hex Motor doc](https://docs.revrobotics.com/duo-build/motion/motors/core-hex-motor) |
| Mounting hole thread / depth | not found (drawing gives Ø2.46 only) | | |
| Other body holes (4 shown in face view) | positions not dimensioned; not found | | |

## 7. Servos and servo horns

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Smart Robot Servo (V1) dimensions | 40.2mm x 20.0mm x 38.0mm (axes not labelled) | REV-41-1097 | [SRS doc](https://docs.revrobotics.com/rev-crossover-products/servo/srs) |
| SRS (V1) output spline | 25T | REV-41-1097 | [SRS doc](https://docs.revrobotics.com/rev-crossover-products/servo/srs) |
| SRS (V1) mounting hole spacing / size | not found | REV-41-1097 | |
| SRS V2 body width | 20.2 | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 overall length across mounting tabs | 54.0 | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 mounting holes | 4x Ø4.5 THRU (open-ended slots on tab ends, as drawn) | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 hole spacing across width | 10.0 TYP | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 output axis to near hole row | 14.7 TYP | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 output axis to far hole row | 34.8 TYP | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 hole-row spacing (derived 14.7 + 34.8; not stated by REV) | 49.5 (derived) | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 hole centre to tab end | 2.3 TYP | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 dimension labelled 5.0 TYP (spans one tab hole, top view) | 5.0 | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 mounting tab thickness | 2.8 | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 case bottom to underside of tab | 26.4 (reference) | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 heights from spline top (ordinates): spline top / step / case top / tab top / case bottom | 0.0 / 4.2 / 5.7 / 14.3 / 43.6 | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 spline | H25T 3F Standard Servo Spline | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 spline screw | M3x0.5, 6.00 deep (do not exceed) | REV-41-3334 / -3336 | [SRS V2 DR](https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF) |
| SRS V2 body size (spec page) | 40.2mm x 20mm x 38mm | | [SRS V2 specs](https://docs.revrobotics.com/rev-crossover-products/servo/smart-robot-servo-v2/srs-v2-specifications) |
| Aluminum Servo Horn V2 OD | Ø40.0 | REV-41-1828 | [REV-41-1828 DR](https://revrobotics.com/content/docs/REV-41-1828-DR.pdf) |
| Horn outer hole circle (M3 CLEARANCE) | Ø32.0 | REV-41-1828 | [REV-41-1828 DR](https://revrobotics.com/content/docs/REV-41-1828-DR.pdf) |
| Horn inner hole circle (M3 x 0.5 tapped, Motion Pattern) | Ø16.0 | REV-41-1828 | [REV-41-1828 DR](https://revrobotics.com/content/docs/REV-41-1828-DR.pdf) |
| Horn centre hub feature | Ø8.5 | REV-41-1828 | [REV-41-1828 DR](https://revrobotics.com/content/docs/REV-41-1828-DR.pdf) |
| Horn plate thickness | 3.5 | REV-41-1828 | [REV-41-1828 DR](https://revrobotics.com/content/docs/REV-41-1828-DR.pdf) |
| Horn hub height beyond plate | 3.5 | REV-41-1828 | [REV-41-1828 DR](https://revrobotics.com/content/docs/REV-41-1828-DR.pdf) |
| Horn overall thickness | 7.0 | REV-41-1828 | [REV-41-1828 DR](https://revrobotics.com/content/docs/REV-41-1828-DR.pdf) |
| Horn hole counts per circle | not stated (count from drawing image or STEP) | REV-41-1828 | |
| 15mm Plastic Servo Bracket | M3 clearance, 8mm grid, 3mm bolt area; full drawing not read | REV-41-1319 | [Motion brackets product page](https://www.revrobotics.com/rev-41-1303/) |

## 8. Electronics and battery

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Control Hub outline | 143 x 103 | REV-31-1595 | [Control System dimensions doc (image)](https://docs.revrobotics.com/duo-control/control-system-overview/dimensions) |
| Control Hub height | 29.5 | REV-31-1595 | [Control System dimensions doc (image)](https://docs.revrobotics.com/duo-control/control-system-overview/dimensions) |
| Control Hub mounting hole spacing | 128 x 88 (hole centres) | REV-31-1595 | [Control System dimensions doc (image)](https://docs.revrobotics.com/duo-control/control-system-overview/dimensions) |
| Control Hub mounting holes | M3 Thru Hole, x4, 3.4 mm Diameter | REV-31-1595 | [Control System dimensions doc (image)](https://docs.revrobotics.com/duo-control/control-system-overview/dimensions) |
| Expansion Hub size | 143 mm × 103 mm × 29.5 mm | REV-31-1153 | [Expansion Hub product page](https://www.revrobotics.com/rev-31-1153/) |
| Expansion Hub mounting holes | "16 mm spacing" (meaning unclear; see Gaps) | REV-31-1153 | [Expansion Hub basics](https://docs.revrobotics.com/duo-control/control-system-overview/expansion-hub-basics) |
| Expansion Hub weight | 209 g | REV-31-1153 | [Expansion Hub basics](https://docs.revrobotics.com/duo-control/control-system-overview/expansion-hub-basics) |
| Slim Battery max length | 113.5 | REV-31-1302 | [REV-31-1302 DR](https://www.revrobotics.com/content/docs/REV-31-1302-DR.pdf) |
| Slim Battery max width | 90.5 | REV-31-1302 | [REV-31-1302 DR](https://www.revrobotics.com/content/docs/REV-31-1302-DR.pdf) |
| Slim Battery max thickness | 23 | REV-31-1302 | [REV-31-1302 DR](https://www.revrobotics.com/content/docs/REV-31-1302-DR.pdf) |
| Slim Battery lead length (excl. XT30) | 150 | REV-31-1302 | [Slim Battery product page](https://www.revrobotics.com/rev-31-1302/) |
| Slim Battery weight | 567g | REV-31-1302 | [Slim Battery product page](https://www.revrobotics.com/rev-31-1302/) |
| Slim Battery connector, product page | XT30 (female) | REV-31-1302 | [Slim Battery product page](https://www.revrobotics.com/rev-31-1302/) |
| Slim Battery connector, drawing (disagrees) | XT30 - Male | REV-31-1302 | [REV-31-1302 DR](https://www.revrobotics.com/content/docs/REV-31-1302-DR.pdf) |

## 9. Power transmission

### GT2 timing belts and pulleys

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Belt pitch / profile | GT2 3mm | | [Timing belts doc](https://docs.revrobotics.com/duo-build/motion/timing-belts-and-pulleys) |
| Belt width | 9mm | REV-41-1797 to -1804 | [GT2 Belts product page](https://www.revrobotics.com/GT2-3mm-Pitch-Belts/) |
| Belt 55T | 165 | REV-41-1797 | [GT2 Belts product page](https://www.revrobotics.com/GT2-3mm-Pitch-Belts/) |
| Belt 85T | 255 | REV-41-1798 | [GT2 Belts product page](https://www.revrobotics.com/GT2-3mm-Pitch-Belts/) |
| Belt 105T | 315 | REV-41-1799 | [GT2 Belts product page](https://www.revrobotics.com/GT2-3mm-Pitch-Belts/) |
| Belt 120T | 360 | REV-41-1800 | [GT2 Belts product page](https://www.revrobotics.com/GT2-3mm-Pitch-Belts/) |
| Belt 145T | 435 | REV-41-1801 | [GT2 Belts product page](https://www.revrobotics.com/GT2-3mm-Pitch-Belts/) |
| Belt 184T | 552 | REV-41-1804 | [GT2 Belts product page](https://www.revrobotics.com/GT2-3mm-Pitch-Belts/) |
| Belt 210T | 630 | REV-41-1802 | [GT2 Belts product page](https://www.revrobotics.com/GT2-3mm-Pitch-Belts/) |
| Belt 270T | 810 | REV-41-1803 | [GT2 Belts product page](https://www.revrobotics.com/GT2-3mm-Pitch-Belts/) |
| Centre distance formula (GT2) | (T − P) × 1.5 = C2C (T belt teeth, P pulley teeth, equal pulleys) | | [Timing belts doc](https://docs.revrobotics.com/duo-build/motion/timing-belts-and-pulleys) |
| Pulley tooth counts | 12 (REV-41-1668, no flanges), 24, 30, 36, 48, 60 | REV-41-1668, REV-45-1823 to -1827 | [GT2 Pulleys product page](https://www.revrobotics.com/GT2-3mm-Pitch-Pulleys/) |
| 24T pitch dia / flange OD | 22.9 / 26.9 | REV-45-1823 (REV-41-1669 & -1670) | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| 30T pitch dia / flange OD | 28.7 / 32.6 | REV-45-1824 (REV-41-1671 & -1672) | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| 36T pitch dia / flange OD | 34.4 / 38.4 | REV-45-1825 (REV-41-1673 & -1674) | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| 48T pitch dia / flange OD | 45.8 / 49.8 | REV-45-1826 (REV-41-1675 & -1676) | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| 60T pitch dia / flange OD | 55.4 / 61.3 | REV-45-1827 | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| Pulley (flanged part) hub feature | Ø8.9 | REV-45-1823 to -1827 | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| Pulley bolt circle | Ø16.0 | REV-45-1823 to -1827 | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| Pulley insert holes | M3 CLEARANCE TYP., Ø16.0 TYP. circle | REV-45-1823 to -1827 | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| Pulley (flanged part) side-view dims | 7.5 and 5.3 (as drawn) | REV-45-1823 to -1827 | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| Pulley insert side-view dims | 13.2 overall, 10.1 (as drawn) | REV-45-1823 to -1827 | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| Pulley bore | 5mm hex (shown in drawing; size not dimensioned) | | [GT2 Pulley DR](https://www.revrobotics.com/content/docs/GT2-Timing-Belt-Pulley-DR.pdf) |
| Pulley material | POM / Acetal | | [GT2 Pulleys product page](https://www.revrobotics.com/GT2-3mm-Pitch-Pulleys/) |
| 12T pulley dims | not found (drawing REV-41-1668-DR exists, not read) | REV-41-1668 | |

### #25 chain and plastic sprockets

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Chain size | #25 | REV-41-1365 | [Plastic Sprockets product page](https://www.revrobotics.com/DUO-Plastic-25-Sprockets/) |
| 10T pitch dia / OD with chain | 20.2 / 24.1 | REV-41-1338 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| 15T pitch dia / OD with chain | 30.5 / 36.9 | REV-41-1339 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| 20T pitch dia / OD with chain | 40.6 / 46.9 | REV-41-1340 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| 26T pitch dia / OD with chain | 52.7 / 59.0 | REV-41-1342 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| 40T pitch dia / OD with chain | 80.9 / 87.3 | REV-41-1343 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| 54T pitch dia / OD with chain | 109.2 / 115.6 | REV-41-1341 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| Sprocket overall (hub) thickness | 15.0 | REV-41-1338 to -1343 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| Sprocket tooth thickness | 2.8 | REV-41-1338 to -1343 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| Sprocket dimension labelled 11.0 (side view) | 11.0 | REV-41-1338 to -1343 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| Sprocket hub feature | Ø9.0 | REV-41-1338 to -1343 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| Sprocket hole patterns | M3 CLEARANCE; Ø16.0 circle TYP.; 8.0 grid TYP. | REV-41-1338 to -1343 | [Sprockets DR](https://www.revrobotics.com/content/docs/Sprockets-25-Plastic-DR.pdf) |
| Sprocket 8mm pattern | on sprockets with 15 or more teeth | | [Plastic Sprockets product page](https://www.revrobotics.com/DUO-Plastic-25-Sprockets/) |
| Sprocket bore | fits 5mm hex shaft | | [Plastic Sprockets product page](https://www.revrobotics.com/DUO-Plastic-25-Sprockets/) |
| Metal #25 sprockets | not found (not checked) | | |

### Gears

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| Plastic gear module | 0.75 | REV-41-1331 to -1337 | [Plastic Gears product page](https://www.revrobotics.com/5mm-Plastic-Hex-Bore-Gears/) |
| Plastic gear pressure angle | 20° | | [Plastic Gears product page](https://www.revrobotics.com/5mm-Plastic-Hex-Bore-Gears/) |
| Plastic gear overall thickness | 15.0 | | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| Plastic gear tooth face width | 11.0 | | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| Plastic gear hub feature | Ø9.0 | | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| Plastic gear hole patterns | M3 CLEARANCE; Ø16.0 circle TYP.; 8.0 grid TYP. (8mm pattern on 45T and larger) | | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| 15T OD / pitch dia | 12.7 / 11.25 | REV-41-1331 | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| 30T OD / pitch dia | 24.0 / 22.5 | REV-41-1332 | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| 45T OD / pitch dia | 35.3 / 33.75 | REV-41-1334 | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| 60T OD / pitch dia | 46.5 / 45 | REV-41-1335 | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| 72T OD / pitch dia | 55.5 / 54 | REV-41-1336 | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| 90T OD / pitch dia | 69.0 / 67.5 | REV-41-1337 | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| 125T OD / pitch dia | 95.3 / 93.75 | REV-41-1333 | [Plastic Gears DR](https://www.revrobotics.com/content/docs/Gears-75MOD-Plastic-DR.pdf) |
| Metal gear module | 0.8 | REV-41-1665, -1666 | [Metal Gears product page](https://www.revrobotics.com/5mm-Metal-Hex-Bore-Gears/) |
| Metal gear pressure angle | 20° | REV-41-1665, -1666 | [Metal Gears product page](https://www.revrobotics.com/5mm-Metal-Hex-Bore-Gears/) |
| Metal gear thickness | 5mm | REV-41-1665, -1666 | [Metal Gears product page](https://www.revrobotics.com/5mm-Metal-Hex-Bore-Gears/) |
| Metal gear tooth counts | 12 (REV-41-1666), 28 (REV-41-1665); also 42 (REV-41-1664) and 70 (REV-41-1662) listed | REV-41-1662/1664/1665/1666 | 42T and 70T: [Gears/Chain/Belts category](https://www.revrobotics.com/duo/motion/gears-chain-belts/); 12T and 28T: [5mm Metal Hex Bore Gears](https://www.revrobotics.com/5mm-Metal-Hex-Bore-Gears/) |
| Metal gear holes | M3 clearance, 8mm spacing | REV-41-1665, -1666 | [Metal Gears product page](https://www.revrobotics.com/5mm-Metal-Hex-Bore-Gears/) |
| Gear centre distance | formulas only (PD = M × N); no table | | [Gears doc](https://docs.revrobotics.com/duo-build/motion/gears) |

## 10. Through Bore Encoder

REV sells V1 (REV-11-1271) and V2 (REV-11-3174, per the V2 drawing label). For FTC, a 5mm hex insert presses into the 1/2in hex bore.

| Item | Value (mm unless stated) | REV part no. | Source |
|---|---|---|---|
| V1 mounting hole spacing | 50.8 | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V1 mounting holes | Ø5.0 TYP. | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V1 mounting holes, docs image (disagrees slightly) | Ø4.98 on Ø50.80 circle | REV-11-1271 | [TBE V1 specs (image)](https://docs.revrobotics.com/rev-crossover-products/sensors/tbe/v1/specs) |
| V1 mounting holes, spec text | #10 Clearance | REV-11-1271 | [TBE V1 specs](https://docs.revrobotics.com/rev-crossover-products/sensors/tbe/v1/specs) |
| V1 overall length across ears (diagonal) | 61.1 | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V1 overall width | 49.8 | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V1 body length (bore ring top to bottom) | 50.0 | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V1 overall height incl. ear | 57.4 | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V1 body width (docs image) | 28 | REV-11-1271 | [TBE V1 specs (image)](https://docs.revrobotics.com/rev-crossover-products/sensors/tbe/v1/specs) |
| V1 overall thickness | 15.3 | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V1 body thickness | 13.3 | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V1 mounting ear thickness | 2.0 | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V1 hex bore | 12.8 (0.50in, 1/2in hex) | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V1 recess for flanged 1/2in hex bearing | Ø31.1 | REV-11-1271 | [REV-11-1271 DR](https://www.revrobotics.com/content/docs/REV-11-1271-DR.pdf) |
| V2 mounting hole spacing | 50.8 | REV-11-3174 | [TBE V2 specs (drawing image)](https://docs.revrobotics.com/rev-crossover-products/sensors/tbe/specs) |
| V2 mounting holes | Ø5.0 TYP | REV-11-3174 | [TBE V2 specs (drawing image)](https://docs.revrobotics.com/rev-crossover-products/sensors/tbe/specs) |
| V2 overall across ears | 61.3 | REV-11-3174 | [TBE V2 specs (drawing image)](https://docs.revrobotics.com/rev-crossover-products/sensors/tbe/specs) |
| V2 width / body length / height incl. ear | 50.0 / 50.0 / 57.5 | REV-11-3174 | [TBE V2 specs (drawing image)](https://docs.revrobotics.com/rev-crossover-products/sensors/tbe/specs) |
| V2 thickness overall / body / ear | 15.3 / 13.3 / 2.0 | REV-11-3174 | [TBE V2 specs (drawing image)](https://docs.revrobotics.com/rev-crossover-products/sensors/tbe/specs) |
| V2 hex bore / bearing recess | 12.8 / Ø31.1 | REV-11-3174 | [TBE V2 specs (drawing image)](https://docs.revrobotics.com/rev-crossover-products/sensors/tbe/specs) |
| 5mm hex insert | 5mm Hex to 1/2in Hex Insert (dims not found; STEP available) | REV-21-1844 | [TBE product page](https://www.revrobotics.com/rev-11-1271/) |
| Connector | JST-PH 6-pin | | [TBE V2 specs](https://docs.revrobotics.com/rev-crossover-products/sensors/tbe/specs) |
| Mounting to REV 8mm/16mm patterns | not found; REV says the hole spacing "matches common FRC gearboxes and chassis" | | [TBE product page](https://www.revrobotics.com/rev-11-1271/) |

## Gaps

Values not found in any REV source:
- 15mm extrusion: slot depth; internal T-slot geometry (the 5.7 mm dimension is not named); lip thickness; corner end-hole positions.
- 15mm x 30mm extrusion: profile details. The drawing exists and was not read.
- C Channel and U Channel: wall thickness, exact hole diameters, positions of holes along the length and from the edges. REV publishes no channel drawing PDF, only STEP and Onshape.
- M3 hardware: T-Slot Screw head height; button-head and countersunk screw head sizes; washer dimensions; hex spacer lengths and OD.
- Hex shaft: across flats is not stated explicitly (REV says only "5mm Hex"); across corners; tolerance.
- Bearings and hubs: 5mm hex flanged ball bearing (REV DUO doesn't appear to sell one); 5mm Hex to 8mm insert dimensions; Hex Bearing Block dimensions; Locking Motion Hub dimensions.
- Motors: Core Hex mounting-hole thread and depth (Ø2.46 only); the Core Hex "5" hex dimension is ambiguous; positions of the other Core Hex body holes; UltraPlanetary bracket hole patterns; 12T GT2 pulley dimensions.
- Servos: Smart Robot Servo V1 (REV-41-1097) mounting hole spacing and size. Only V2 has a drawing, and the V1 drawing was not found. V2 hole-row spacing of 49.5 is derived (14.7 + 34.8), not stated. Hole counts on the servo horn. Servo bracket (REV-41-1319) drawing not read.
- Electronics: Expansion Hub hole pattern. REV states only "16 mm spacing", which doesn't match the Control Hub's 128 x 88 mm hole pattern. Measure the Expansion Hub STEP or Onshape model before relying on either.
- Power transmission: metal #25 sprocket dimensions; GT2 pulley bore size; meaning of the 7.5/5.3/10.1/13.2 mm pulley side-view dimensions (labelled but not named).
- Through Bore Encoder: 5mm hex insert dimensions.

Unreliable or conflicting values (both rows are given above):
- HD Hex Motor body diameter: docs say 37mm; the drawing says Ø38.8. The 38.8 may be the end cap and 37 the can. Use the STEP.
- M3 nyloc nut height: product page 4.4mm; drawing 4.0.
- Through Bore Bearing Long: the product page lists overall width 5mm and bearing width 3mm for both Short and Long. The Long drawing shows a 9.0 barrel plus a 2.0 flange.
- Slim Battery connector: product page says XT30 female; drawing says XT30 male.
- TBE V1 mounting holes: drawing Ø5.0, docs image Ø4.98, spec text "#10 clearance". Overall length across ears: V1 drawing 61.1, V2 drawing 61.3.
- 15mm Extrusion doc says the end holes have a "5mm hole pitch". The drawing shows 5 x Ø2.5 holes and gives no pitch. The wording may mean "5 holes".
- The HD Hex Motor doc and UltraPlanetary doc link several different part numbers (e.g. REV-41-1291, REV-41-1211) to the REV-41-1301 page, which looks like a link error on REV's side. The part numbers in this file come from the drawings and product pages.
- Expansion Hub "16 mm spacing": see above.
