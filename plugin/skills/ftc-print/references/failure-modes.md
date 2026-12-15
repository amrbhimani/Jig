# How printed parts fail on robots, and how to design it out

Use this file two ways: as a checklist before calling a design done, and to diagnose a part that failed. Each row names the cause, the design fix, and where the evidence is. Rows marked **team lesson** come from one FTC team's printed parts and are recorded as that team reported them; rows marked **reasoning** have no published test behind them.

## Diagnosing a failed part

Look at the break or the damage first:

| What you see | Most likely cause | Read |
|---|---|---|
| Clean break along a layer line, flat fracture face | Load across the layers | row 1 |
| Part fits on one printer but not another, or not after a filament change | Fit values from another printer or material | row 7 |
| Screw spins and won't tighten; threads full of plastic dust | Stripped plastic thread | row 3 |
| Joint that was tight is loose after days or weeks | Creep under preload, or crushing under the head | rows 4, 5 |
| Part bent or sagged after a trip or near a motor | Heat | row 6 |
| Crack starting at a sharp inside corner or a hole | Stress concentration, impact | row 2 |
| Insert pulled out with a plug of plastic, or spins | Thin wall or low infill round the insert, or the hole too big | row 9 |
| Hex bore rounded out, wheel or arm slips on the shaft | Bore too loose, too little wall, or plastic deforming under torque | row 10 |
| A part rubs, drags or slows a mechanism | Too little moving clearance | row 13 |

## Failure modes

