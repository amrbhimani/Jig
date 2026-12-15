# Threads in printed parts: heat-set inserts, nuts and screws into plastic

How to give a printed robot part a thread that survives being bolted and unbolted all season. Insert dimensions (hole, length, minimum wall for M3 and M4) are in ftc-parts `references/standards.md`, section 5. This file covers the choice of method, installation, walls, and the published test results. Every number has a source; arithmetic of mine is marked "derived".

## Contents

1. [Which method](#1-which-method)
2. [Published strength tests](#2-published-strength-tests)
3. [Hole size](#3-hole-size)
4. [Walls, infill and bosses](#4-walls-infill-and-bosses)
5. [Installing](#5-installing)
6. [Design rules](#6-design-rules)
7. [Captured nuts](#7-captured-nuts)
8. [Screws straight into plastic](#8-screws-straight-into-plastic)
9. [Gaps](#9-gaps)

## 1. Which method

| Joint | Use | Why |
|---|---|---|
| Opened often (servicing, swapping mechanisms between matches) | **Heat-set insert** | Plastic threads wear out and strip at about 1 N·m of torque; inserts held 3-4 N·m in the same tests (section 2) |
| Highest pull-out, and the back of the part is reachable | **Nut in a pocket on the far side**, or a through-bolt with a nut | A nut pocket on the far side beat every other method on pull-out in CNC Kitchen's PETG test (section 2) |
| Printed part to goBILDA or REV metal | **Through-bolt into the metal part's own threads or a nut**, not an insert | The metal carries the thread; the printed part only needs a clearance hole and a washer |
| Assembled once, light load, small screw | Screw straight into the plastic (machine or thread-forming screw) | Pull-out close to an insert in tests, but low torque and poor reuse (section 2) |
| TPU part | **No inserts.** Bolt through a rigid part with a clamp plate or washer | The only guidance found says an insert won't stay put in TPU; no test data exists |
| Nut in a side pocket (nut slid in from the side) | Avoid when pull-out matters | Weakest pull-out in CNC Kitchen's test: the nut sheared through the plastic |

## 2. Published strength tests

All by CNC Kitchen (Stefan Hermann) unless marked. Kilograms as published; newtons derived (× 9.81).

**M3 in Prusament PLA, 2019** ([CNC Kitchen, cheap vs expensive inserts](https://www.cnckitchen.com/blog/threaded-inserts-for-3d-prints-cheap-vs-expensive)): 100 % infill plates, 0.15 mm layers, iron at 210 °C.

| Method | Hole | Pull-out | Torque-out |
|---|---|---|---|
| ruthex insert | 4.0 mm | 181 kg (about 1780 N, derived) | 3-4 N·m; the bolt failed first |
| Unbranded insert (online marketplace) | 4.1 mm | 157 kg | 3-4 N·m; the bolt failed first |
| Cheap insert made for injection moulding | 4.5 mm | 39 kg | 3-4 N·m |
| M3 screwed straight into plastic | 2.7 mm | 142 kg | about 1 N·m; plastic threads failed |

**M3 in PETG, 2020** ([CNC Kitchen, Helicoils, inserts and embedded nuts](https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment)): 4 perimeters, 100 % infill, M3 bolt with washer, 3 samples.

| Method | Pull-out | Torque-out | How it failed |
|---|---|---|---|
| Screw straight into plastic | 118 kg | 1 N·m | PETG threads sheared |
| Heat-set insert (ruthex) | 119 kg | **3 N·m** (best) | Insert ripped out; in torque the insert spun |
| Helicoil | 120 kg | 1 N·m | Plastic threads sheared |
| Hex nut in a side pocket | 86 kg (worst) | about 2 N·m | Nut sheared through the part |
| Hex nut in a pocket on the far side | about 166 kg (best) | about 2 N·m | Large crater |

The same post: 1 N·m on an M3 bolt gives more than 1500 N of preload (at a friction coefficient of 0.14). So **a printed M3 thread that strips at 1 N·m cannot hold the preload of a normally tightened M3 bolt**; that is the case for inserts on anything that gets tightened properly.

**M3 in PLA, 2022** ([CNC Kitchen, inserts in resin prints](https://cnckitchen.com/blog/how-to-use-threaded-inserts-in-resin-3d-prints), FDM reference values): heat-set insert 205 kg, tapped M3 thread 163 kg.

**Hole size against pull-out, M3 × 5.7 in PLA, 2026** ([CNC Kitchen, are our heat-set insert datasheets wrong?](https://www.cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong)): almost 50 inserts in holes of 3.6-4.6 mm, iron at 240 °C. Section 3 has the result.

**Wall and infill, Kastner et al. 2023** ([J. Manuf. Mater. Process. 7(1), 42](https://www.mdpi.com/2504-4494/7/1/42)): a larger insert (8 mm pre-hole) in a lignin-based filament, not PLA, so use the trend, not the numbers: wall 1.2 mm about 1.0 kN, 2.4 mm about 1.5 kN, 3.2 mm no further gain; infill 30 % about 1.5 kN, 50 % 2.3 kN, 70 % 3.5 kN. Infill had the largest effect. Layer height 0.1/0.2/0.3 mm gave about 1.6/1.5/1.3 kN.

No published test was found that varies the installation temperature alone, compares horizontal and vertical insert holes with numbers, or tests inserts in TPU.

## 3. Hole size

- Start from the insert maker's hole (M3 × 5.7: 4.0 mm; M4 × 8.1: 5.6 mm; ftc-parts `standards.md` section 5). Use the insert brand the team buys: CNC Kitchen's 2019 test shows inserts of the same thread size wanting different holes, and a cheap insert made for moulding held a quarter of the load.
- **Printed holes come out small**, so the CAD hole is usually larger than the maker's hole. In CNC Kitchen's 2026 test the printed holes measured about 0.25 mm under CAD. A 4.0 mm CAD hole left a heavy burr of displaced plastic, 4.1 mm a slight one, and 4.2 mm was "just about perfect" while keeping about 90 % of the maximum pull-out. Pull-out falls slowly as the hole grows, then drops sharply (between 4.1 and 4.2 mm for drilled holes). CNC Kitchen's advice: keep the datasheet number as the target for the finished hole, and for small inserts add 0.2-0.3 mm to the CAD diameter to cover printed holes coming out small.
- **Calibrate it:** the `inserts` preset of `scripts/fit_coupon.py` has M3 holes from 3.9 to 4.4 mm and M4 holes from 5.5 to 6.0 mm in bosses. Pick the smallest hole where the insert pre-seats with slight resistance and melts in without pushing a ring of plastic up round it. Record it as `fits_mm.insert_m3_hole` / `insert_m4_hole`.
- Horizontal holes print smaller at the top because the roof sags (CNC Kitchen tips page); calibrate them separately if the design has sideways inserts.

## 4. Walls, infill and bosses

| Source | Recommendation |
|---|---|
| ruthex / CNC Kitchen table (ftc-parts `standards.md`) | Minimum wall round the hole: M3 1.6 mm, M4 2.1 mm |
| SPIROL white paper ([PDF](https://www.spirol.com/assets/files/inserts-for-3d-printed-assemblies-us.pdf)) | Wall loops equal to or more than the metric size (M3: 3 or more, M4: 4 or more, derived), so the solid boss is at least 1.5 times the knurl diameter, best at 2 times; at least 50 % infill; 0.16-0.2 mm layers. Insert performance "increases linearly with infill density" |
| Stratasys Direct FDM design guide ([PDF](https://www.stratasys.com/siteassets/sdm/content---website-storage/design-guides/dg_sdm_fdm_0725a.pdf)) | At least 0.080 in (about 2.0 mm, derived) of wall beyond the insert's outside diameter |
| Kastner et al. 2023 | At least 2.4 mm wall and 70 % infill |
| UltiMaker author on Wevolver ([article](https://www.wevolver.com/article/how-to-use-heat-set-inserts-to-securely-fasten-3d-printed-parts)) | "A high wall count (3+)" |

**Rule for robot parts (derived from the above):** model a solid boss round each insert with a wall of at least 2.4 mm beyond the hole (about 6 lines of 0.4 mm), and print the part with enough walls that the boss is solid: about 4 walls for M3 and 5 for M4 at 0.42-0.45 mm line width (derived: ruthex's 1.6 and 2.1 mm minimums divided by the line width). If the slicer allows it, add a modifier round insert holes with more walls or 100 % infill rather than raising the whole part's infill.

## 5. Installing

- **Iron temperature: the filament's print temperature plus 10-20 °C.** CNC Kitchen gives about 225 °C for PLA, 245 °C for PETG and 265 °C for ABS ([CNC Kitchen tips page](https://www.cnckitchen.com/blog/tipps-amp-tricks-fr-gewindeeinstze-im-3d-druck-3awey)); Prusa's insert product page says print temperature plus 10-20 °C (and elsewhere on the same page, plus 10 °C) ([Prusa](https://www.prusa3d.com/en/product/heat-set-inserts-m3-standard-100-pcs/)); ruthex, quoted by a retailer, says plus 10-15 °C ([3DJake ruthex tips](https://www.3djake.ch/de-CH/ruthex/loetspitzen-einschmelzhilfe-set)). No insert maker gives a hobby-iron temperature for nylon; by the same rule it would be its print temperature plus 10-20 °C, untested here.
- **Use an insert tip** with a pin that centres in the insert, sized for the thread (ruthex: M3 tip for M3, M4 tip for M4), so the insert goes in square (CNC Kitchen tips page, ruthex).
- **Melt to about 90 % depth, then press flush** with a flat tool, and **hold it a few seconds** while the plastic sets, because the insert tends to creep back out (CNC Kitchen tips page). Hold the iron perpendicular to the surface.
- **Irons without temperature control** may run hotter than recommended: pull away early so the plastic doesn't decompose (CNC Kitchen).
- **Let it cool before loading.** No maker gives a time; the UltiMaker author says "a few minutes" before screwing into it.
- **Try it on the coupon first**, in the same material, walls and infill as the real part (CNC Kitchen tips page). SPIROL says installation quality decides up to 70 % of an insert's performance.

## 6. Design rules

- **Blind holes about 1 mm deeper than the insert;** through holes need no extra (CNC Kitchen; ftc-parts `standards.md`). SPIROL's rule for moulded parts is insert length plus 2 thread pitches.
- **A flat landing square to the hole,** at least 6.5 mm across for M3 and 9.0 mm for M4 ([TU Dresden workshop guide](https://tu-dresden.de/ing/elektrotechnik/die-fakultaet/fakultaetswerkstatt/werkstattteil-praezisionsmechanik/waermeeinbettung-bei-fdm-3d-drucken)).
- **Edge distance:** hole centre at least one insert outside diameter from the nearest edge, more in brittle plastics ([Machine Design](https://www.machinedesign.com/basics-design/insert-design-factors), written for moulded parts).
- **Load the insert into the part, not out of it.** "The heat-set insert should push into the material, not out" (LulzBot guide, [DigiKey copy](https://www.digikey.com/en/maker/projects/tips-and-tricks-heat-set-inserts/20d08299316c4ed6b66c730de4923ced)). Put the insert on the side the clamped part sits on, so the screw pulls the insert into its hole.
- **The hole in the clamped part must be smaller than the insert's outside diameter,** or the clamp force pulls straight on the insert (TU Dresden). A normal clearance hole (3.4 mm for M3) already is.
- **Insert holes print vertical where possible** (axis vertical, insert pressed from the top), so the hole is round and the layers wrap round the insert.
- **Above M4, an insert is rarely worth it** for a printed part; the bolt is far stronger than the plastic round it (TU Dresden, opinion). Use a through-bolt.

## 7. Captured nuts

- Nut sizes across flats: ftc-parts `standards.md` (ISO 4032) and `gobilda.md` (goBILDA M4 locknut 7 mm).
- **Pocket allowance:** no insert or printer maker publishes an official one. Published starting points: QIDI says +0.20-0.30 mm across flats and +0.10 mm on depth for a captive hex nut pocket ([QIDI blog](https://qidi3d.com/blogs/news/how-to-3d-print-interlocking-parts-and-assemblies), seen only in a search excerpt); a forum user measured Prusa's own printer parts at 5.456 mm across flats and 2.4 mm deep for M3 ([Prusa forum](https://community.prusa3d.com/forum/english-forum-general-discussion-announcements-and-releases/designers-and-engineers-here-are-the-precise-dimensions-of-screw-holes-and-nut-pockets)). Treat both as starting values and add a nut-pocket row to the coupon if the team uses them.
- Put the pocket where the load pushes the nut into the plastic (far side), never as a side slot when pull-out matters (section 2). A side slot is also a crack starter (Sanladerer, [toms3d.org](https://toms3d.org/2025/01/14/a-better-way-to-add-threads-to-your-3d-prints/)).

## 8. Screws straight into plastic

For parts assembled once, with light loads:

| Source | Pilot hole |
|---|---|
| Bambu / MakerWorld forum post (2025-12-18), **machine screws**, Bambu printers ([forum](https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352)) | M3: PLA 2.90 mm horizontal, 2.72 mm vertical; PETG HF 2.90 / 2.60 mm. M4: PLA 3.75 / 3.55 mm; PETG HF 3.75 / 3.40 mm. Engagement 5 mm; tightening torque M3 0.25 N·m, M4 0.40 N·m |
| EJOT DELTA PT thread-forming screws ([Semblex](https://semblex.com/EN/technologies/delta-pt/)) | 0.8 × screw diameter, more for filled materials; a counterbore prevents boss cracking |
| TR Fastenings Plas-Tech 30 ([installation guide](https://trfastenings.com/knowledge-base/fasteners-for-plastic/plas-tech-30-installation-guide)) | ABS 0.80 d, ASA 0.78 d, nylon 0.75 d, PC 0.85 d, PET 0.75 d |
| CNC Kitchen 2019 | An M3 into a 2.7 mm hole in PLA held 142 kg pull-out but only about 1 N·m torque |

Those pilot holes are for moulded plastic or one maker's printers; calibrate with a row on the coupon. Note the low torque in the Bambu table (0.25 N·m for M3): a screw into plastic cannot be tightened like a screw into metal.

## 9. Gaps

- No install temperature for nylon from any insert maker.
- No published wall count for inserts from Prusa or Bambu (the Bambu wiki could not be read).
- No quantitative test of horizontal against vertical insert holes, of install temperature alone, or of inserts in TPU.
- SPIROL's wall-loop and infill charts are graphics only; their values were not extracted.
- The QIDI nut-pocket allowance was seen only in a search excerpt.
- None of this has been tested by a team using this skill yet. The coupon's `inserts` preset is how a team turns it into its own numbers.
