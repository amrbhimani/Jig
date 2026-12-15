# TPU parts and printed belts

TPU is the flexible filament: intake rollers and flaps, wheel treads and bumpers, grip pads, and printed timing belts. It behaves unlike the rigid plastics in `materials.md`: "TPU" covers grades whose stiffness differs more than a hundredfold, it prints slowly, and parts are designed in their relaxed shape. This file covers the material, how to print it, and the printed-belt lessons from one FTC team. The belt geometry rules that ftc-cad's `ring_belt.py` and `timing_pulley.py` depend on are in ftc-cad's `references/printed-belts.md`; this file does not repeat them.

Status words: **sourced** (link given), **team-tested** (one team found it from a print that failed or had to be changed), **team rule** (one team's rule after a failure, not yet confirmed by a working part), **derived** (my arithmetic), **untested**.

## Contents

1. [TPU grades and stiffness](#1-tpu-grades-and-stiffness)
2. [Printing TPU](#2-printing-tpu)
3. [Using TPU on a robot](#3-using-tpu-on-a-robot)
4. [Printed timing belts](#4-printed-timing-belts)
5. [Gaps](#5-gaps)

## 1. TPU grades and stiffness

| Product | Hardness | Young's modulus | Other | Source |
|---|---|---|---|---|
| Bambu TPU 95A | 95A (name) | 9.2 MPa (XY) | tensile 29.6 MPa; elongation > 700 % | [Bambu TPU 95A TDS](https://cdn.shopify.com/s/files/1/0645/5876/0155/files/Bambu_TPU_95A_Technical_Data_Sheet.pdf) |
| Bambu TPU 95A HF | not stated on the sheet | 9.8 MPa XY, 7.4 MPa Z | tensile 27.3 / 22.3 MPa XY / Z; elongation > 650 % XY, > 480 % Z; density 1.22 g/cm³ | [Bambu TPU 95A HF TDS V1.0, reseller copy](https://www.additive-x.com/shop/mpattachments/file/viewonline/id/823/product_id/2584) |
| **Bambu TPU for AMS** | **Shore 68D** | **1190 MPa XY**, 600 MPa Z | tensile 22.4 / 11.2 MPa; elongation > 650 % XY but **31 % Z**; density 1.26 g/cm³ | [Bambu TPU for AMS TDS](https://cdn.shopify.com/s/files/1/1339/4265/files/Bambu_TPU_for_AMS_Technical_Data_Sheet.pdf) |
| Polymaker PolyFlex TPU95 | 95A | 33.6 MPa; 100 % modulus 11.1 MPa (ISO 37) | | [Polymaker wiki](https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/tpu/polyflex-tm-tpu95) |
| Polymaker PolyFlex TPU95-HF | 95A | 100 % modulus 15.5 MPa | | [Polymaker TDS V5.5](https://polymaker.com/wp-content/uploads/TDS_Polymaker_PolyFlex-TPU95-HF_V5.5_2025-12-29_EN.pdf) |
| NinjaTek Cheetah | 95A | 26 MPa (ASTM D638) | | [NinjaTek technical specs](https://ninjatek.com/support/technical-specs/) |
| NinjaTek NinjaFlex | 85A | 12 MPa | | same |
| NinjaTek Armadillo | 75D | 396 MPa | | same |
| Overture TPU | 95A | 100 % modulus 9.3 MPa | | [Overture TPU TDS](https://cdn.shopify.com/s/files/1/0207/3624/5824/files/OVERTURE_TPU_TDS_EN.pdf) |
| Prusament TPU 95A | **measured Shore A 92 / D 39** despite the name | 100 % modulus 8.9 MPa | | [Prusament TPU 95A TDS](https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-blog-prod/2025/05/ba179691-tds-prusament_tpu_95a_en.pdf) |

What this means (derived from the table):
- **"95A" grades alone differ about 3.7 times in Young's modulus** (9.2 to 33.6 MPa), though makers test differently, so treat the ratio as a rough guide. Their 100 % modulus differs about 1.7 times (8.9 to 15.5 MPa).
- **Bambu's "TPU for AMS" is about 130 times stiffer than Bambu TPU 95A** (1190 against 9.2 MPa, same maker and method). It is a hard grade made to feed through an automatic material system. A belt or flap designed for 95A will be far too stiff in it, and it stretches only 31 % across the layers.
- So **read the spool label**: product name and Shore hardness. Record it in the team config (`tpu.grade`, `tpu.shore`) and in any report that quotes a TPU part's stiffness or tension.

## 2. Printing TPU

- **Feed path (Bambu):** only "TPU for AMS" may go through the AMS, AMS lite or AMS 2 Pro; 85A, 90A and 95A HF must feed from the external spool path, the AMS HT's rear TPU outlet, or a bypass port. No TPU on a 0.2 mm nozzle ([Bambu wiki, TPU printing guide](https://wiki.bambulab.com/en/knowledge-sharing/tpu-printing-guide)).
- **Speed:** maximum volumetric flow in Bambu Studio's own profiles: TPU 85A 2.2, 90A 2.8, generic TPU 3.2, TPU 95A 3.6, TPU 95A HF 12, TPU for AMS 18 mm³/s ([BambuStudio filament profiles](https://github.com/bambulab/BambuStudio/tree/master/resources/profiles/BBL/filament)). Prusa: about 20 mm/s typical, 30-40 mm/s at most, part cooling off ([Prusa KB, flexible materials](https://help.prusa3d.com/article/flexible-materials_2057)). FTC docs: at most 50 mm/s on a direct-drive extruder, 20 mm/s on a Bowden ([FTC docs, advanced filaments](https://ftc-docs.firstinspires.org/en/latest/manufacturing/3d_printing/filament_choice/advanced_filaments/advanced_filaments.html)). gm0: direct drive "highly recommended" for TPU ([gm0, 3D printing](https://gm0.org/en/latest/docs/custom-manufacturing/3d-printing.html)).
- **Print time:** at 3.6 mm³/s, 10 cm³ of TPU takes at least 46 minutes of extrusion alone (derived: 10 000 / 3.6 s). Use the slicer's estimate when it is available.
- **Temperatures:** gm0 gives a TPU hotend of 210-250 °C and a bed up to 60 °C. Use the filament maker's settings first.
- **Drying:** Bambu: 95A HF and TPU for AMS 70 °C for 8 h in an oven, or 80-90 °C for 12 h on the heatbed; 85A and 90A 70 °C for 8 h, or 90 °C for 16 h on the heatbed; an AMS 2 Pro (65 °C maximum) "may not fully dry" TPU ([Bambu wiki, drying](https://wiki.bambulab.com/en/filament-acc/filament/dry-filament)). Prusament TPU: 60 °C for 4-6 h (Prusa KB).

## 3. Using TPU on a robot

- **Good uses** (FTC docs): intake rollers, wheel bumpers, and "occasionally low-load toothed belts". Teams also print TPU intake rollers on rigid PETG cores, and FRC teams print TPU wheels solid and change infill to set how soft they are ([printables FRC TPU wheels](https://printables.com/model/268121-frc-tpu-wheels), seen only in a search excerpt).
- **Model it relaxed.** A flap is printed straight, a belt as a round ring, a bumper in its unloaded shape. Bending and stretching happen at assembly. Keep the installed shape in a separate reference-only model for clearance checks, and never export it (**team-tested:** one team lost a print to a belt modelled stretched).
- **Mount it through something rigid.** No heat-set inserts in TPU (`inserts.md`); bolt it between a rigid printed or metal part and a clamp plate or wide washer. Put the TPU on a rigid core where it must hold a bore (a roller on a PETG hub).
- **Orient for bending.** Bending and stretching should load the printed lines, not pull layers apart: a belt prints on edge (ring axis vertical, width vertical); flat flaps, pads and fins print lying flat. This matters most for hard grades: Bambu TPU for AMS stretches only 31 % across the layers against more than 650 % along them.
- **Game-piece contact:** check the current game manual (ftc-rules) for rules on robot parts that touch game pieces.

## 4. Printed timing belts

Printed TPU belts can replace a bought belt when the right length isn't available or the belt needs fins or cleats. They are a low-load solution. A commercial 9 mm HTD 5 mm belt is "rated for 600 pounds", and that guide advises against pulleys under 24 teeth ([FRC Compendium, power transfer](https://frcdoneright.github.io/FIRSTCompendium/motion/power_transfer)); no published load or stretch test of a printed GT2 or HTD belt was found. A printed GT2 belt in TPU on PLA pulleys has been demonstrated without load data ([hackaday.io](https://hackaday.io/project/182852-3d-printed-gt2-profile-tpu-belt-with-pla-sprockets)).

What one FTC team learned printing finned HTD 5 mm belts in TPU on a 16-tooth and larger pulleys (geometry and generator rules in ftc-cad's `references/printed-belts.md`):

| Lesson | Status |
|---|---|
| Model the belt as a round ring in its relaxed shape. A belt modelled stretched between its pulleys could not be printed as a working belt | team-tested (a lost print) |
| Print it **on edge**, width vertical, so bending round a pulley never peels layers | team rule; follows from section 2 of `orientation-and-loads.md` |
| Belts printed **2 % shorter** than their path were so tight the motor would not turn | team-tested failure. Not proven to be the only cause: a free pulley pinched between spacer rings (0.2 mm total side play) and the TPU grade were not ruled out |
| Print a toothed belt **0.5 % short** on fixed centres, never more than 1 % without a strip test. A toothed belt drives through its teeth and needs only enough tension not to skip; heavy pre-stretch is for friction belts | team rule after the failure; not yet confirmed by a working belt |
| Printed pulley grooves at exactly the belt tooth radius had to be widened by 0.2 mm (`fits_mm.groove_extra_r`) | team-tested |
| Belt width at most the gap between bearings minus flanges and spacers: an 18 mm belt in a 24 mm gap was too wide; 12 mm fitted | team-tested |
| Key one pulley per belt (hex bore) and let the other spin free (round bore), so two driven shafts are not tied together | team rule |
| Check fins and cleats against structure on **both** runs: cleats on the return run sat 1.1 mm from a frame channel and were shortened | team-tested |
| Wrap a new belt round the smallest pulley by hand before fitting it | team rule, untested |

**Tension before quoting it.** Belt tension = stretch × Young's modulus × cross-section area, where the area includes the teeth and fin roots, not only the backing (physics; areas are design-specific). Work it out at the softest and stiffest modulus the spool could be, and compare the drag with the motor's torque at the shaft. With section 1's numbers (derived): at 0.5 % stretch and 30 mm² of section, 95A grades give about 1.4-5 N (9.2-33.6 MPa), but Bambu TPU for AMS gives about 180 N (1190 MPa). **The team's earlier upper bound of 200 MPa for "hard TPU" was too low for TPU for AMS.**

**Strip test, before a long print** (team rule, not yet run): print a strip 1.6 × 12 × 140 mm from the same spool, mark 100 mm, hang 1 kg and measure the stretch in mm. That measures the spool's modulus: E ≈ 51 / stretch_mm MPa (derived: 9.81 N over 19.2 mm² is 0.51 MPa, over a strain of stretch_mm %). The team's rule "belt stretch % = 0.3 × strip stretch in mm, capped at 1 %" is equivalent to aiming for about 4.6 N of tension in a belt of 30 mm² section (derived), a design value nobody has tested. Record the strip result as `tpu.strip_test_stretch_mm` in the team config.

**Deflection test, before powering the motor** (team rule, untested): push the middle of a belt run with about 200 g. 5-10 mm of movement is meant to be right; under 3 mm is too tight, so don't run the motor.

**Spin test** (team rule): with the belt off, each free (round-bore) pulley must spin freely on its shaft by hand.

## 5. Gaps

- No published load, stretch or life test of printed GT2 or HTD belts was found. One test of printed TPU 95A belt material (21.39 MPa at 650 N, 34.99 % elongation) is from a low-tier journal (doi 10.22214/ijraset.2025.71443) and was not used.
- Makers test TPU differently (ISO 527, ISO 37, ASTM D638), so stiffness ratios between makers are approximate.
- Bambu TPU 95A HF's sheet was read from a reseller's copy; Bambu's own page could not be fetched.
- The strip-test factor, the deflection limits and the 0.5 % belt shortening are one team's untested design values. Report them as such until a team logs a result.
