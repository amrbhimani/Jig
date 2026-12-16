# 003: How far closed-form physics goes, and where finite-element analysis is needed

Status: accepted for version 1 on 2026-12-16, with one case still open (see "Status after
Milestone 2" at the end). First written 2026-12-15. Feeds spec open decision 4 ("Physics depth"), which is to be
settled from Milestone 2's planted-defect results. This record says what the version 1
closed-form module (`engine/src/jig/physics/`) covers well, what it covers only roughly, and
what needs a finite-element (FE) tool later, with the reasoning.

## What was compared

Each calculation in the module was set against three questions:

1. Is the formula exact for the idealised case, and is the idealisation close to the real part?
2. Is the limit it is compared with a sourced number for this material and failure mode?
3. Does the error from (1) and (2) stay smaller than the safety factor a team would use?

The spec's stated risk for this stage is false confidence on printed parts (spec section 14).
For printed parts the second question dominates: the geometry error of a closed-form formula is
usually 10 to 30 percent, while the strength of the same plastic varies by a factor of two or
more with print direction, settings and moisture (ftc-print `orientation-and-loads.md`
section 1, `materials.md` section 6). FE would sharpen the first number and leave the second
untouched.

## Covered well by closed form

| Case | Why closed form is enough |
|---|---|
| Motor and servo operating points, stall margin, current, ratio chains, peak power | The DC motor line and gear ratios are the model the vendors themselves publish against; the error is in the vendor ratings and battery voltage, which are inputs and stated |
| Gravity torque on arms, slide forces by virtual work, inertia of simple shapes, move time on a motor curve | Rigid-body statics and dynamics; exact for the idealisation, and the idealisation (rigid links, lumped masses) is close for FTC mechanisms. Masses come from the CAD, which the audit checks for default materials |
| Bolt tension and shear in metal bolts | Standard ISO 898-1 / EN 1993-1-8 practice for exactly this case |
| Belt tension from torque, gear tooth forces | Statics at the pitch radius |
| Printed-belt pretension (strain x E x A) | Hooke's law at 0.5 to 1 percent strain is accurate; the uncertainty is the TPU grade (a hundredfold spread), which the calculation reports as a range |
| Beam bending of slender printed or metal members (arms, levers, channels) with a simple load | Euler-Bernoulli is within a few percent when length is several times depth |
| Bearing reactions on a two-bearing shaft | Statics |
| Friction, springs, elastic bands | The physics is simple; the coefficients are measured inputs |

## Covered only roughly

| Case | What is rough | What the module does about it |
|---|---|---|
| Any printed part's strength | The limit, not the formula: across-layer strength on hobby printers is 29 to 67 percent of along-layer, infill knock-down has one source (ABS bars), no wall-count data, creep and heat are not modelled | Across layers by default, the lowest published hobby ratio per material, infill knock-down only where sourced, creep and heat as warnings that push a pass to borderline, coupon value accepted as `allowable_MPa` |
| Stress concentration at fillets, holes, notches, the root of a tab or boss | Beam theory gives the nominal stress; peaks are 1.5 to 3 times higher at sharp printed corners, and no published Kt for printed plastic was found | Stated as an assumption on every beam result; the reviewer decides whether the margin covers it |
| Printed hex and D bores under torque | No published model or test; the module uses a triangular contact-pressure estimate and a corner shear surface | Both written into the formula string; the limit is a tensile stand-in. Borderline margins go to the strongest model |
| Heat-set inserts and threads in plastic | Only CNC Kitchen's means from a few samples, M3, PLA and PETG, solid infill | Exact test lookup; anything outside the tests (M4, other plastics, partial infill) is unknown, never extrapolated |
| Belt tooth shear | Equal load sharing between teeth in mesh is not cautious | Stated; safety factor must be kept high |
| Lewis bending of printed gears | Lewis ignores root stress concentration and load sharing; no velocity factor exists for printed teeth | Static by default; Kv for cut teeth only when speed is given, said so |
| Compliant fins pushing a ball | Small-deflection theory breaks down when the tip moves more than about a tenth of the length, which real fins do | Force reported as a range over the TPU grade; a warning above that ratio |
| Bolted printed joints (preload crushing the plastic, creep relaxation) | No published crush test of printed plastic under a washer | Bearing check uses the tensile allowable as a stand-in, preload warning on insert checks |
| Shafts as their inscribed round | Cautious by up to roughly 20 percent for a hex | Accepted: a shaft that passes this check passes |

## Needs finite-element analysis later

| Case | Why closed form cannot do it |
|---|---|
| Brackets, gussets and plates with several holes, pockets and load paths (the typical printed L-bracket with a lightening pocket) | No closed-form section exists; the peak stress location is not known in advance |
| Parts loaded in several directions at once where the across-layer stress direction matters (tensile stress across the layers at an inside corner) | Needs the full stress tensor to resolve the component normal to the layers; closed form gives one nominal number |
| Stiffness of an assembly (deflection of a printed arm root clamped between plates, bending of a plate on standoffs) | Boundary conditions are neither fixed nor pinned |
| Contact-heavy parts (snap fits, press fits, hex bores with play) | Non-linear contact; but FE with a guessed friction and an unknown printed modulus may be no better than the estimate. Test coupons are the better tool here |
| Large-deflection TPU parts (fins, flaps, compliant rollers) | Geometric and material non-linearity; hyperelastic TPU data is not published by the makers, so FE would need a material test first |

Linear FE (for example CalculiX, as the spec suggests) would help the first three rows. It would
not fix the material numbers: an FE stress compared with a datasheet XY strength is as falsely
confident as a beam formula. If FE is added, it must use the same across-layer allowables and
report the stress component across the layers.

## Choice for version 1

Closed form is enough for version 1 for everything in the spec's physics stage except the
irregular-bracket case, provided:

- every result carries its assumptions and the across-layer limit (done in the module),
- borderline (within 20 percent of the required safety factor) and every warning go to the
  strongest model and the user (done: a warning turns a pass into borderline),
- the planted-defect suite of Milestone 2 includes at least one bracket whose failure is at a
  stress concentration closed form cannot see. If that defect is missed, add linear FE for
  brackets only; if it is caught by the reviewer from the stated assumption, keep closed form.

The decision to revisit is therefore measurable: count the planted physics defects caught by
the closed-form stage plus the reviewer in Milestone 2, and add FE only for the case types that
were missed.

## Status after Milestone 2 (2026-12-16)

- **Accepted:** closed form for version 1. The planted-defect suite
  (`engine/tests/pipeline/defects.py`, nine defects) passes, and its one physics defect (a hub
  relieved to a 4 mm hex, safety factor 1.09 against the brief's requirement) is caught by the
  physics stage with its number.
- **Still open:** the condition above asked for at least one planted bracket whose failure is at
  a stress concentration closed form cannot see. That defect was not written, so whether the
  reviewer catches it from the stated assumption, and therefore whether linear FE is needed for
  irregular brackets, is not yet measured. Until it is, irregular brackets stay in the
  "needs finite-element analysis later" row, and the physics stage reports them with the
  stress-concentration assumption for the reviewer.
