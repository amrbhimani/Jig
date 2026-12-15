# Materials for printed robot parts

Which filament for which robot part, and the datasheet numbers behind the choice. Every number below was read from the maker's own technical data sheet (TDS), linked in the source list at the end. TPU is covered in `tpu.md`.

## Contents

1. [Choosing, in one table](#1-choosing-in-one-table)
2. [How to read datasheet numbers](#2-how-to-read-datasheet-numbers)
3. [PLA](#3-pla)
4. [PETG](#4-petg)
5. [ABS and ASA](#5-abs-and-asa)
6. [Nylon and carbon-fibre nylon](#6-nylon-and-carbon-fibre-nylon)
7. [PC and PC blends](#7-pc-and-pc-blends)
8. [Drying and enclosure](#8-drying-and-enclosure)
9. [Sources](#9-sources)
10. [Gaps](#10-gaps)

## 1. Choosing, in one table

| Material | Use it on a robot for | Avoid it for | Why (details below) |
|---|---|---|---|
| **PETG** (usual default) | Brackets, mounts, guides, funnels, spacers, pulleys, hubs, sensor mounts | Parts near motors that run hot for long; parts that must stay very stiff | Heat deflection about 10-20 °C above PLA; prints on an open printer; tougher than PLA on Prusament's impact test (section 4) |
| **PLA** | Prototypes, fit tests, jigs, stiff parts with light or short loads, cosmetic parts | Parts under constant load (springs, preloaded clips, belt tensioners), parts in a hot car or touching a motor, parts hit hard | Stiffest of the easy plastics, but heat deflection around 55 °C and low notched impact |
| **ABS / ASA** | Parts that see heat (near motors, in sun, left in a car), parts that need to survive impact along the layers | Anything if the team has no enclosed printer; parts loaded across layers in impact | Heat deflection 84-103 °C; high notched impact in XY, but the lowest impact across layers of any material here |
| **CF nylon** (PA6-CF, PAHT-CF, PA11-CF) | Stiff, light, hot or highly loaded parts loaded along the layers: arms, gear plates, drive brackets | Parts loaded across layers (Z strength is only about half of XY); printers without a hardened nozzle; damp storage | Highest XY strength and stiffness and heat deflection far above the rest, but wet nylon loses much of its strength |
| **PC / PC blend** | Heat and strength together on a printer that can run it | Open printers | Tensile around 60 MPa with heat deflection above 90 °C |
| **TPU** | Belts, flaps, intake rollers and wheels, bumpers, grip pads, game-piece contact | Anything that must hold a position or size under load | See `tpu.md` |

Before choosing anything other than PLA, PETG or TPU, check `materials.available` in the team config and whether the printer is enclosed and has a hardened nozzle. Then check the game manual (ftc-rules) for any material limits on robot parts.

## 2. How to read datasheet numbers

- **Test bars are solid.** Bambu and Polymaker print their test bars at 100% infill (Bambu also anneals and dries them first). A real part with 3 walls and 20% infill is weaker. Use the numbers to **compare materials**, not to size a part.
- **XY and Z.** XY = bar printed flat and pulled along the layers. Z = bar printed upright and pulled across the layers, which tests layer adhesion. Bambu and Polymaker give true Z values. Prusament's "Vertical xz" column is a bar printed on its edge, so the layers still run along the pull; it is **not** a Z test. Prusament's layer-strength number is "Interlayer Adhesion", from Prusa's own in-house method, and is not comparable with ISO Z bars.
- **Makers' numbers drift between sheet versions.** For example Bambu PLA Basic tensile XY/Z was 39/35 MPa in a V2.0 copy and is 35/31 MPa in V3.0; Bambu PAHT-CF Z went from 64 to 47 MPa. The values here are from the versions listed in section 9. Compare within one maker where you can.
- **Heat deflection temperature (HDT)** is the temperature at which a loaded bar bends a set amount (ISO 75). It is quoted at 0.45 MPa and 1.8 MPa load. For "will this sag in a hot car or next to a motor", use it as the ceiling, and stay well below it under constant load.

## 3. PLA

| Property | Bambu PLA Basic (V3.0) | Polymaker PolyLite PLA (V5.4) | Prusament PLA (v1.1) |
|---|---|---|---|
| Tensile strength XY / Z | 35 ± 4 / 31 ± 3 MPa (Z/XY 0.89) | 52.3 / 40.5 MPa (Z/XY 0.77) | 51 ± 3 MPa horizontal; interlayer adhesion 17 ± 3 MPa (in-house) |
| Young's modulus XY | 2580 MPa | 3427 MPa | 2.3 GPa |
| Elongation at break XY / Z | 12.2 / 7.5 % | 6.3 / 1.8 % | 2.9 % at yield |
| Charpy impact XY | 26.6 unnotched; 7.9 notched kJ/m² | 3.3 notched kJ/m² | 13 unnotched kJ/m² (edgewise) |
| Charpy impact Z | 13.8 kJ/m² | not given | not given |
| HDT 0.45 / 1.8 MPa | 57 / 54 °C | 60 / 58 °C | 55 / 55 °C |

**On a robot:** PLA is the stiffest easy plastic, accurate, and prints on anything, so it is right for fit tests, prototypes and stiff parts with light loads. Its heat deflection of 55-60 °C is the limit to respect: a robot left in a closed car in summer, or a mount touching a motor or regulator that runs hot, can pass it. PLA also creeps (slowly deforms) under constant load more than PETG; see `orientation-and-loads.md` for the published creep test. Its notched impact is low, so a sharp inside corner on a PLA part that gets hit is where it cracks.

## 4. PETG

| Property | Bambu PETG Basic (V3.0) | Bambu PETG HF (V1.0) | Polymaker PolyLite PETG (V5.4) | Prusament PETG (v1.1) |
|---|---|---|---|---|
| Tensile strength XY / Z | 51 ± 1 / 35 ± 6 MPa (0.69) | 34 ± 4 / 23 ± 4 MPa (0.68) | 50.8 / 42.8 MPa (0.84) | 47 ± 2 MPa; interlayer adhesion 18 ± 4 MPa |
| Young's modulus XY | 2780 MPa | 1810 MPa | 2117 MPa | 1.5 GPa |
| Elongation at break XY / Z | 9.5 / 5.2 % | 8.6 / 5.1 % | 8.4 / 3.3 % | 5.1 % at yield |
| Charpy impact XY | 34.2 kJ/m² | 31.5 unnotched; 6.2 notched | 2.6 notched | unnotched: no break; notched 6 ± 1 |
| Charpy impact Z | 10.5 kJ/m² | 10.6 kJ/m² | not given | not given |
| HDT 0.45 / 1.8 MPa | 71 / 68 °C | 69 / 62 °C | 78 / 75 °C | 68 / 68 °C |

**On a robot:** the usual default for structure. It is no stronger than PLA in tension on these sheets, and less stiff, but its heat deflection is 10-20 °C higher and it prints on an open printer (Polymaker: closed chamber "No Needed"). Toughness depends on the sheet: Prusament's unnotched PETG bars did not break where its PLA bars broke at 13 kJ/m², but on Bambu's sheets the gap is small (unnotched XY 34.2 against PLA's 26.6 kJ/m²) and PETG is lower across the layers (Z 10.5 against 13.8 kJ/m²). In CNC Kitchen's pendulum test of printed Prusament bars, notched impact was PLA 5, PETG 8.6 and ASA 18 kJ/m² ([comparison post](https://www.cnckitchen.com/blog/comparing-pla-petg-amp-asa-feat-prusament)). So PETG is tougher than PLA along the layers, but that does not excuse loading layers apart. Two grades from one maker can differ a lot (Bambu PETG Basic 51 MPa XY against PETG HF 34 MPa), so record the exact product in the team config with the coupon results.

## 5. ABS and ASA

| Property | Bambu ABS (V3.0) | Polymaker PolyLite ABS | Bambu ASA (V3.0) | Polymaker ASA | Prusament ASA (v1.1) |
|---|---|---|---|---|---|
| Tensile XY / Z | 33 / 28 MPa (0.85) | 33.4 / 29.7 MPa (0.89) | 37 / 31 MPa (0.84) | 43.8 / 32 MPa (0.73) | 42 MPa; interlayer adhesion 11 ± 1 MPa |
| Young's modulus XY | 2200 MPa | 2247 MPa | 2450 MPa | 2379 MPa | 1.6 GPa |
| Charpy XY (notched) | 39.3 unnotched; 21.5 notched | 18.0 notched | 41.0 unnotched; 19.6 notched | 10.3 notched | 25 unnotched; 12 notched |
| Charpy Z | **7.4** | not given | **4.9** | 6.7 notched | not given |
| HDT 0.45 / 1.8 MPa | 87 / 84 °C | 100 / 98 °C | 100 / 92 °C | 103 / 100 °C | 93 / 86 °C |

**On a robot:** choose ABS or ASA for heat (84-103 °C heat deflection) and for impact along the layers, where notched impact is 2-3 times PLA's. But they are the **weakest of all here across the layers in impact** (Bambu ASA drops from 41.0 to 4.9 kJ/m² from XY to Z), so orientation matters even more than with PLA. Polymaker says both need a closed chamber and printed its test bars in a 90 °C environment; Bambu's ABS sheet says ABS "warps easily". ABS and ASA shrink more than PLA and PETG, so **their fit values differ**: print the coupon in ABS/ASA before using them and record them under `fits_mm.by_material`.

## 6. Nylon and carbon-fibre nylon

| Property | Bambu PAHT-CF (V3.0) | Bambu PA6-CF (V3.0) | Polymaker Fiberon PA6-CF20 (dry) | Polymaker PolyMide CoPA (unfilled, dry) | Prusament PA11-CF |
|---|---|---|---|---|---|
| Tensile XY / Z | 92 / 47 MPa (0.51) | 102 / 48 MPa (0.47) | 109.3 / 54.0 MPa (0.49) | 78.0 / 45.8 MPa (0.59) | 42 MPa; interlayer adhesion 20 ± 5 MPa |
| Young's modulus XY / Z | 3860 / 2180 MPa | 4430 / 2170 MPa | 8637 / 3760 MPa | 2703 / 2209 MPa | 2.5 GPa |
| Charpy XY notched / Z | 22.8 / 13.3 | 13.4 / 15.5 | 11.0 / 7.5 (Z unnotched) | 6.9 / not given | 12 notched |
| HDT 0.45 / 1.8 MPa | 194 / 170 °C | 186 / 164 °C | 215 / 173 °C | 111 / **70** °C | 192 / 152 °C |
| Water absorption | 0.88 % (25 °C, 55 % RH) | **2.35 %** (25 °C, 55 % RH) | 3.3 % equilibrium | 2.82 % (70 % RH) | 0.50 % in 7 days |

**Wet nylon:** Polymaker's own wet values show what moisture does. Fiberon PA6-CF20 after 48 h in 60 °C water (5.3 % moisture): tensile XY 54.7 MPa and Z 25.5 MPa, about half the dry values, and modulus down to about 29 %. PolyMide CoPA wet: XY 34.3 MPa and **Z 13.7 MPa**, below dry PLA (the sheet does not say how it was wetted). Bambu markets PAHT-CF as keeping its properties when wet and says PA6-CF loses strength and stiffness after absorbing water.

**On a robot:** carbon-fibre nylon is the strongest and stiffest choice **along the layers** and holds its shape near heat (HDT at 1.8 MPa 152-173 °C). Across the layers it gives up about half (Z/XY 0.47-0.51), and in Z it is only about 1.2-1.7 times PLA's Z strength on these sheets, so it does not rescue a part oriented badly. It needs a hardened nozzle (Prusament PA11-CF sheet: "necessary"; Polymaker gives a brass nozzle life of about 9 h for PA6-CF20), dry storage under 20 % RH (Bambu, Polymaker), and drying before printing. Unfilled CoPA's "180 °C" headline is its Vicat softening point; its HDT under 1.8 MPa is 70 °C, the same as PETG.

## 7. PC and PC blends

| Property | Bambu PC (V2.0) | Prusament PC Blend | Prusament PC Blend CF |
|---|---|---|---|
| Tensile XY / Z | 62 / 56 MPa (0.90) | 63 MPa; interlayer 21 ± 2 MPa | 64 MPa; interlayer 23 ± 2 MPa |
| Modulus | 2110 MPa | 1.9 GPa | 2.6 GPa |
| Charpy notched XY | 7.5 kJ/m² | 12 kJ/m² | 12 kJ/m² |
| HDT 0.45 / 1.8 MPa | 112 / 117 °C (as printed; likely swapped on the sheet) | 113 / 93 °C | 114 / 106 °C |

PC suits teams with an enclosed printer that need heat resistance and strength together. Bambu gives a chamber temperature of 45-60 °C for it, and Prusa's PC-CF sheet says part cooling "decreases significantly interlayer adhesion".

## 8. Drying and enclosure

Wet filament prints weaker, strings, and its dimensions wander, so coupon results from a wet spool don't carry over to a dry one.

| Material | Drying (maker) | Enclosure / chamber |
|---|---|---|
| PLA | 45 °C 6 h (Prusa); 50 °C 8 h (Bambu V3.0); 55 °C 6 h (Polymaker) | Not needed (Polymaker); chamber 25-45 °C (Bambu) |
| PETG | 55 °C 6 h (Prusa); 65 °C 8 h (Bambu); 65 °C 6 h (Polymaker) | Not needed (Polymaker); chamber 35-50 °C (Bambu) |
| ABS | 80 °C 8 h (Bambu); 70 °C 6 h (Polymaker) | Needed (Polymaker); chamber 45-60 °C (Bambu) |
| ASA | 80 °C 4 h (Prusa); 80 °C 8 h (Bambu); 70 °C 7 h (Polymaker) | Needed (Polymaker); chamber 45-60 °C (Bambu) |
| PA-CF | 80 °C 8-12 h (Bambu); 100 °C 10 h (Polymaker PA6-CF20); 90 °C 6 h (Prusa PA11-CF) | Chamber 45-60 °C (Bambu); store < 20 % RH |
| CoPA | 100 °C 8 h (Polymaker) | Needed (Polymaker); store < 20 % RH |

TPU drying is in `tpu.md`.

## 9. Sources

All read in December 2026 from the maker's own PDF.

| Key | Sheet | URL |
|---|---|---|
| Bambu PLA Basic | TDS V3.0 | https://store.bblcdn.com/s1/default/58b85d0f3db94878854a28fdb8a0006e/Bambu_PLA_Basic_Technical_Data_Sheet.pdf |
| Bambu PETG Basic | TDS V3.0 | https://store.bblcdn.com/s7/default/696ec1d873084d049c735f3defc4610c/Bambu_PETG_Basic_Technical_Data_Sheet.pdf |
| Bambu PETG HF | TDS V1.0 | https://store.bblcdn.com/3a230e260a3a47c2b0db0156e07eef91.pdf |
| Bambu ABS | TDS V3.0 | https://store.bblcdn.com/s7/default/23b4cf2b83d5470bb96d19970b5f3ae8/Bambu_ABS_Technical_Data_Sheet_V3.pdf |
| Bambu ASA | TDS V3.0 | https://store.bblcdn.com/ad7b08230c164e72856cffbe06bb7dc9.pdf |
| Bambu PAHT-CF | TDS V3.0 | https://store.bblcdn.com/7166b20bc68f4c87b32c972b856eeb4b.pdf |
| Bambu PA6-CF | TDS V3.0 | https://store.bblcdn.com/b2abc59ac250492b979a52f1ce3e61b3.pdf |
| Bambu PC | TDS V2.0 | https://store.bblcdn.com/a52afdccddfd448583d119587122c8c5.pdf |
| Prusament PLA | TDS v1.1 | https://www.prusa3d.com/file/808277/prusament-pla-technical-data-sheet.pdf |
| Prusament PETG | TDS v1.1 | https://prusament.com/wp-content/uploads/2022/10/PETG_Prusament_TDS_2021_10_EN.pdf |
| Prusament ASA | TDS v1.1 (2024) | https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2024/05/bc8551ef-tds_prusament-asa_2024_en.pdf |
| Prusament PC Blend | TDS v1.1 | https://www.prusa3d.com/file/690443/technical-data-sheet-prusament_pcblend.pdf |
| Prusament PC Blend CF | TDS v2.0 | https://prusament.com/wp-content/uploads/2023/04/TDS_Prusament-PCCF_2023_EN.pdf |
| Prusament PA11 CF | TDS v1.0 | https://prusament.com/wp-content/uploads/2022/08/TDS_PA11CFB.pdf |
| Prusa drying | Knowledge Base, "Drying filament" | https://help.prusa3d.com/article/drying-filament_332086 |
| Polymaker PolyLite PLA | TDS V5.4 | https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PLA_TDS_EN_V5.4.pdf |
| Polymaker PolyLite PETG | TDS V5.4 | https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PETG_TDS_EN_V5.4.pdf |
| Polymaker PolyLite ABS | TDS V5.4/5.5 | https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_ABS_TDS_EN_V5.4.pdf |
| Polymaker ASA | TDS V5.4/6.0 | https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_ASA_TDS_EN_V5.4.pdf |
| Polymaker Fiberon PA6-CF20 | TDS V1.1 | https://cdn.shopify.com/s/files/1/0548/7299/7945/files/TDS_FIBERON_PA6-CF20_V1.1_EN.pdf |
| Polymaker PolyMide CoPA | TDS V5.5 (2026-01-06) | https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyMide-CoPA_V5.5_2026-01-06_EN.pdf |

## 10. Gaps

- Values that look like errors on the sheets themselves: Bambu PAHT-CF density 1.06 g/cm³ (other CF nylons 1.09-1.17); Bambu PC HDT higher at 1.8 MPa than at 0.45 MPa; Polymaker PolyLite PLA density 1.17 g/cm³ where Bambu and Prusa give 1.24.
- No maker gives creep data on its TDS. The creep comparison in `orientation-and-loads.md` is from a published independent test.
- Prusament has no ISO Z tensile value and no ABS. Polymaker gives no Z impact for PLA, PETG or ABS.
- eSun, Overture, Sunlu, Elegoo and other budget brands were not checked; their sheets may differ widely from these. Record the exact brand and grade with the team's coupon results.
- None of these numbers has been tested by a team using this skill. They are datasheet values for comparison.