| # | Failure | Why it happens | Design it out | Evidence |
|---|---|---|---|---|
| 1 | **Layer split** | Layers are welds; in hobby tests a load across them held about 30-67 % of the same load along them | Trace the load path and orient so the biggest loads run along the layers; split the part if no orientation works; more walls, hotter nozzle, layers no thicker than half the nozzle | `orientation-and-loads.md` sections 1-3 (CNC Kitchen tests) |
| 2 | **Crack from a sharp corner or hole**, often after a hit | Stress concentrates at sharp inside corners; impact strength across layers is low (Bambu ASA 4.9 kJ/m² across against 41.0 along) | Fillet inside corners and the roots of tabs, bosses and arms; keep holes away from edges; PETG or ASA/ABS rather than PLA for parts that get hit, oriented with the hit along the layers | `orientation-and-loads.md` section 6; `materials.md` |
| 3 | **Stripped plastic thread** | Screws into plastic strip at about 1 N·m (M3, CNC Kitchen) while an M3 at 1 N·m already gives more than 1500 N preload | Heat-set inserts for anything opened more than a few times; through-bolts with nuts for high loads | `inserts.md` section 2 |
| 4 | **Joint loosens over time** | Plastic creeps under the bolt's clamp force; unannealed PA6-CF needed retightening almost daily in a week-long test | Clamp printed parts against metal; washers; keep the clamped plastic short; recheck torque on printed joints between events; anneal CF nylon if the maker recommends it | `orientation-and-loads.md` sections 4-5 |
| 5 | **Plastic crushed under a screw head** | Preload over a small washer exceeds the plastic's strength (about 49 MPa for M3 at 1 N·m, derived) | Washer or flanged screw always; larger washer or a metal plate on soft or thin parts; moderate torque | `orientation-and-loads.md` section 5 (derived; no published crush test) |
| 6 | **Sag or bend from heat** | PLA's heat deflection is 54-60 °C; a sunlit car dashboard reached about 69 °C in a published study; motors and regulators run warm | PETG, ASA/ABS or CF nylon for load-bearing parts that travel or sit near heat; never PLA for preloaded parts | `materials.md`; `orientation-and-loads.md` section 4 |
| 7 | **Part doesn't fit** | Printed holes come out smaller than modelled, by an amount that depends on the printer, material, slicer settings and hole direction | The calibration loop in SKILL.md; vendor size and allowance as separate parameters; separate values for horizontal holes and other materials | `fits.md`; SKILL.md |
| 8 | **First layer too wide (elephant's foot)**, so the bottom of a bore or slot is tight | The first layer squashes out against the hot bed | 45° chamfer on bed-side edges and the bed end of bores; slicer elephant's-foot compensation | `orientation-and-loads.md` section 6; `fits.md` |
| 9 | **Insert pulls out or spins** | Wall or infill round the insert too thin, hole too big, or a cheap insert made for moulding | Maker's hole size checked on the coupon; a solid boss at least 2.4 mm round the hole; about 4 walls (M3) or 5 (M4); a quality insert | `inserts.md` sections 2-4 |
| 10 | **Hex bore rounds out, wheel or arm slips** | FRCDesign.org warns that printed hex bores can turn round under torque. A loose bore lets the shaft's corners rock and dig in (reasoning) | Drive fit from the coupon (`fits_mm.rex8_hex_drive_af`); solid material round the bore (local 100 % infill); for high torque, a metal hub or hex insert (goBILDA, REV) with the printed part bolted to it | [FRCDesign.org](https://frcdesign-org.pages.dev/design-handbook/structure/design-for-3d-printing); no test with numbers found |
| 11 | **Warped or curled part** (ABS, ASA, nylon) | Shrinkage as the part cools; Bambu's ABS sheet says ABS "warps easily"; Polymaker says ABS and ASA need a closed chamber | Enclosed printer; brim; avoid large flat areas in these materials; recheck fits, which differ from PLA and PETG | `materials.md` sections 5, 8 |
| 12 | **Weak, stringy or rough print from wet filament** | Wet filament prints weaker and its size wanders; CNC Kitchen suspects moisture for the strength drop at high nozzle temperatures; wet nylon loses about half its strength | Dry filament to the maker's settings before structural prints and before printing the coupon; store nylon under 20 % RH | `materials.md` sections 6, 8 |
| 13 | **Moving part rubs or hits** | Clearance checked at one pose only, or only on the working side of a belt | At least 3 mm, 5 mm preferred, from moving parts to structure, checked over the whole travel and on both runs of a belt. **Team lesson:** cleats on a belt's return run sat 1.1 mm from a frame channel, found only after building | team lesson; ftc-cad clearance helpers |
| 14 | **Belt too tight, motor stalls** | **Team lesson:** printed TPU belts made 2 % shorter than their path were so tight the motor would not turn | Print toothed belts 0.5 % short, never more than 1 % without a strip test; check deflection before powering | `tpu.md` |
| 15 | **Printed teeth don't mesh** | **Team lesson:** pulley grooves modelled at exactly the belt tooth radius had to be widened by 0.2 mm | Every printed mating feature gets clearance from the start (`fits_mm.groove_extra_r`) | `tpu.md` |
| 16 | **Flexible part printed in the wrong shape** | **Team lesson:** a belt modelled stretched between its pulleys, as installed, could not be printed as a working belt | Model flexible parts in their relaxed shape; keep the installed shape in a separate reference-only model | SKILL.md rule 9; `tpu.md` |
| 17 | **Annealed part no longer fits** | PLA annealed at 100 °C shrank up to 10 % in X and Y and grew in Z (CNC Kitchen) | Don't anneal parts that must fit, or design and calibrate for the annealed size | `orientation-and-loads.md` section 3 |
| 18 | **Part breaks in a long-held load** (spring arm, clip, tensioner) | Creep: PLA crept most in a published 3-hour test; at 60 °C most printed plastics failed quickly | Metal springs or elastic bands for constant force; PETG, PC or CF nylon over PLA; keep stress low | `orientation-and-loads.md` section 4 |

## Before a competition

- Print at least one spare set of the printed parts (gm0's advice, [3D printing page](https://gm0.org/en/latest/docs/custom-manufacturing/3d-printing.html)), in the same orientation, material and settings, and label them.
- Recheck the tightness of bolts through printed parts before each event.
- Keep printed parts that carry load out of hot cars where possible, or make them from PETG or better.
- Don't change material, printer or slicer settings for a part the week before an event without reprinting the coupon rows it depends on.
