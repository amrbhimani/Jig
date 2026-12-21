# goBILDA dimensions

Retrieved 2026-12-10. Every value is from the source in its row. 'not found' means no goBILDA source was found; measure the vendor STEP in Fusion instead.

Notes on sources: almost every number below was read from the dimensioned "Schematic" drawing image on the linked gobilda.com product page. The downloadable "spec sheet" PDFs (`/content/spec_sheets/<SKU>_spec_sheet.pdf`) are view sheets with no dimensions, so they are not cited for numbers. Each product page also links a STEP file at `https://www.gobilda.com/content/step_files/<SKU>.zip`. Inch values in brackets are goBILDA's own conversions as printed on the drawing; no conversions were made for this file.

## Contents

1. [The goBILDA hole pattern](#1-the-gobilda-hole-pattern)
2. [Structure](#2-structure)
3. [Hardware](#3-hardware)
4. [Shafts](#4-shafts)
5. [Bearings and hubs](#5-bearings-and-hubs)
6. [Motors](#6-motors)
7. [Servos](#7-servos)
8. [Power transmission](#8-power-transmission)
9. [Measured from goBILDA models in Fusion](#9-measured-from-gobilda-models-in-fusion)
10. [Gaps](#gaps)

## 1. The goBILDA hole pattern

goBILDA's name for the whole scheme is "The goBILDA® Pattern", made of "The Grid", "The Bearing Hole" and "The Clocked Slots". Product pages call the bolt groups the "16mm pattern" (also "16mm square goBILDA Pattern") and show a 32mm span; there is no published named 24mm or 48mm bolt *pattern*, but 24mm is the bearing-hole pitch along channel.

| Item | Value (mm unless stated) | goBILDA part no. | Source |
|---|---|---|---|
| Grid pitch ("The Grid") | 8mm grid | all pattern parts | [The goBILDA Pattern page](https://www.gobilda.com/pattern) |
| Grid hole diameter | 4mm ("4mm holes on an 8mm grid") | all pattern parts | [The goBILDA Pattern page](https://www.gobilda.com/pattern) |
| Grid hole diameter (drawing) | Ø4mm | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| Grid hole diameter (servo frame) | Ø4.1mm [Ø0.159"] | 1802-0043-0001 | [1802 Servo Frame, schematic](https://www.gobilda.com/1802-series-servo-frame-43mm-width-for-standard-size-servos/) |
| Centre bore ("The Bearing Hole") | 14mm, sized to seat a bearing | all pattern parts | [The goBILDA Pattern page](https://www.gobilda.com/pattern) |
| Centre bore (drawing) | Ø14mm | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| Circle drawn around bore | Ø24mm (labelled on drawing; purpose not stated) | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| "Clocked Slots" | the four holes nearest the bearing hole are rotated so parts can mount at 45°; slots formed by joining nearby holes | all pattern parts | [The goBILDA Pattern page](https://www.gobilda.com/pattern) |
| Clocked-slot square (drawing) | 16mm, dimensioned on the 45° diagonals (a 16mm square rotated 45°) | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| 16mm pattern | 16mm x 16mm square of holes about the bore centre | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| 16mm pattern on motor face | "16mm square goBILDA Pattern"; parts need thru-holes on the 16mm pattern and a 14mm hole for the shaft | 5203 series | [5203 page, Product Insight #2](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| 32mm span | 32mm between outer hole columns on a 48mm face | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| Bearing-hole pitch along channel | 24mm between Ø14mm bores | 1120-0002-0072 | [1120 U-Channel 72mm, schematic](https://www.gobilda.com/1120-series-u-channel-2-hole-72mm-length/) |
| Grid plate hole pattern | 4mm holes on an 8mm grid | 1116 series | [Grid Plates category](https://www.gobilda.com/grid-plates) |
| Grid plate edge holes | 8mm pitch; 32mm between outer holes on a 40mm plate | 1116-0040-0040 | [1116 Grid Plate 5x5, schematic](https://www.gobilda.com/1116-series-grid-plate-5-x-5-hole-40-x-40mm/) |
| Chain pitch matches grid | 8mm pitch chain "matches" the 8mm structural grid | 3308-0008-1000 | [8mm Pitch Steel Chain](https://www.gobilda.com/8mm-pitch-steel-chain-1-meter-length/) |

### How the pattern works

Put the origin at the centre of a 14mm bearing hole. Grid holes (Ø4mm) sit on an 8mm square grid aligned with that centre, so hole centres are at multiples of 8mm in X and Y. On a 48mm channel face the holes are at X and Y = ±8 and ±16. The positions on the two axes through the centre (X = 0 or Y = 0) are not round holes: the bore takes the middle, and the four positions nearest the bore are "clocked" slots. Their inner ends sit on the corners of a 16mm square turned 45° (corners on the axes), and they run outward along the axis. The inner square of four holes at (±8, ±8) is the "16mm pattern". The motor face, hubs, pulleys and sprockets all bolt through it. The outer square at (±16, ±16) gives the 32mm span. Along a channel, bearing holes repeat every 24mm (3 grid pitches), and the same local pattern repeats around each one. Because 24 is a multiple of 8, the grid stays continuous from one block to the next. A channel of N bearing holes is 48 + 24(N-1) mm long, so the end bores sit 24mm from each end. That length formula and the 24mm end offset are derived from the published 48mm/1-hole and 72mm/2-hole drawings and the bundle length list, not stated by goBILDA. The coordinates in this paragraph are read off the drawings, not printed as a table by goBILDA. Slot sizes and the full list of hole positions, measured from goBILDA's model, are in section 9.

## 2. Structure

| Item | Value (mm unless stated) | goBILDA part no. | Source |
|---|---|---|---|
| U-Channel outer width | 48mm | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| U-Channel height | 48mm | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| U-Channel wall thickness (sides) | 2.5mm | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| U-Channel wall thickness (base) | 2.5mm | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| U-Channel inner width | 43mm | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| U-Channel bore / hole sizes | Ø14mm bore, Ø4mm holes, 8mm grid | 1120-0001-0048 | [1120 U-Channel 48mm, schematic](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| U-Channel bore pitch along length | 24mm | 1120-0002-0072 | [1120 U-Channel 72mm, schematic](https://www.gobilda.com/1120-series-u-channel-2-hole-72mm-length/) |
| U-Channel length, 2-hole | 72mm | 1120-0002-0072 | [1120 U-Channel 72mm, schematic](https://www.gobilda.com/1120-series-u-channel-2-hole-72mm-length/) |
| U-Channel lengths sold (bundle) | 1 hole 48, 2/72, 3/96, 4/120, 5/144, 6/168, 7/192, 8/216, 9/240, 10/264, 11/288, 12/312, 13/336, 14/360, 15/384, 16/408, 17/432 (24mm steps) | 1120-00NN-LLLL | [1120 U-Channel Bundle](https://www.gobilda.com/1120-series-u-channel-bundle) |
| U-Channel weight, 48mm | 35g | 1120-0001-0048 | [1120 U-Channel 48mm](https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/) |
| Motor fit | 5203 motors "fit inside of 1120 Series U-Channel" | 5203 series | [5203 page, Product Insight #4](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Low-Side U-Channel outer width | 48mm | 1121-0001-0048 | [1121 Low-Side U-Channel 48mm, schematic](https://www.gobilda.com/1121-series-low-side-u-channel-1-hole-48mm-length/) |
| Low-Side U-Channel height | 12mm | 1121-0001-0048 | [1121 Low-Side U-Channel 48mm, schematic](https://www.gobilda.com/1121-series-low-side-u-channel-1-hole-48mm-length/) |
| Low-Side wall thickness (sides, base) | 2.5mm, 2.5mm | 1121-0001-0048 | [1121 Low-Side U-Channel 48mm, schematic](https://www.gobilda.com/1121-series-low-side-u-channel-1-hole-48mm-length/) |
| Low-Side inner width | 43mm | 1121-0001-0048 | [1121 Low-Side U-Channel 48mm, schematic](https://www.gobilda.com/1121-series-low-side-u-channel-1-hole-48mm-length/) |
| Low-Side side-wall holes | row at 8mm pitch; hole centres 8mm from the base's outer face | 1121-0001-0048 | [1121 Low-Side U-Channel 48mm, schematic](https://www.gobilda.com/1121-series-low-side-u-channel-1-hole-48mm-length/) |
| Low-Side base pattern | Ø4mm, Ø14mm, Ø24mm circle, 16mm, 32mm, 8mm grid (same as 1120) | 1121-0001-0048 | [1121 Low-Side U-Channel 48mm, schematic](https://www.gobilda.com/1121-series-low-side-u-channel-1-hole-48mm-length/) |
| Low-Side U-Channel, 3 hole | 96mm length; 3 bearing bores | 1121-0003-0096 | [1121 Low-Side U-Channel (lengths sold)](https://gobilda.com/1121-series-low-side-u-channel), [3 Hole, 96mm listing](https://core-electronics.com.au/1121-series-low-side-u-channel-3-hole-96mm-length.html) |
| goRAIL profile height | 24mm | 1109-0024-0048 | [1109 goRAIL 48mm, schematic](https://www.gobilda.com/1109-series-gorail-48mm-length/) |
| goRAIL end tapped holes | M4 x 0.7mm, 12mm Depth, on 16mm spacing | 1109-0024-0048 | [1109 goRAIL 48mm, schematic](https://www.gobilda.com/1109-series-gorail-48mm-length/) |
| goRAIL slot opening | 8mm | 1109-0024-0048 | [1109 goRAIL 48mm, schematic](https://www.gobilda.com/1109-series-gorail-48mm-length/) |
| goRAIL inner cavity | 12mm (dimension shown in centre void); 4mm (dimension at slot lip) | 1109-0024-0048 | [1109 goRAIL 48mm, schematic](https://www.gobilda.com/1109-series-gorail-48mm-length/) |
| goRAIL end-view circles | Ø14mm (centre), Ø32mm (reference circle) | 1109-0024-0048 | [1109 goRAIL 48mm, schematic](https://www.gobilda.com/1109-series-gorail-48mm-length/) |
| goRAIL length | 48mm | 1109-0024-0048 | [1109 goRAIL 48mm, schematic](https://www.gobilda.com/1109-series-gorail-48mm-length/) |
| Grid plate (aluminium) thickness | 2.5mm | 1116 series | [Grid Plates category](https://www.gobilda.com/grid-plates) |
| Grid plate (aluminium) thickness (drawing) | 2.5mm Thickness | 1116-0040-0040 | [1116 Grid Plate 5x5, schematic](https://www.gobilda.com/1116-series-grid-plate-5-x-5-hole-40-x-40mm/) |
| Grid plate (polycarbonate) thickness | 1.5mm | polycarbonate grid plates | [Grid Plates category](https://www.gobilda.com/grid-plates) |
| Grid plate 5x5 size | 40mm x 40mm; Ø4mm holes; 8mm pitch; 32mm outer-to-outer (holes 4mm from edges) | 1116-0040-0040 | [1116 Grid Plate 5x5, schematic](https://www.gobilda.com/1116-series-grid-plate-5-x-5-hole-40-x-40mm/) |
| Grid plate sizes | 3x5 hole 24x40mm, 5x5 40x40, 5x7 40x56, 5x9 40x72, 5x11 40x88, 5x17 40x136, 7x7 56x56 (holes x 8mm) | 1116-00WW-00LL | [Grid Plates category](https://www.gobilda.com/grid-plates) |

## 3. Hardware

| Item | Value (mm unless stated) | goBILDA part no. | Source |
|---|---|---|---|
| Socket head screw thread | M4 x 0.7mm | 2800-0004-0008 | [2800 Socket Head Screw M4x8, schematic](https://www.gobilda.com/m4-x-0-7mm-zinc-plated-socket-head-screw-8mm-length/?sku=2800-0004-0008) |
| Socket head diameter | Ø7mm | 2800-0004-0008 | [2800 Socket Head Screw M4x8, schematic](https://www.gobilda.com/m4-x-0-7mm-zinc-plated-socket-head-screw-8mm-length/?sku=2800-0004-0008) |
| Socket head height | 4mm | 2800-0004-0008 | [2800 Socket Head Screw M4x8, schematic](https://www.gobilda.com/m4-x-0-7mm-zinc-plated-socket-head-screw-8mm-length/?sku=2800-0004-0008) |
| Socket head drive | 3mm hex | 2800-0004-0008 | [2800 Socket Head Screw M4x8, schematic](https://www.gobilda.com/m4-x-0-7mm-zinc-plated-socket-head-screw-8mm-length/?sku=2800-0004-0008) |
| Socket head length convention | 8mm measured under head (length excludes head) | 2800-0004-0008 | [2800 Socket Head Screw M4x8, schematic](https://www.gobilda.com/m4-x-0-7mm-zinc-plated-socket-head-screw-8mm-length/?sku=2800-0004-0008) |
| Button head diameter | Ø7.6mm | 2802-0004-0010 | [2802 Button Head Screw M4x10, schematic](https://www.gobilda.com/2802-series-zinc-plated-steel-button-head-screw-m4-x-0-7mm-10mm-length-25-pack/) |
| Button head height | 2.2mm | 2802-0004-0010 | [2802 Button Head Screw M4x10, schematic](https://www.gobilda.com/2802-series-zinc-plated-steel-button-head-screw-m4-x-0-7mm-10mm-length-25-pack/) |
| Button head drive | 2.5mm hex | 2802-0004-0010 | [2802 Button Head Screw M4x10, schematic](https://www.gobilda.com/2802-series-zinc-plated-steel-button-head-screw-m4-x-0-7mm-10mm-length-25-pack/) |
| Nylon-insert locknut thread | M4 x 0.7mm | 2812-0004-0007 | [M4 Nylock Nut, schematic](https://www.gobilda.com/m4-x-0-7mm-nylock-nut/) |
| Locknut hex across flats | 7mm | 2812-0004-0007 | [M4 Nylock Nut, schematic](https://www.gobilda.com/m4-x-0-7mm-nylock-nut/) |
| Locknut across corners | 8mm | 2812-0004-0007 | [M4 Nylock Nut, schematic](https://www.gobilda.com/m4-x-0-7mm-nylock-nut/) |
| Locknut overall thickness | 4.85mm | 2812-0004-0007 | [M4 Nylock Nut, schematic](https://www.gobilda.com/m4-x-0-7mm-nylock-nut/) |
| Hex nut capture in 60T GT2 pulley | "Nut Capture for M4 Hex Nut" (pocket size not dimensioned) | 3421-0014-0060 | [3421 GT2 60T pulley, schematic](https://www.gobilda.com/2mm-pitch-gt2-hub-mount-timing-belt-pulley-14mm-bore-60-tooth/) |
| Standoff OD | Ø6mm | 1501-0006-0080 | [1501 Standoff 8mm, schematic](https://www.gobilda.com/1501-series-m4-x-0-7mm-standoff-6mm-od-8mm-length-4-pack/) |
| Standoff thread | M4 x 0.7mm (threaded full length on drawing) | 1501-0006-0080 | [1501 Standoff 8mm, schematic](https://www.gobilda.com/1501-series-m4-x-0-7mm-standoff-6mm-od-8mm-length-4-pack/) |
| Standoff length (example) | 8mm | 1501-0006-0080 | [1501 Standoff 8mm, schematic](https://www.gobilda.com/1501-series-m4-x-0-7mm-standoff-6mm-od-8mm-length-4-pack/) |
| Standoff lengths sold | 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 19, 20, 22, 24, 26, 27, 28, 30, 32, 34, 36, 38, 40, 42, 43, 44, 46, 48, 50, 52, 54, 56, 58, 60mm (SKU 1501-0006-LLL0) | 1501 series | [M4 Standoffs category](https://www.gobilda.com/m4-standoffs) |
| Screw used on motor face | M4, 10mm-deep threaded holes; screws shown 12, 14, 16mm length depending on bracket | 2800-0004-0012/14/16 | [5203 page, Product Insight #2](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |

## 4. Shafts

| Item | Value (mm unless stated) | goBILDA part no. | Source |
|---|---|---|---|
| 8mm REX profile across flats | 7mm | 2106-4008-0480 | [8mm REX Shaft 48mm, schematic](https://www.gobilda.com/8mm-rex-shaft-with-e-clip-stainless-steel-48mm-length/) |
| 8mm REX profile across corners | Ø8mm (corners are round) | 2106-4008-0480 | [8mm REX Shaft 48mm, schematic](https://www.gobilda.com/8mm-rex-shaft-with-e-clip-stainless-steel-48mm-length/) |
| REX profile description | "7mm flat-to-flat", tips "precision ground to an 8mm diameter" | 1309-0016-4008 (text) | [1309 Sonic Hub 8mm REX](https://www.gobilda.com/1309-series-sonic-hub-8mm-rex-bore/) |
| REX shaft end tapped hole | M4 x 0.7mm, 10mm Depth (both ends) | 2106-4008-0480 | [8mm REX Shaft 48mm, schematic](https://www.gobilda.com/8mm-rex-shaft-with-e-clip-stainless-steel-48mm-length/) |
| REX shaft E-clip groove | 3.3mm from end (dimension to groove), 4mm (dimension shown to groove far side) | 2106-4008-0480 | [8mm REX Shaft 48mm, schematic](https://www.gobilda.com/8mm-rex-shaft-with-e-clip-stainless-steel-48mm-length/) |
| REX shaft E-clip clearance | Ø12.3mm Clearance Diameter | 2106-4008-0480 | [8mm REX Shaft 48mm, schematic](https://www.gobilda.com/8mm-rex-shaft-with-e-clip-stainless-steel-48mm-length/) |
| REX shaft length (example) | 48mm ("matches the outer width of channel" per search snippet of page) | 2106-4008-0480 | [8mm REX Shaft 48mm, schematic](https://www.gobilda.com/8mm-rex-shaft-with-e-clip-stainless-steel-48mm-length/) |
| REX shaft, 120mm | 120mm length | 2106-4008-1200 | [2106 REX Shaft 120mm](https://www.gobilda.com/2106-series-stainless-steel-rex-shaft-8mm-diameter-120mm-length/) |
| 6mm D-shaft diameter | Ø6mm D-Shaft | 2101-0006-0100 | [6mm D-Shaft 100mm, schematic](https://www.gobilda.com/2101-series-stainless-steel-d-shaft-6mm-diameter-100mm-length/) |
| 6mm D-shaft flat-to-round | 5.5mm (flat to opposite round side; flat depth 0.5mm is derived, not stated) | 2101-0006-0100 | [6mm D-Shaft 100mm, schematic](https://www.gobilda.com/2101-series-stainless-steel-d-shaft-6mm-diameter-100mm-length/) |
| 8mm round shaft | 8mm diameter stainless, e.g. 50mm and 200mm lengths (from product titles/URLs) | 2100 series | [8mm Shaft 50mm](https://www.gobilda.com/2100-series-stainless-steel-round-shaft-8mm-diameter-50mm-length/), [8mm Shaft 200mm](https://www.gobilda.com/2100-series-stainless-steel-round-shaft-8mm-diameter-200mm-length/) |

## 5. Bearings and hubs

| Item | Value (mm unless stated) | goBILDA part no. | Source |
|---|---|---|---|
| REX bearing bore | 8mm REX, 7mm flat-to-flat | 1611-0514-4008 | [1611 Bearing 8mm REX ID, schematic](https://www.gobilda.com/1611-series-flanged-ball-bearing-8mm-rex-id-x-14mm-od-5mm-thickness-2-pack/) |
| REX bearing OD | 14mm | 1611-0514-4008 | [1611 Bearing 8mm REX ID, schematic](https://www.gobilda.com/1611-series-flanged-ball-bearing-8mm-rex-id-x-14mm-od-5mm-thickness-2-pack/) |
| REX bearing flange OD | Ø15mm | 1611-0514-4008 | [1611 Bearing 8mm REX ID, schematic](https://www.gobilda.com/1611-series-flanged-ball-bearing-8mm-rex-id-x-14mm-od-5mm-thickness-2-pack/) |
| REX bearing flange thickness | 1mm | 1611-0514-4008 | [1611 Bearing 8mm REX ID, schematic](https://www.gobilda.com/1611-series-flanged-ball-bearing-8mm-rex-id-x-14mm-od-5mm-thickness-2-pack/) |
| REX bearing overall width | 5mm (including flange) | 1611-0514-4008 | [1611 Bearing 8mm REX ID, schematic](https://www.gobilda.com/1611-series-flanged-ball-bearing-8mm-rex-id-x-14mm-od-5mm-thickness-2-pack/) |
| REX bearing other circle | Ø12.5mm (labelled on face view; feature not named) | 1611-0514-4008 | [1611 Bearing 8mm REX ID, schematic](https://www.gobilda.com/1611-series-flanged-ball-bearing-8mm-rex-id-x-14mm-od-5mm-thickness-2-pack/) |
| 8mm round bearing ID / OD | Ø8mm / 14mm | 1611-0514-0008 | [1611 Bearing 8mm ID, schematic](https://www.gobilda.com/1611-series-flanged-ball-bearing-8mm-id-x-14mm-od-5mm-thickness-2-pack/) |
| 8mm round bearing flange OD / thickness / width | Ø15mm / 1mm / 5mm | 1611-0514-0008 | [1611 Bearing 8mm ID, schematic](https://www.gobilda.com/1611-series-flanged-ball-bearing-8mm-id-x-14mm-od-5mm-thickness-2-pack/) |
| Bearings for the 14mm bore | goBILDA flanged bearings with 14mm OD: 4mm, 5mm, 6mm, 8mm, 8mm REX ID (5mm thickness) | 1601-0014-0004/0005, 1611-0514-0006/0008/4008 | [Flanged Ball Bearings category](https://www.gobilda.com/flanged-ball-bearings) |
| Bearing with 14mm ID | none listed in flanged category (12mm ID x 32mm OD and 32mm ID x 39mm OD exist) | 1601-1032-0012, 1601-0039-0032 | [Flanged Ball Bearings category](https://www.gobilda.com/flanged-ball-bearings) |
| Sonic Hub bore | 8mm REX Bore, 7mm Flat to Flat | 1309-0016-4008 | [1309 Sonic Hub, schematic](https://www.gobilda.com/1309-series-sonic-hub-8mm-rex-bore/) |
| Sonic Hub outer profile | Ø32mm | 1309-0016-4008 | [1309 Sonic Hub, schematic](https://www.gobilda.com/1309-series-sonic-hub-8mm-rex-bore/) |
| Sonic Hub mounting holes | M4 x 0.7mm Thru-All on 16mm x 16mm | 1309-0016-4008 | [1309 Sonic Hub, schematic](https://www.gobilda.com/1309-series-sonic-hub-8mm-rex-bore/) |
| Sonic Hub thickness | 8mm [0.315"] | 1309-0016-4008 | [1309 Sonic Hub, schematic](https://www.gobilda.com/1309-series-sonic-hub-8mm-rex-bore/) |
| Sonic Hub pilot boss | Ø14mm [Ø0.551"], protrudes 2mm [0.079"] | 1309-0016-4008 | [1309 Sonic Hub, schematic](https://www.gobilda.com/1309-series-sonic-hub-8mm-rex-bore/) |
| Sonic Hub clamp screw | M4 x 0.7mm Screw, 14mm Length, 3mm Hex Drive | 1309-0016-4008 | [1309 Sonic Hub, schematic](https://www.gobilda.com/1309-series-sonic-hub-8mm-rex-bore/) |
| Hyper Hub | 1310-0016-4008 named as a REX hub; dimensions not fetched | 1310-0016-4008 | [5203 page, Product Insight #1](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |

## 6. Motors

Yellow Jacket 5203 series (8mm REX output). Front-view labels are identical across the three drawings checked unless noted.

| Item | Value (mm unless stated) | goBILDA part no. | Source |
|---|---|---|---|
| Gearbox diameter | 36mm ("36mm diameter gearbox") | 5203 series | [Yellow Jacket category page](https://www.gobilda.com/yellow-jacket-planetary-gear-motors/) |
| Gearbox diameter (drawing) | Ø36mm / 36mm | 5203-2402-0019 | [5203 19.2:1, schematic](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Largest diameter (motor can/head) | Ø37.5mm | 5203-2402-0019 | [5203 19.2:1, schematic](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Face mounting holes | four primary holes, M4 threaded, 10mm deep blind, on 16mm square pattern | 5203 series | [5203 page, Product Insight #2](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Face hole callout (drawing) | M4 x 0.7mm, 10mm Thread Depth; 16mm x 16mm | 5203-2402-0019 | [5203 19.2:1, schematic](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Other face dimensions (drawing) | 24mm (horizontal) and 8mm labels on face view; 5.2:1 drawing also shows a 24mm vertical. Which features they span is not clear | 5203-2402-0019, -0005 | [5203 19.2:1, schematic](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Shaft clearance hole needed in mounting part | 14mm | 5203 series | [5203 page, Product Insight #2](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Pilot / boss diameter and height | not found | 5203 series | n/a |
| Output shaft | 8mm REX®, 24mm Length (spec table) | 5203-2402-0019 | [5203 19.2:1 page](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Output shaft (drawing) | 7mm Flat to Flat, Ø8mm; 23.5mm from face to shaft tip | 5203-2402-0019 | [5203 19.2:1, schematic](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Shaft end tapped hole | M4 x 0.7mm (shaft end shown tapped; leader shared with face-hole callout) | 5203-2402-0019 | [5203 19.2:1, schematic](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Motor + encoder section length | 75mm Width (same on all three drawings) | 5203-2402-0005/0019/0100 | [5203 19.2:1, schematic](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Length, 5.2:1 (1150 RPM) | body 107.5mm (face to rear, excl. shaft); gearbox section 32.7mm | 5203-2402-0005 | [5203 5.2:1, schematic](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-5-2-1-ratio-24mm-length-8mm-rex-shaft-1150-rpm-3-3-5v-encoder/) |
| Length, 19.2:1 (312 RPM) | body 116.4mm; gearbox section 41.6mm | 5203-2402-0019 | [5203 19.2:1, schematic](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Length, 99.5:1 (60 RPM) | body 125.1mm; gearbox section 50.3mm | 5203-2402-0100 | [5203 99.5:1, schematic](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-99-5-1-ratio-24mm-length-8mm-rex-shaft-60-rpm-3-3-5v-encoder/) |
| Ratios sold | 1:1, 3.7, 5.2, 13.7, 19.2, 26.9, 50.9, 71.2, 99.5, 139, 188:1 | 5203-2402-XXXX | [Yellow Jacket category page](https://www.gobilda.com/yellow-jacket-planetary-gear-motors/) |
| Motor size | RS-555 | 5203-2402-0019 | [5203 19.2:1 page](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Encoder | Relative, quadrature, magnetic (Hall effect), 3.3-5VDC, 537.7 PPR at output shaft (19.2:1); formula ratio x 28 | 5203-2402-0019 | [5203 19.2:1 page](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Connectors / wire | 3.5mm FH-MC bullet (motor), 4-Pos JST XH (encoder); 470mm incl. connectors, 18AWG | 5203-2402-0019 | [5203 19.2:1 page](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Weight | 437g | 5203-2402-0019 | [5203 19.2:1 page](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| Clamping mount guidance | clamp around the black gearbox, not the head; clamp bore 36mm; shaft axis 24mm above mounting surface when using 1400-0032-0036 | 1400-0032-0036 | [5203 page, Product Insight #3](https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/) |
| 5202 series | 6mm D-shaft, Ø36mm gearbox, M4 holes on goBILDA pattern (dimensions not fetched) | 5202 series | [Yellow Jacket category page](https://www.gobilda.com/yellow-jacket-planetary-gear-motors/) |

## 7. Servos

goBILDA 2000 Series Dual Mode Servo (25-2, Torque).

| Item | Value (mm unless stated) | goBILDA part no. | Source |
|---|---|---|---|
| Servo size class | Standard | 2000-0025-0002 | [2000 Servo 25-2 page](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Body length (case) | 40.3mm (side view); 39.7mm (top case, top view) | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Body width | 20mm | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Height, bottom to top of case (excl. spline) | 39.9mm | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Spline protrusion above case top | 4mm | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Bottom to underside of mounting flange | 27mm | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Mounting flange thickness | 2.7mm | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Flange top to case top | 10.2mm | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Flange overall length | 54.3mm | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Mounting hole spacing, lengthwise | 48mm | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Mounting hole spacing, across | 9.9mm | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Mounting hole (slot) diameter | Ø4.5mm | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Output axis to hole column | 14.2mm (shaft centre to near mounting-hole centreline) | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Unlabelled 4mm on top view | 4mm (right side; feature unclear) | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Output spline | 25 Tooth Spline | 2000-0025-0002 | [2000 Servo 25-2 page](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Horn screw thread | M3 x 0.5mm Thread, 7mm Depth | 2000-0025-0002 | [2000 Servo 25-2, schematic](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Weight | 60g | 2000-0025-0002 | [2000 Servo 25-2 page](https://www.gobilda.com/2000-series-dual-mode-servo-25-2/) |
| Servo hub diameter | Ø32mm [Ø1.259"] | 1908-0025-0032 | [1908 Servo Hub 25T, schematic](https://www.gobilda.com/1908-series-servo-hub-25-tooth-spline-32mm-diameter/) |
| Servo hub tapped holes | M4 x 0.7mm Thru-All, 16mm x 16mm [0.630"] | 1908-0025-0032 | [1908 Servo Hub 25T, schematic](https://www.gobilda.com/1908-series-servo-hub-25-tooth-spline-32mm-diameter/) |
| Servo hub thru-slots | Ø4mm [Ø0.157"]; 24mm [0.945"] between opposite slots; 16mm [0.630"] diagonal dimension | 1908-0025-0032 | [1908 Servo Hub 25T, schematic](https://www.gobilda.com/1908-series-servo-hub-25-tooth-spline-32mm-diameter/) |
| Servo hub thicknesses | 8mm overall; 6mm plate; 2.5mm; 3.5mm; 3.4mm (spline boss) | 1908-0025-0032 | [1908 Servo Hub 25T, schematic](https://www.gobilda.com/1908-series-servo-hub-25-tooth-spline-32mm-diameter/) |
| Servo hub spline boss | Ø10mm [Ø0.393"], 25 Tooth Spline | 1908-0025-0032 | [1908 Servo Hub 25T, schematic](https://www.gobilda.com/1908-series-servo-hub-25-tooth-spline-32mm-diameter/) |
| Servo hub screw counterbore / centre hole | Ø8mm [Ø0.315"] counterbore; Ø3mm [Ø0.118"] centre hole | 1908-0025-0032 | [1908 Servo Hub 25T, schematic](https://www.gobilda.com/1908-series-servo-hub-25-tooth-spline-32mm-diameter/) |
| Servo hub rear recess | Ø14mm [Ø0.552"] | 1908-0025-0032 | [1908 Servo Hub 25T, schematic](https://www.gobilda.com/1908-series-servo-hub-25-tooth-spline-32mm-diameter/) |
| Servo frame width | 43mm [1.693"] | 1802-0043-0001 | [1802 Servo Frame, schematic](https://www.gobilda.com/1802-series-servo-frame-43mm-width-for-standard-size-servos/) |
| Servo frame length | 59mm [2.323"] (plate); 62.8mm [2.470"] (side view overall) | 1802-0043-0001 | [1802 Servo Frame, schematic](https://www.gobilda.com/1802-series-servo-frame-43mm-width-for-standard-size-servos/) |
| Servo frame servo window | 21mm [0.827"] x 42mm [1.654"] | 1802-0043-0001 | [1802 Servo Frame, schematic](https://www.gobilda.com/1802-series-servo-frame-43mm-width-for-standard-size-servos/) |
| Servo frame holes | Ø4.1mm [Ø0.159"] pattern holes; M4 x 0.7mm Thru-All servo holes; edge 5.5mm [0.217"] | 1802-0043-0001 | [1802 Servo Frame, schematic](https://www.gobilda.com/1802-series-servo-frame-43mm-width-for-standard-size-servos/) |
| Servo frame side holes | M4 x 0.7mm, 5.5mm Depth; 16mm [0.630"] and 32mm [1.260"] spacing; side view 24mm, 32mm, 48mm [1.890"] | 1802-0043-0001 | [1802 Servo Frame, schematic](https://www.gobilda.com/1802-series-servo-frame-43mm-width-for-standard-size-servos/) |
| Servo frame thickness | 6mm [0.236"] | 1802-0043-0001 | [1802 Servo Frame, schematic](https://www.gobilda.com/1802-series-servo-frame-43mm-width-for-standard-size-servos/) |
| Servo frame hardware | 10mm M4 screws (4), 4mm ID x 8mm OD washers (4) | 1802-0043-0001 | [1802 Servo Frame page](https://www.gobilda.com/1802-series-servo-frame-43mm-width-for-standard-size-servos/) |
| "Torque/Speed servo mount block" | no product by that name found; goBILDA sells 1800/1801 plates, 1802 frames, 1804 stand, ServoBlocks | 1800-1806 series | [Servo Mounts category](https://www.gobilda.com/servo-mounts) |

## 8. Power transmission

goBILDA's current belt systems are 5mm HTD (9mm width) and 2mm GT2 (6mm width). 3mm HTD (15mm belt) is listed as discontinued. There is no GT2 3mm.

| Item | Value (mm unless stated) | goBILDA part no. | Source |
|---|---|---|---|
| Belt systems listed | 2mm GT2, 3mm HTD, 5mm HTD | n/a | [Timing Belts & Pulleys category](https://www.gobilda.com/timing-belts-pulleys/) |
| 5mm HTD belt width | 9mm | 3412-0009-LLLL | [3412 HTD belt 360mm](https://www.gobilda.com/5mm-pitch-htd-timing-belt-9mm-width-360mm-pitch-length-72-tooth/) |
| 5mm HTD belt profile | pitch 5mm; overall thickness 3.8mm; 1.74mm (backing thickness); 0.57mm (pitch line offset) | 3412 series | [3412 HTD belt 360mm, schematic](https://www.gobilda.com/5mm-pitch-htd-timing-belt-9mm-width-360mm-pitch-length-72-tooth/) |
| 5mm HTD belt material | Neoprene with fiberglass cords | 3412 series | [3412 HTD belt 360mm](https://www.gobilda.com/5mm-pitch-htd-timing-belt-9mm-width-360mm-pitch-length-72-tooth/) |
| 5mm HTD belt range | 43T (215mm) to 178T (890mm) | 3412-0009-0215 ... -0890 | [5mm HTD Timing Belts category](https://www.gobilda.com/5mm-htd-timing-belts/) |
| 5mm HTD pulleys sold | 8T idler (6mm bore), 16T (6mm D / 8mm REX), dual-belt 16T REX, 24T REX, 24T 14mm bore hub-mount, 48T 14mm bore hub-mount | 3418, 3417, 3424, 3411, 3415 | [5mm HTD Timing Pulleys category](https://www.gobilda.com/5mm-htd-timing-pulleys/) |
| 24T HTD hub pulley pitch diameter | Ø38.2mm [Ø1.504"] | 3411-0014-0024 | [3411 24T pulley, schematic](https://www.gobilda.com/3411-series-5mm-htd-pitch-aluminum-hub-mount-timing-belt-pulley-14mm-bore-24-tooth/) |
| 24T HTD hub pulley flange OD | Ø38.9mm [Ø1.530"] | 3411-0014-0024 | [3411 24T pulley, schematic](https://www.gobilda.com/3411-series-5mm-htd-pitch-aluminum-hub-mount-timing-belt-pulley-14mm-bore-24-tooth/) |
| 24T HTD hub pulley widths | 12mm overall; 9.25mm between flanges | 3411-0014-0024 | [3411 24T pulley, schematic](https://www.gobilda.com/3411-series-5mm-htd-pitch-aluminum-hub-mount-timing-belt-pulley-14mm-bore-24-tooth/) |
| 24T HTD hub pulley holes | M4 x 0.7mm Thru-All on 16mm; Ø4mm Thru-All with Ø7.2mm counterbore 4mm deep on 16mm (rotated); Ø14mm bore; Ø16mm x 1mm deep recess both faces | 3411-0014-0024 | [3411 24T pulley, schematic](https://www.gobilda.com/3411-series-5mm-htd-pitch-aluminum-hub-mount-timing-belt-pulley-14mm-bore-24-tooth/) |
| 24T pulley fit in channel | largest 5mm pulley that runs inside 1120 U-Channel (page text, from search snippet) | 3411-0014-0024 | [3411 24T pulley](https://www.gobilda.com/3411-series-5mm-htd-pitch-aluminum-hub-mount-timing-belt-pulley-14mm-bore-24-tooth/) |
| 48T HTD hub pulley pitch diameter | 76.4 Pitch Diameter | 3415-0014-0048 | [3415 48T pulley, schematic](https://www.gobilda.com/3415-series-5mm-htd-pitch-hub-mount-timing-belt-pulley-14mm-bore-48-tooth/) |
| 48T HTD hub pulley flange OD | 78.7mm | 3415-0014-0048 | [3415 48T pulley, schematic](https://www.gobilda.com/3415-series-5mm-htd-pitch-hub-mount-timing-belt-pulley-14mm-bore-48-tooth/) |
| 48T HTD hub pulley widths | 12mm overall; 9.3mm between flanges; 6mm and 3mm section depths | 3415-0014-0048 | [3415 48T pulley, schematic](https://www.gobilda.com/3415-series-5mm-htd-pitch-hub-mount-timing-belt-pulley-14mm-bore-48-tooth/) |
| 48T HTD hub pulley pattern | Ø14mm bore, Ø4mm holes, 8mm Grid, 16mm, 24mm, 32mm | 3415-0014-0048 | [3415 48T pulley, schematic](https://www.gobilda.com/3415-series-5mm-htd-pitch-hub-mount-timing-belt-pulley-14mm-bore-48-tooth/) |
| 16T HTD REX pinion pitch diameter | Ø25.46mm [Ø1.00"] | 3417-4008-0016 | [3417 16T REX pulley, schematic](https://www.gobilda.com/3417-series-5mm-htd-pitch-set-screw-pinion-timing-belt-pulley-8mm-rex-bore-16-tooth/) |
| 16T HTD REX pinion flange OD / hub | Ø28mm; Ø16mm and Ø11mm hub face circles | 3417-4008-0016 | [3417 16T REX pulley, schematic](https://www.gobilda.com/3417-series-5mm-htd-pitch-set-screw-pinion-timing-belt-pulley-8mm-rex-bore-16-tooth/) |
| 16T HTD REX pinion widths | 12mm overall; 9.25mm between flanges | 3417-4008-0016 | [3417 16T REX pulley, schematic](https://www.gobilda.com/3417-series-5mm-htd-pitch-set-screw-pinion-timing-belt-pulley-8mm-rex-bore-16-tooth/) |
| 16T HTD REX pinion set screws | M5 x 0.8mm Set-Screw, 6mm Length, 2.5mm Hex Drive | 3417-4008-0016 | [3417 16T REX pulley, schematic](https://www.gobilda.com/3417-series-5mm-htd-pitch-set-screw-pinion-timing-belt-pulley-8mm-rex-bore-16-tooth/) |
| GT2 belt pitch / width | 2mm (GT2), 6mm width | 3423-0006-LLLL | [2mm GT2 Timing Belts category](https://www.gobilda.com/2mm-gt2-timing-belts/) |
| GT2 belt lengths | 88 to 648mm pitch length (44T to 324T) plus 5m cut length | 3423 / 3426 series | [2mm GT2 Timing Belts category](https://www.gobilda.com/2mm-gt2-timing-belts/) |
| GT2 pulleys sold | 20T (1/8", 6mm, 8mm REX bore), 30T REX, 40T REX pinions; 60T 14mm-bore hub-mount | 3422, 3421 | [2mm GT2 Pulleys category](https://www.gobilda.com/2mm-gt2-pulleys/) |
| GT2 20T REX pinion pitch diameter | 12.7mm [0.501"] | 3422-4008-0020 | [3422 GT2 20T REX, schematic](https://www.gobilda.com/2mm-pitch-gt2-pinion-timing-pulley-8mm-rex-bore-20-tooth/) |
| GT2 20T REX pinion dims | 18mm overall; 9mm hub; 7mm tooth width; 0.5mm flanges; Ø15mm flange; Ø9mm hub | 3422-4008-0020 | [3422 GT2 20T REX, schematic](https://www.gobilda.com/2mm-pitch-gt2-pinion-timing-pulley-8mm-rex-bore-20-tooth/) |
| GT2 20T REX set screw | M5 x 0.8mm Set Screw, 4mm Length, 2.5mm Hex Drive | 3422-4008-0020 | [3422 GT2 20T REX, schematic](https://www.gobilda.com/2mm-pitch-gt2-pinion-timing-pulley-8mm-rex-bore-20-tooth/) |
| GT2 60T hub pulley pitch diameter | 38.2mm | 3421-0014-0060 | [3421 GT2 60T, schematic](https://www.gobilda.com/2mm-pitch-gt2-hub-mount-timing-belt-pulley-14mm-bore-60-tooth/) |
| GT2 60T hub pulley OD / widths | Ø40mm [Ø1.575"]; 10mm overall; 7mm between flanges | 3421-0014-0060 | [3421 GT2 60T, schematic](https://www.gobilda.com/2mm-pitch-gt2-hub-mount-timing-belt-pulley-14mm-bore-60-tooth/) |
| GT2 60T hub pulley holes | Ø14mm bore; Ø16mm recess; Ø4mm holes on 16mm with M4 hex nut capture | 3421-0014-0060 | [3421 GT2 60T, schematic](https://www.gobilda.com/2mm-pitch-gt2-hub-mount-timing-belt-pulley-14mm-bore-60-tooth/) |
| 3mm HTD belt | 3mm (HTD), 15mm width, 5m cut length; discontinued | 3406-0015-0005 | [3406 3mm HTD belt](https://www.gobilda.com/3406-series-3mm-htd-pitch-timing-belt-15mm-width-5-meter-cut-length/) |
| Chain pitch | 8mm (05B) | 3308 / 3309 series | [8mm Pitch Steel Chain](https://www.gobilda.com/8mm-pitch-steel-chain-1-meter-length/) |
| Chain loops sold | 28, 34, 40, 50, 52, 70 links (e.g. 50 links = 400mm pitch length) | 3308 series loops | [8mm Pitch Steel Chain Loop 50](https://www.gobilda.com/8mm-pitch-steel-chain-loop-50-links-400mm-pitch-length/) |
| 14T steel hub sprocket pitch diameter | Ø35.95mm | 3310-0014-0014 | [3310 14T steel sprocket, schematic](https://www.gobilda.com/8mm-pitch-steel-hub-mount-sprocket-14mm-bore-14-tooth/) |
| 14T steel hub sprocket OD | Ø39.2mm Outer Diameter | 3310-0014-0014 | [3310 14T steel sprocket, schematic](https://www.gobilda.com/8mm-pitch-steel-hub-mount-sprocket-14mm-bore-14-tooth/) |
| 14T sprocket tooth thickness | 2.8mm | 3310-0014-0014 | [3310 14T steel sprocket, schematic](https://www.gobilda.com/8mm-pitch-steel-hub-mount-sprocket-14mm-bore-14-tooth/) |
| 14T sprocket hub | Ø28mm hub; 10.8mm overall width; 4mm (tooth plate to hub face) | 3310-0014-0014 | [3310 14T steel sprocket, schematic](https://www.gobilda.com/8mm-pitch-steel-hub-mount-sprocket-14mm-bore-14-tooth/) |
| 14T sprocket holes | M4 x 0.7mm THRU-ALL on 16mm x 16mm; Ø4mm thru holes (rotated); Ø14mm bore; Ø16mm x 1mm deep recess | 3310-0014-0014 | [3310 14T steel sprocket, schematic](https://www.gobilda.com/8mm-pitch-steel-hub-mount-sprocket-14mm-bore-14-tooth/) |
| Sprocket tooth counts sold | clamping 14T (8mm/12mm REX); set-screw 10T; press-fit 8T; 14mm-bore hub 14T steel, 16-42T acetal (even), 28/42/56/70T aluminium; 32mm-bore 28/42/56/70T | 3302, 3307, 3312, 3310, 3311 | [Sprockets & Chain category](https://www.gobilda.com/sprockets-chain) |
| 3614 Rhino Wheel, 96mm | Ø96mm; 32mm wide; 142g; 14mm bore; 30A durometer | 3614-0014-0096 | [3614 Rhino Wheel 96mm, page](https://gobilda.com/3614-series-rhino-wheel-14mm-bore-96mm-diameter-30a-durometer) |

## 9. Measured from goBILDA models in Fusion

These values were measured in Fusion, read-only, from goBILDA's own models (the part and sub-part names are goBILDA's) as placed in an FTC robot assembly, not from a fresh vendor download. They fill gaps the drawings leave. A model can be an older revision or simplified, so where a row disagrees with a drawing above, both are given and the drawing wins for anything a fit depends on. Source for every row: goBILDA model in a robot assembly, measured in Fusion 2026-12-10. Coordinates are in mm from the named centre.

| Item | Value (mm unless stated) | goBILDA part no. | Source |
|---|---|---|---|
| 5203 face: mounting surface | not a flat disc. Four raised pads around the four 16mm-square M4 holes form the face; the shaft tip is 23.50 from the pad tops (matches the drawing) | 5203-2402-0005 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 5203 face: recess | the area between the pads is recessed 4.00 below the pad tops (a cross-shaped recess), with a Ø17.0 counterbore round the shaft. There is no protruding pilot boss, so a mounting part locates on the screws, not on a boss | 5203-2402-0005 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 5203 face: second hole pair | two more M4 tapped holes at (±12, 0) from the shaft axis, 24 apart, on the recess floor 4.00 below the pads. This is the "24mm" on the drawings. Modelled thread depth about 6.7 | 5203-2402-0005 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 5203 face: 16mm-square holes | M4 at (±8, ±8), modelled thread depth about 10.7 (drawing: 10mm) | 5203-2402-0005 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 5203 face outer diameter | Ø36.00 | 5203-2402-0005 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 5203 gearbox barrel | Ø35.96 | 5203-2402-0005 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 5203 motor can / encoder cap | Ø37.50 can; Ø36.90 encoder cap | 5203-2402-0005 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 5203 length, 5.2:1 | 107.67 pad face to rear of encoder cap (drawing: 107.5); 131.17 including shaft | 5203-2402-0005 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| REX shaft profile | 7.00 across flats; the six corners are turned round to Ø8.00 (confirms the drawing) | 1516-4008-0640, 2106-4008-3840 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| REX shaft end hole | M4 tapped both ends (Ø3.30 modelled bore) | 1516-4008-0640 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| Low-Side U-Channel height | 12.00 (confirms the drawing) | 1121-0012-0312 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| Low-Side U-Channel, 312mm | 12 bearing bores at 24.00 pitch; end bores 24.00 from each end | 1121-0012-0312 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| Pattern round holes about a bore | Ø4.00 at (±8, ±8), (±8, ±16), (±16, ±8), (±16, 0), where the second coordinate runs along the channel | 1121-0012-0312 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| No holes at | (0, ±8), (±8, 0), (0, ±16): the bore and the clocked slots take those places | 1121-0012-0312 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| Clocked slots on the axes | four obround slots 4.00 wide, end-arc centres at r = 11.31 and r = 12.69 on each axis, so centred on r = 12 and 5.38 long overall | 1121-0012-0312 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| Clocked slots on the diagonals | the (±8, ±8) holes run out along the 45° line to an arc centred at (±8.49, ±8.49), which is r = 12: a slot 4.00 wide from r = 11.31 to r = 12.00 | 1121-0012-0312 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| Outer diagonal slots | the (±8, ±16) holes run to an arc centred at (±8.49, ±15.51): a short slot 4.00 wide along the 45° line | 1121-0012-0312 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| The Ø24mm circle on the drawings | the circle the clocked slots are centred on (r = 12) | 1121-0012-0312 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 2000 servo case | 40.00 x 20.00 (drawing: 40.3 / 39.7 x 20) | 2000-0025-0002 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 2000 servo flange | 54.30 long, 2.50 thick (drawing: 2.7) | 2000-0025-0002 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 2000 servo mounting holes | Ø4.50 at (±24.00, ±5.00) from the case centre: 48.00 x 10.00 (drawing: 48 x 9.9) | 2000-0025-0002 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 2000 servo heights | 27.20 bottom to flange underside (drawing: 27); case top 12.80 above flange underside | 2000-0025-0002 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 2000 servo output axis | 10.00 from the case centre along the length; 14.00 from the near hole column (drawing: 14.2) | 2000-0025-0002 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |
| 2000 servo spline | 25T modelled as Ø6.10 over the teeth (tooth form not modelled in detail); top 4.10 above the case top (drawing: 4); M3 centre hole | 2000-0025-0002 | goBILDA model in a robot assembly, measured in Fusion 2026-12-10 |

## Gaps

Values not found in a goBILDA source (measure the STEP instead):

- Clocked slots and the Ø24mm circle: measured from the model, see section 9. No goBILDA drawing dimensions them.
- 5203 motor face: no goBILDA drawing dimensions the recess or the second hole pair. The model shows no pilot boss, a 4.00 recess and two more M4 holes 24 apart (section 9).
- 5203 overall length for ratios other than 5.2:1, 19.2:1 and 99.5:1. By the drawings, the 1-stage, 2-stage and 3-stage gearboxes are 32.7, 41.6 and 50.3mm long. Applying those lengths to the other ratios is unverified.
- 5203 shaft end tapped-hole depth: the callout leader is shared with the face holes.
- 5202 (6mm D) motor dimensions: not fetched.
- 6mm D-shaft flat depth is not stated as such. Only 5.5mm (flat to opposite side) is given.
- Servo spline tooth form (only "25 Tooth" is given; the model gives Ø6.10 over the teeth, section 9). Servo body dimensions for the speed (25-3) and other variants were not checked.
- goRAIL overall width (only the 24mm height is dimensioned; the profile looks square), and the 1118 Open goRAIL.
- Low-Side U-Channel length list. Grid plate polycarbonate SKUs.
- Hyper Hub (1310) dimensions.
- M4 hex (non-nylock) nut dimensions. Thickness of the 1501 standoff wall and thread depth (threaded through on drawing).
- Chain roller diameter, inner width and plate height.
- 5mm HTD 8T idler, 24T REX pinion, 3mm HTD pulley dimensions.

Unreliable or conflicting items:

- **Shaft length, 5203:** the product title and spec table say "24mm Length". The drawings dimension 23.5mm from the face to the shaft tip. Both come from goBILDA.
- **Hole diameter:** the pattern page and channel drawings give Ø4mm. The 1802 servo frame drawing gives Ø4.1mm for its pattern holes. These may be different parts made to different tolerances.
- **3417-4008-0016 page:** the description says "24 tooth", while the spec table and title say 16. The drawing's 25.46mm pitch diameter fits 16T.
- **1611 REX bearing weight:** the page gives 3.5g each and resellers give 2.9-3g. Not dimensional.
- The pulley-in-channel statement and the "48mm matches channel width" note for the REX shaft come from search-result snippets of goBILDA pages, not from a direct read of the page.
- Most numbers were read from raster schematic images. A misread digit is possible, so spot-check critical fits against the STEP.
