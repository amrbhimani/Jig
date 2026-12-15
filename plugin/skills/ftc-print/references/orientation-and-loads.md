# Orientation, walls and load paths

A printed part is a stack of welded layers. Along a layer it behaves roughly like the plastic; across layers it is only as strong as the weld between them. So the way a part sits on the bed decides where it can carry load. This file gives the published numbers behind that, how to trace a load path, the slicer settings that matter for strength, printability rules, and worked examples for the parts FTC teams print most.

Sources: CNC Kitchen (Stefan Hermann) test posts, makers' datasheets (see `materials.md`), printer makers' and print services' design guides, and peer-reviewed papers, each linked where used. "Derived" marks my arithmetic.

## Contents

1. [How much weaker across the layers](#1-how-much-weaker-across-the-layers)
2. [Tracing the load path](#2-tracing-the-load-path)
3. [Slicer settings that change strength](#3-slicer-settings-that-change-strength)
4. [Heat and creep](#4-heat-and-creep)
5. [Bolted joints](#5-bolted-joints)
6. [Designing for the printer](#6-designing-for-the-printer)
7. [Worked examples](#7-worked-examples)
8. [Gaps](#8-gaps)

## 1. How much weaker across the layers

**Hobby printers, real settings (CNC Kitchen):**

| Test | Across layers (Z) as share of along (XY) | Source |
|---|---|---|
| Prusament hooks, stock Prusa MK3S profiles, open room | PLA 40 vs 73 kg (55 %); PETG 25 vs 55 kg (46 %); ASA 17 vs 57 kg (29 %) | [Comparing PLA, PETG and ASA](https://www.cnckitchen.com/blog/comparing-pla-petg-amp-asa-feat-prusament) |
| Mini tensile bars at the best nozzle temperature | PLA about 40 vs 60 MPa (about 67 %, derived); PETG 32 vs 55 MPa (about 58 %, derived) | [Extrusion temperature and layer adhesion](https://www.cnckitchen.com/blog/the-influence-of-extrusion-temperature-on-layer-adhesion) |
| PLA hooks at every layer height tested | standing hooks at least 50 % weaker than lying | [Layer height and strength](https://www.cnckitchen.com/blog/the-influence-of-layer-height-on-the-strength-of-fdm-3d-prints) |
| eSUN ABS bars, by chamber temperature | open 54 %, passive about 50 °C 59 %, active 65 °C 75 % | [Does a heated chamber make prints stronger](https://www.cnckitchen.com/blog/does-a-heated-chamber-make-your-3d-prints-stronger) |

**Makers' datasheets** (solid, annealed and dried ISO bars, see `materials.md`) show smaller losses: Z/XY 0.68-0.89 for PLA, PETG, ABS and ASA, and 0.47-0.51 for carbon-fibre nylon.

**Design rule:** on a robot part, assume a load that pulls layers apart is carried at **about half** the strength of the same load along the layers, and less for ASA/ABS printed without an enclosure and for carbon-fibre nylon. Fibre-filled filaments are strongest along the layers and lose the most across them, so a stronger filament does not fix a badly oriented part.

Impact is worse still: Bambu's ASA datasheet gives 41.0 kJ/m² unnotched along the layers and 4.9 across them (`materials.md`).

## 2. Tracing the load path

Do this before choosing the orientation, for every part that carries load.

1. **List the loads.** Where does force enter (a screw, a shaft, a bearing, a game piece, a hit from another robot, a motor's torque) and where does it leave (the bolts to the channel, the bearing seat)? Include the rare large ones: a robot driving into a wall, a lift falling on its hard stop.
2. **Follow each load through the part,** from where it enters to where it leaves. Mark what the material in between does: bends, twists, pulls, crushes, shears.
3. **Find where it pulls layers apart.** For each candidate orientation, ask at each high-stress spot (inside corners, the root of a tab or boss, round holes): does the tensile stress here run along the layers or across them? Bending a feature that stands up from the bed puts its root in tension across the layers.
4. **Choose the orientation where the biggest loads run along the layers.** If two loads disagree, protect the larger one, or split the part into pieces that each print the right way and bolt them together.
5. **Then add the detail:** bed face, chamfers, teardrops, fillets, walls round holes. These depend on the orientation, which is why it comes first.

Put the orientation and the reason in the plan: "printed on its side so the bending at the corner runs along the layers; the bolt holes are horizontal teardrops".

## 3. Slicer settings that change strength

| Setting | Effect | Source |
|---|---|---|
| **Walls (perimeters) before infill** | At equal weight, 5 perimeters with 10 % infill were nearly 22 % stronger than 2 perimeters with 42 % infill (CNC Kitchen hooks, reported by 3ders). CNC Kitchen's own advice: "more perimeters rather than more infill" | [3ders report on CNC Kitchen's Smart Infill video](https://www.3ders.org/articles/20190208-stefan-at-cnc-kitchen-experimenting-with-smart-infill-for-stronger-3d-prints.html); [CNC Kitchen hook guidance](https://www.cnckitchen.com/blog/how-designs-the-strongest-hook-polymaker-competition) |
| **Local reinforcement** | 100 % infill only in the high-stress zone and 10 % elsewhere was 33 % stronger than the best equal-weight control (secondary report) | 3ders report above |
| **Infill density** | ABS bars: 20 % infill 15.6 MPa, 50 % 19.6 MPa, 100 % 36.4 MPa, so 20 % infill gives about 43 % of solid strength (derived) | [Fernandez-Vicente et al. 2016](https://handandmachine.org/classes/computational_fabrication/wp-content/uploads/2024/12/EffectofInfillparameters_Preprint.pdf) |
| **Infill pattern** | Changed tensile strength by less than 5 % | same paper |
| **Line width** | Layer adhesion rises with line width up to about 150 %. PLA hooks at 20 % infill: 2 perimeters at 100 % width about 20 kg; 4 at 100 % about 33 kg; 3 at 133 % about 37 kg; 2 at 200 % about 39 kg. Print quality unchanged to about 140 % | [CNC Kitchen, extrusion width](https://cnckitchen.com/blog/the-effect-of-extrusion-width-on-strength-and-quality-of-3d-prints) |
| **Layer height** | Keep it at or under half the nozzle diameter (0.2 mm or less on a 0.4 mm nozzle). Standing hooks at 0.3 mm held about half the load; below 0.15 mm added time and no strength | [CNC Kitchen, layer height](https://www.cnckitchen.com/blog/the-influence-of-layer-height-on-the-strength-of-fdm-3d-prints) |
| **Nozzle temperature** | Layer strength peaks near the top of the range: PLA 40 MPa at 230 °C against 37 MPa at 200 °C and 32 MPa at 270 °C; PETG 32 MPa at 245 °C against 18 MPa at 200 °C | [CNC Kitchen, extrusion temperature](https://www.cnckitchen.com/blog/the-influence-of-extrusion-temperature-on-layer-adhesion) |
| **Enclosure, for ABS** | Layer strength 54 % of flat in the open, 75 % in a 65 °C chamber | [CNC Kitchen, heated chamber](https://www.cnckitchen.com/blog/does-a-heated-chamber-make-your-3d-prints-stronger) |
| **Bigger nozzle** | "Strength is basically proportional to the amount of material"; a 0.8 mm nozzle does not bond layers better than a 0.4 mm one at equal wall thickness | [CNC Kitchen, big nozzles](https://www.cnckitchen.com/blog/big-nozzles-how-do-they-make-your-3d-prints-stronger) |
| **Annealing PLA** (100 °C, 45 min) | XY strength +7.5 %, layer strength unchanged, notched impact unchanged, and the part shrinks up to 10 % in X and Y and grows in Z. **Never anneal a part that has to fit** | [CNC Kitchen, annealing PLA](https://cnckitchen.com/blog/better-performing-3d-prints-with-annealing-but-part-1-pla) |

**Starting settings for structural robot parts** (a starting point drawn from the rows above, not a tested recipe): 0.2 mm layers on a 0.4 mm nozzle; 4 or more walls; 25-40 % infill, or local 100 % round bolts and bores; nozzle temperature at the upper half of the filament's range; line width 0.45 mm or a little wider. The FTC docs give a similar range for load-bearing parts: 3-5 walls, 40-60 % infill with 4-5 walls, layer height half the nozzle diameter, and no more than 90 % infill ([FTC docs, 3D printing](https://ftc-docs.firstinspires.org/en/latest/manufacturing/3d_printing/filament_choice/advanced_filaments/advanced_filaments.html) and the pages linked from it). Record the team's real settings with the coupon results, because fits change with them.

## 4. Heat and creep

**Heat.** CNC Kitchen loaded hooks in an oven: Prusament PLA softened at 60 °C and failed at about 65 °C, PETG at 80 and about 85 °C, ASA at 110 and 120 °C ([comparison post](https://www.cnckitchen.com/blog/comparing-pla-petg-amp-asa-feat-prusament)); PA12-CF at 160 and 170 °C, PA6-CF at 195 and 205 °C ([CF nylon post](https://www.cnckitchen.com/blog/carbon-fiber-nylon-in-3d-printing-pa6-vs-pa12-tested)). A peer-reviewed hot-car study in Arizona summer measured, after 1 h in the sun, cabin air of about 47 °C and a dashboard of about 69 °C (Vanos et al. 2018, [ASU summary](https://news.asu.edu/20180516-discoveries-asu-study-hot-cars-can-hit-deadly-temperatures-within-one-hour); °C derived from the published °F). **So a PLA part under load can deform in a car parked in the sun,** and PETG is marginal on a dashboard. Robots travel to events in cars and trailers.

**Creep** is slow deformation under a constant load: a clip that loosens, a preloaded bracket that sags, a bolt that loses its clamp. In a peer-reviewed 3-hour test at 10 and 20 MPa and 25-60 °C, PLA crept most, then tough PLA, ABS and CPE (a PETG-family copolyester), with PC least; at 60 °C every material except PC failed quickly (Dogan 2022, [Strojniški vestnik 68(7-8)](https://www.sv-jme.eu/?ns_articles_pdf=%2Fns_articles%2Ffiles%2Fojs30%2F191%2F63073da9a438a.pdf&id=6869)). The paper advises PLA only for room temperature and no or very low static load. In CNC Kitchen's week-long bolt test (M4 at 0.8 N·m), unannealed PA6-CF needed retightening almost daily; PA12-CF, PLA and ASA about once; annealed PA6-CF (8 h at 110 °C) behaved like the others ([CF nylon post](https://www.cnckitchen.com/blog/carbon-fiber-nylon-in-3d-printing-pa6-vs-pa12-tested)).

**Design rule:** keep constant loads (springs, preloaded clamps, tensioned belts, a lift held up by a printed part) off PLA; prefer metal or a spring for anything that must hold force for weeks; recheck bolt tightness on printed joints during the season.

## 5. Bolted joints

- **Preload is large.** CNC Kitchen computes that an M3 bolt at 1 N·m gives more than 1500 N of clamp force (friction coefficient 0.14) ([helicoil and insert test](https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment)). Spread over an ISO 7089 M3 washer (3.2 mm bore, 7.0 mm OD, about 30 mm² of face) that is about 49 MPa (derived), already above the 35-52 MPa tensile strengths of PLA in `materials.md`. No published crush test of printed plastic under a washer was found, so take this as a reason to use washers and moderate torque, not as a measured limit.
- **Always use a washer or a flanged head** on a printed face, and don't tighten as if into metal. Stratasys Direct recommends cap screws, flanged screws and washers, and says lock nuts, embedded nuts and inserts are all stronger than threads cut in the plastic ([Stratasys Direct FDM guide](https://www.stratasys.com/siteassets/sdm/content---website-storage/design-guides/dg_sdm_fdm_0725a.pdf)).
- **Clamp across the layers, not along them, where you can.** Clamp force squeezing the stack of layers presses the welds together; a boss or tab that the bolt load bends or pulls lifts them apart (reasoning from section 1).
- **Clamp printed parts against metal.** Bolting a printed bracket to goBILDA channel or REV extrusion lets the metal carry the long spans; the print only needs to be strong locally.
- Threads in plastic: `inserts.md`.

## 6. Designing for the printer

| Rule | Value | Source |
|---|---|---|
| Unsupported overhang | about 45° from vertical (UltiMaker, Hubs); 45-60° depending on nozzle and cooling, up to 75° on Prusa's newest printers (Prusa); Bambu datasheets list 55° for PLA Basic and about 70° for PETG, ABS, ASA and PA-CF | [UltiMaker](https://ultimaker.com/learn/design-for-fff-3d-printing-maximize-your-success/), [Hubs](https://www.hubs.com/knowledge-base/how-design-parts-fdm-3d-printing/), [Prusa KB](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135), Bambu TDS in `materials.md` |
| Bridge | some sag unless under 5 mm (Hubs); up to 10 mm needs no support (UltiMaker); Bambu datasheets list 30-40 mm | same |
| Wall widths, 0.45 mm lines | 1 perimeter about 0.45 mm, 2 about 0.9, 3 about 1.35, 4 about 1.8 mm; thinner than one perimeter will not print | Prusa KB |
| Supporting walls | 1.2-1.5 mm; ribs at least 1.5 mm | [Xometry](https://www.xometry.com/resources/3d-printing/mini-guide-fdm-3d-printing/) |
| Pins | pins under 5 mm diameter may be perimeter-only and weak: add a base fillet or use a metal pin | Hubs |
| Holes | at least 2 mm; for accuracy design undersize and drill | UltiMaker |
| Elephant's foot | 45° chamfer on edges touching the bed (UltiMaker, Hubs); use a chamfer, not a fillet, there, because a fillet on the bed side is a steep overhang (Prusa KB) | as above |
| Horizontal holes | teardrop (point up, 45° roof) or flat roof, or turn the part so the hole is vertical (Hubs) | Hubs; teardrop is general practice, see `fits.md` |
| Inside corners | fillets reduce stress concentration (Stratasys Direct, Hubs); no published test gives a radius for printed parts | Stratasys Direct guide; [Hubs](https://www.hubs.com/knowledge-base/key-design-considerations-3d-printing/) |

**Inside-corner radius (my inference, untested):** a fillet of at least one or two line widths (about 0.5-1 mm on a 0.4 mm nozzle) lets the perimeters run round the corner instead of turning sharply. A peer-reviewed study found printed PLA only mildly notch-sensitive in a one-time static overload (Ahmed and Susmel 2018, [preprint](https://eprints.whiterose.ac.uk/123322/1/3D%20Printed%20PLA_TCD.pdf)), but robots see repeated impacts, where corners matter more. Use larger fillets at the root of anything that bends: arms, tabs, bosses.

**Fit on the bed.** Check the part's size in its print orientation against `printer.bed_mm` in the team config. Leave a few millimetres to the edges for a brim or skirt.

## 7. Worked examples

### 7.1 L-bracket (mounting a sensor, servo or plate to a channel)

**Loads:** the mounted item's weight and hits push on one leg; the other leg is bolted to the channel. The corner bends.

**Orientation:** **on its side**, so the L shape lies in the bed plane. Bending at the corner then runs along the layers. Printed with one leg flat on the bed, the other leg stands up, and the corner's tensile side runs across the layers, which is the weak case in section 1 (CNC Kitchen's hooks are the same shape and broke at about half the load standing up).

**Cost:** the bolt holes through the legs are now horizontal. Teardrop them and use the team's `fits_mm.m4_clear_horiz` (the `horizontal` coupon), or the starting value in `fits.md`.

**Details:** fillet the inside corner (section 6); a gusset in the plane of the L if it bends; 4 or more walls; washers under the bolt heads.

### 7.2 Hub (printed hub on an 8 mm REX or 5 mm hex shaft, bolted to a wheel, arm or sprocket)

**Loads:** motor torque enters through the hex bore and leaves through the bolts on the bolt circle; side loads from a wheel or arm try to tip it on the shaft.

**Orientation:** **axis vertical.** Torque then shears the part within the layer plane, the hex bore prints accurately (vertical holes are round and true), and the bolt holes are vertical. Bolt clamp force squeezes the layers together.

**Weak spot:** the joint between the flange and the boss, where a tipping load bends the boss across the layers. Make the boss short and stout, fillet its root, and let the bearing or shaft collar take the side load.

**Details:** hex bore from `fits_mm.rex8_hex_drive_af` or `rev5_hex_drive_af`; walls round the hex at least as thick as the bolt-hole walls; local 100 % infill round the hex and bolts; a 45° chamfer at the bed side of the bore so elephant's foot doesn't narrow it.

### 7.3 Pulley or sprocket

**Loads:** belt or chain tension pulls radially; torque passes from the bore to the teeth.

**Orientation:** **axis vertical,** like the hub. Teeth are vertical walls and the load on them is in the layer plane.

**Details:** flanges as 45° chamfers so they print without supports; a printed groove for a printed belt tooth gets extra radius (`fits_mm.groove_extra_r`, an allowance; one team needed 0.2 mm after the first print, see `tpu.md`); one pulley per belt keyed (hex) and the other free (round bore), so two driven shafts are not tied together.

### 7.4 Printed TPU belt

**Loads:** the belt bends round each pulley and carries tension along its length.

**Orientation:** **on edge, width vertical:** the ring lies on the bed with its axis vertical. Bending round a pulley then happens in the layer plane and never peels layers apart; tension runs along the printed lines.

**Details:** model it as a round ring in its relaxed shape, never the stretched installed shape. Length, tension, tests and geometry are in `tpu.md` and ftc-cad's `references/printed-belts.md`.

### 7.5 Arm or lever (a printed arm on a shaft, carrying a claw or game piece)

**Loads:** the payload's weight and acceleration bend the arm in its plane of swing; hits and twists bend it sideways; the root at the hub carries the largest bending moment.

**Orientation:** **flat,** with the arm's plane of swing on the bed and the pivot hole vertical. Both in-plane bending and sideways bending then put tension along the layers. Printed standing on its edge, a sideways hit would bend it across the layers.

**Stiffness check:** a printed arm usually fails by bending too much before it breaks. For a cantilever of length L, the tip moves F·L³/(3·E·I). Take E from the datasheet (`materials.md`, XY modulus) and remember a part with partial infill is less stiff than the solid test bar. Long arms are where a goBILDA channel or REV extrusion with printed end pieces beats an all-printed arm.

**Details:** fillet the root generously; keep material in the outer walls (the bending is carried by the faces farthest from the middle), with 4 or more walls rather than high infill; lighten with pockets in the middle of the web, not at the edges; carbon-fibre nylon or PETG if the team can print it.

## 8. Gaps

- No primary CNC Kitchen source was found for the perimeters-versus-infill comparison; the 22 % and 33 % figures are from a 3ders report of his video.
- No CNC Kitchen numbers for gyroid against grid or cubic infill.
- No published test of inside-corner fillet radius on a printed bracket, and none of washers crushing printed plastic.
- No dedicated published PLA-versus-PETG creep test beyond Dogan 2022.
- Service-bureau guides from Protolabs, Markforged and Xometry's full guide could not be read.
- None of the worked examples has been tested by a team using this skill. Their orientations follow from the tests above; the hub, pulley and belt orientations match what one FTC team printed and ran.
