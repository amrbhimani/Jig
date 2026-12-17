---
name: ftc-parts
description: "Sourced dimensions of the off-the-shelf parts FTC robots are built from: goBILDA (hole pattern, U-channel, 8 mm REX and 6 mm D shafts, bearings, hubs, Yellow Jacket motors, servos, belts and pulleys), REV Robotics (15 mm extrusion, 5 mm hex, HD Hex and Core Hex motors, Smart Robot Servo, hubs, GT2), and standard parts (metric screws, nuts, clearance holes, heat-set inserts, GT2/HTD belts, #25 chain, ball bearings, hobby servos). Every number carries its vendor source. Use it whenever a design or answer depends on the size of a bought part: a printed bracket, mount, spacer, hub, pulley or adapter that bolts to, slides on or wraps round goBILDA, REV or standard hardware; checking whether something fits a channel, motor, servo or shaft; or stating a hole pattern, bore, bolt circle or screw size, even if the user doesn't say 'dimensions' or 'skill'. Not for measuring the team's own robot CAD (measure that in Fusion)."
---

# FTC part dimensions

A printed part that bolts to a goBILDA channel or slides onto a REV hex shaft only fits if the numbers it was drawn from were right. Remembered dimensions are the usual cause of a part that misses by half a millimetre, so this skill holds sourced numbers and a rule for what to do when a number is not here.

## The rule

Take every dimension of a bought part from one of these, in order:

0. **The engine's parts library**, where the Jig engine is running: `parts_lookup` (`jig parts lookup <part number>`) returns a goBILDA or REV part's published dimensions, each with its source and the reference row it came from. `part_not_in_library`, or a size the reply does not list, means unknown: go on to the steps below, never fill it from memory. `parts_check <snapshot>` compares the robot CAD's part-numbered components with the library; a `mismatch` is a question for the team (CAD or real part?), an `unknown` is not a pass.
1. **The reference files below.** Each row names its source. Quote the value as written, tolerance included.
2. **The vendor's own page, PDF or drawing,** fetched now. Then add the row to the right reference file with its link and the date, so the next design doesn't fetch it again.
3. **The vendor's STEP model, measured in Fusion.** goBILDA and REV publish STEP files for their parts. Import it into a scratch document (never into the team's robot files) and measure faces and bores with the measuring tools, not bounding boxes. Record the value with "measured from <part no.> STEP, <date>" as its source.

If none of these gives the number, say so and ask. Do not fill it from memory, even when the memory feels certain: a confident wrong bore is worse than a question.

A value marked **not found** in a reference file means exactly that: go to step 2 or 3. Rows whose source says "measured in Fusion" came from step 3. Where one of them disagrees with a vendor drawing, use the drawing for anything a fit depends on and mention the difference.

## Which file to read

| Designing against | Read |
|---|---|
| goBILDA channel, hole pattern, REX or D shaft, Yellow Jacket motor, goBILDA servo, goBILDA belt or pulley | `references/gobilda.md` |
| REV 15 mm extrusion, 5 mm hex, HD Hex or Core Hex motor, Smart Robot Servo, Control or Expansion Hub, REV GT2 | `references/rev.md` |
| Screws, nuts, washers, clearance and tap holes, heat-set inserts, belt and chain profiles, ball bearings, generic hobby servos | `references/standards.md` |

Read only the file you need. Each has a table of contents and a "Gaps" section at the end listing what is still unsourced.

## Vendor size versus printed size

The reference files give the **metal part's** nominal size. A printed part that mates with it needs a fit allowance on top: a 4 mm screw does not go through a 4.0 mm printed hole. Take the allowance from the team's printing rules and fit-coupon results, not from this skill, and keep the two separate in the model:

- one user parameter for the vendor dimension, commented with its source row (`REX_AF = 8 mm  // gobilda.md, 8mm REX shaft, across flats`)
- one for the fit allowance, commented with where it came from (`HexClear = 0.2 mm  // fit coupon, PETG, 2026-11-20`)
- the modelled feature as their sum

Then a later coupon result changes one parameter and the vendor number stays true.

## The team's robot is its own source

These files tell you how big a part is, not where it sits on the robot. Positions, shaft centres, spacings between real parts and anything the team built or modified come from measuring the robot CAD. If the robot CAD and a vendor number disagree (a channel modelled 1 mm short, a pattern offset), trust the measurement for position, use the vendor number for feature size, and tell the user about the difference.

## When you state a dimension

Say where it came from in the same sentence, briefly: "the bearing's flange is <value> mm across (goBILDA product page for <part no.>)". The user should be able to check any number without asking. If you used step 3, say it was measured from the STEP.

## Keeping the files right

- When you add or correct a row, keep the table format: Item | Value | Part no. | Source.
- If a new source disagrees with a row, keep both rows and say which you used and why. Don't silently overwrite.
- Vendors revise parts. If a source page now shows a different value, update the row, note the old value and the date in the row, and tell the user, because existing printed parts may have been drawn from the old number.
