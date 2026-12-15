# Fits: starting values before the team's coupon

How big to model a hole, bore, hex, bearing seat or slot so the real part fits, **until the team has printed the fit coupon**. After that, the team config (`fits_mm`) wins over every number here. Each value says where it came from and whether anyone has tested it.

Status words used below:
- **sourced:** a published number, with its link.
- **team-used:** one FTC team modelled it this way and the part worked on their printer (one printer, one material); not a general result.
- **team-tested:** one team found it by a failed or adjusted print.
- **starting value:** a search-range midpoint for the coupon; not tested on any printer by this skill.

## Contents

1. [Why printed sizes differ from the model](#1-why-printed-sizes-differ-from-the-model)
2. [Starting values for FTC hardware](#2-starting-values-for-ftc-hardware)
3. [General clearances from printer makers and print services](#3-general-clearances-from-printer-makers-and-print-services)
4. [Slicer compensation](#4-slicer-compensation)
5. [Horizontal holes](#5-horizontal-holes)
6. [Gaps](#6-gaps)

## 1. Why printed sizes differ from the model

- **Holes print small.** Two causes, both described by nophead ([HydraRaptor, polyholes](https://hydraraptor.blogspot.com/2011/02/polyholes.html)): the exported mesh replaces a circle with a polygon whose flat sides sit inside it (shrinking it by cos(180°/n) for n sides), and the extruded filament cuts the corner on a curved path, which nophead considers the larger effect. CNC Kitchen measured printed insert holes about 0.25 mm under the CAD size on a Prusa CORE One L in PLA and recommends adding 0.2-0.3 mm to small holes ([CNC Kitchen, insert datasheets](https://www.cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong)).
- **Other causes** listed by Bambu's wiki: material shrinkage, elephant's foot, wet filament, untuned flow, holes close to the nozzle size, the seam ([Bambu wiki, X-Y hole and contour compensation](https://wiki.bambulab.com/en/software/bambu-studio/xy-hole-contour-compensation)).
- **Export resolution.** Export meshes at high refinement so the polygon error is small (nophead: about 22 sides keeps it near 1 %).
- **So the amount depends on the printer, material, slicer settings and hole direction.** That is why the coupon exists; a published number tells you where to centre the coupon's ladder, not what to model.

## 2. Starting values for FTC hardware

Vendor sizes are from ftc-parts. "Model" is the modelled size to use before the coupon. Each row's coupon preset and team-config key is given so the value can be replaced.

| Feature | Vendor size | Model before the coupon | Status | Coupon preset → `fits_mm` key |
|---|---|---|---|---|
| M3 clearance hole, vertical | M3 screw; ISO 273 clearance fine 3.2, medium 3.4, coarse 3.6 mm (ftc-parts `standards.md`) | 3.4 mm | starting value (ISO medium; printed holes come out small, so it may be tight) | `gobilda` or `rev` → `m3_clear` |
| M4 clearance hole, vertical (goBILDA) | M4; ISO 273 fine 4.3, medium 4.5, coarse 4.8 mm | 4.5 mm | starting value (ISO medium) | `gobilda` → `m4_clear` |
| M4 clearance hole, horizontal | as above | 4.6 mm, teardrop | starting value | `horizontal` → `m4_clear_horiz` |
| 8 mm REX hex, drive fit | 7 mm across flats (goBILDA) | 7.2 mm across flats | **team-used** (one team's printed wheel on a REX shaft) | `gobilda` → `rex8_hex_drive_af` |
| Free spin on an 8 mm shaft or REX tips | 8 mm (goBILDA) | 8.3 mm round | starting value | `gobilda` → `rex8_round_free` |
| goBILDA bearing seat (14 mm OD flanged bearing) | 14 mm OD | 14.0 mm, then the coupon ladder 13.9-14.15 | starting value; press fits must come from the coupon | `gobilda` → `bearing14_press` |
| REV 5 mm hex, drive fit | 5 mm hex (REV bearing bore 5.0 across flats) | 5.2 mm across flats | starting value | `rev` → `rev5_hex_drive_af` |
| Round bore over a REV 5 mm hex, free spin | across-corners size not published by REV | measure the shaft; 6.0 mm as a ladder midpoint | starting value | `rev` → `rev5_round_free` |
| REV bearing seat | REV bracket bearing seat 9 mm hole (ftc-parts `rev.md`) | check the bearing's OD first | starting value | `rev` → `bearing9_press` |
| 6 mm D-shaft bore (goBILDA) | 6 mm, 5.5 mm flat to round | 6.1 mm, flat kept 0.5 mm deep | starting value | `inserts` → `d6_drive` |
| M3 heat-set insert hole | maker's hole 4.0 mm (CNC Kitchen / ruthex) | 4.2 mm | **sourced:** CNC Kitchen found 4.2 mm CAD "just about perfect" on its printer | `inserts` → `insert_m3_hole` |
| M4 heat-set insert hole | maker's hole 5.6 mm | 5.8 mm | starting value (CNC Kitchen's +0.2-0.3 mm rule applied) | `inserts` → `insert_m4_hole` |
| M3 machine screw into plastic, vertical | M3 | PLA 2.72 mm; PETG HF 2.60 mm | **sourced** for Bambu printers ([Bambu forum, MakerWorld post](https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352)) | add a row to the coupon |
| M3 machine screw into plastic, horizontal | M3 | PLA 2.90 mm; PETG HF 2.90 mm | **sourced**, same post | add a row |
| Printed groove for a printed belt tooth | belt tooth radius | tooth radius + 0.2 mm | **team-tested:** grooves at exactly the tooth radius had to be widened by 0.2 mm | `groove_extra_r` (an allowance) |
| Moving part past structure | — | 3 mm clearance minimum, 5 mm preferred | **team rule** after a 1.1 mm near-miss; not a print tolerance | — |

## 3. General clearances from printer makers and print services

For features without a row above (slots, pins, printed parts sliding in printed parts):

| Source | Clearance |
|---|---|
| Prusa Knowledge Base ([modeling with 3D printing in mind](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135)) | accuracy "at least 0.2 mm"; moving parts such as hinges at least 0.3 mm |
| UltiMaker ([design for FFF](https://ultimaker.com/learn/design-for-fff-3d-printing-maximize-your-success/)) | 0.6 mm gap for print-in-place moving parts |
| Bambu wiki ([printing large files](https://wiki.bambulab.com/en/bambu-studio/manual/3d-print-large-files)) | 0.15-0.3 mm tolerance on pegs joining split parts |
| University of Florida makerspace, Prusa MK4/XL ([tolerances](https://makerspace.uflib.ufl.edu/services/3dprocess/recommended-software-for-3d-printing/designing-for-3d-printing-tolerances-on-the-mk4-and-xl/)) | loose 0.30-0.40 mm, sliding 0.20-0.25 mm, snug 0.15-0.20 mm |
| Stratasys Direct ([FDM design guide](https://www.stratasys.com/siteassets/sdm/content---website-storage/design-guides/dg_sdm_fdm_0725a.pdf)) | assembly clearance equal to the layer thickness, on industrial FDM machines |
| Hubs / Protolabs Network ([dimensional accuracy](https://www.hubs.com/3d-printing/dimensional-accuracy/)) | service tolerance ±0.5 % with a lower limit of ±0.5 mm |

| Sovol ([tolerances and clearances](https://www.sovol3d.com/blogs/news/fdm-3d-printing-tolerances-clearances-how-to-design-parts-that-fit)) | per side: press 0.05-0.15 mm, sliding 0.2-0.3 mm; print-in-place 0.3-0.4 mm total |
| Snapmaker ([3D printing tolerances](https://www.snapmaker.com/blog/3d-printing-tolerances)) | clearance 0.3-0.5 mm, transition 0.1-0.2 mm, interference 0 to −0.05 mm |
| FTC docs, tolerancing ([ftc-docs](https://ftc-docs.firstinspires.org/en/latest/manufacturing/3d_printing/designing_and_slicing/tolerancing/tolerancing.html)) | a 4 mm hole printed as 3.6 mm in their example; test 2.8-3.2 mm holes for M3 self-tapping; start compensation at −0.2 mm |
| FRCDesign.org ([design for 3D printing](https://frcdesign-org.pages.dev/design-handbook/structure/design-for-3d-printing)) | start at 0.1-0.5 mm; printed hex bores can turn round under torque, so use metal hex inserts where torque is high |

These disagree with each other and some do not say whether they mean per side or on the diameter. That is the point of the coupon. Where a source is unclear, read it as on the diameter (the smaller allowance) and confirm on the coupon.

**Bearings pressed into printed seats** (peer-reviewed, PETG): seats printed 0.1 and 0.2 mm under the bearing's diameter; pressing a bearing into the 0.2 mm undersize seat took about 585 N ([Petrović et al.](https://scidar.kg.ac.rs/bitstream/123456789/21571/1/M33_MVM%20Petrovic.pdf)). In a follow-up, a second press took about 33 % less force and the pull-out force fell about 17 % ([Jovanović Pešić et al.](https://scidar.kg.ac.rs/bitstream/123456789/22638/1/M24-JovanovicPesic-Tribology%20in%20industry.pdf)), so **a press-fit seat loosens each time the bearing is pulled and pressed again**. Design seats so bearings stay in for the season, or give them a retaining lip or plate. Sovol suggests 0.05-0.10 mm per side for press and about +0.2 mm on the diameter for slip ([Sovol bearing housings](https://www.sovol3d.com/blogs/news/3d-printing-bearing-housings-how-to-design-and-fit-bearings-in-fdm-parts)), without a source. The coupon's bearing ladder (−0.1 to +0.15 mm) covers these.

## 4. Slicer compensation

Slicers can shrink or grow holes and outlines for you. **Use either slicer compensation or CAD allowances for a feature, not both, and keep the slicer settings fixed once the coupon is printed:** the coupon's results are only valid for the settings it was printed with. Record any compensation in the `fits_mm.source` line.

- **Bambu Studio:** separate X-Y hole compensation and X-Y contour compensation, set per filament; Bambu suggests calibrating hole compensation with an M6 screw ([Bambu wiki](https://wiki.bambulab.com/en/software/bambu-studio/xy-hole-contour-compensation)). Elephant-foot compensation shrinks the first layer's outline; the wiki's example is 0.2 mm, and it says to re-measure after changing build plates ([Bambu wiki, elephant foot](https://wiki.bambulab.com/en/software/bambu-studio/parameter/elephant-foot)). Its shrinkage setting does not change internal features ([Bambu wiki, shrinkage](https://wiki.bambulab.com/en/knowledge-sharing/3d-prints-shrinkage)).

| Slicer | Setting | Default | Source |
|---|---|---|---|
| Bambu Studio | X-Y hole compensation | 0; a positive value enlarges holes, and the diameter changes by twice the value. The wiki's example: an M6 hole printed 5.66 mm; entering half the error left it 0.04 mm oversize | [Bambu wiki](https://wiki.bambulab.com/en/software/bambu-studio/xy-hole-contour-compensation); [BambuStudio source, PrintConfig.cpp](https://github.com/bambulab/BambuStudio/blob/master/src/libslic3r/PrintConfig.cpp) |
| Bambu Studio | X-Y contour compensation | 0; grows or shrinks outer outlines | same |
| Bambu Studio | Elephant-foot compensation | 0 in the code, but every Bambu system process preset sets 0.15 mm | [BambuStudio process profiles](https://github.com/bambulab/BambuStudio/tree/master/resources/profiles/BBL/process) |
| PrusaSlicer | XY size compensation | 0; grows or shrinks the whole object, holes included | [PrusaSlicer source](https://github.com/prusa3d/PrusaSlicer/blob/master/src/slic3r-shared/src/Slic3r/Biz/Config/Legacy/PrintConfig.cpp) |
| PrusaSlicer | Elephant-foot compensation | 0 in the code; Prusa's system profiles use 0.2 mm (0 on 0.25 and 0.3 mm nozzles). Prusa KB: "values around 0.2 mm usually work well" for a 0.4 mm nozzle | [Prusa profiles](https://github.com/prusa3d/PrusaSlicer-settings-prusa-fff/blob/main/PrusaResearch/2.5.19.ini); [Prusa KB](https://help.prusa3d.com/article/elephant-foot-compensation_114487) |
| Cura | Horizontal expansion | 0; a negative value enlarges holes. The initial-layer version (also 0) counters elephant's foot | [Cura fdmprinter.def.json](https://github.com/Ultimaker/Cura/blob/main/resources/definitions/fdmprinter.def.json) |
| Cura | Hole horizontal expansion | 0; a positive value enlarges holes only (its maximum-diameter setting, also 0, means all holes) | same |

**Which to use:** the elephant-foot compensation in the maker's presets is worth keeping (it is on by default in Bambu and Prusa profiles). For holes, the CAD allowance from the coupon is easier to share, because it travels with the model and works on any printer the team uses. If a team prefers slicer hole compensation instead, it must print the coupon with that compensation on and record the setting.

**Printer makers' stated accuracy:** Prusa: 0.3 mm in X and Y and 0.1 mm in Z, down to 0.05 mm after calibration ([Prusa FAQ](https://help.prusa3d.com/en/article/faq-frequently-asked-questions_1932)); Creality Ender-3 V3: ±0.2 mm ([Creality](https://www.creality.com/kr/products/creality-ender-3-v3)). No part-tolerance figure was found for Bambu's X1, P1 or A1. Errors of this size are why a press fit or a drive fit can only come from a coupon.

## 5. Horizontal holes

A hole whose axis is parallel to the bed has an unsupported roof that sags, so it prints smaller at the top ([CNC Kitchen, insert tips](https://www.cnckitchen.com/blog/tipps-amp-tricks-fr-gewindeeinstze-im-3d-druck-3awey)).

- **Teardrop** the hole: a point at the top with 45° sides, so the roof is an overhang the printer can print (45° is the common self-supporting limit; `orientation-and-loads.md` section 6). A **flat roof** (a short bridge across the top of the hole) also works for small holes.
- **Or turn the part** so the hole is vertical (Hubs).
- **Calibrate separately.** Horizontal holes need their own values: print the coupon's `horizontal` preset and record `m4_clear_horiz` and `rex8_round_free_horiz`. Bambu's forum table above gives M3 screw holes in PLA 0.18 mm larger horizontal than vertical (2.90 against 2.72 mm), which shows the size of the difference on one printer.

## 6. Gaps

- No printer maker publishes press-fit allowances for ball bearings in printed housings; the published bearing studies are in PETG on one printer each. Bearing seats come from the coupon.
- REV does not publish the across-corners size of its 5 mm hex shaft (ftc-parts `rev.md`), so the round-bore-over-hex value must come from measuring the shaft.
- The team-used and team-tested rows come from one team on one printer (a Bambu X1 Carbon); the material of the hex-bored wheel was not recorded. They are not general results.
- None of the starting values has been tested by this skill on any printer. Every one is a coupon midpoint.
