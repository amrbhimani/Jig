# Printed TPU timing belts and pulleys

The rules behind `ring_belt.py` and `timing_pulley.py`. General print rules (orientation, walls,
tolerances, materials) are in the **ftc-print** skill; this file covers only belts, because each rule
here comes from a belt that failed.

## Shape

- **Model the belt as a round ring,** its relaxed free shape, never the racetrack it makes when
  installed. A belt modelled installed, stretched between two pulley centres, cannot be printed as a
  working belt; that cost a team a print attempt. It happened because the shape was switched to fit two
  belts on one plate, and the switch was never mentioned.
- **Two files:** `<name> - PRINT` (the ring, the one you export) and `<name> - as installed - reference only`
  (the racetrack, for clearance checks in the assembly). Never export the reference. Keep the reference
  in step with the print file; a stale reference with old fin lengths gives wrong clearances.
- **Print on edge,** width vertical, so bending round a pulley never peels layers apart.
- **Layout:** teeth inside, backing about 1.6 mm, fins or cleats outside.
- **Fin height is not shrunk.** The stretch allowance lengthens the belt along its loop; the fins keep
  their height. A hand-scaled ring came out with fins 2% short (51.9 instead of 53.0 mm).

## Length and tension

- **Print it 0.5% short** (pitch length = teeth × pitch ÷ 1.005) on fixed centres. Never more than 1%
  without a strip test. Belts printed 2% short were so tight the motor would not turn: a toothed belt
  drives through its teeth and needs only enough tension not to skip a tooth. Heavy pre-stretch is for
  smooth belts.
- **Tooth count from measured centres.** Measure the exact centre distance in CAD and compute the
  count; guessed counts were off by one on both belts of one design.
- **Tension before quoting it:** tension = stretch × stiffness × effective area. The area includes the
  teeth and fin roots, not only the backing (about 30 mm² for a 12 mm belt with fins, against 19 mm² of
  plain backing). Filaments sold as "TPU" differ more than a hundredfold in stiffness: 95A grades are
  about 9-34 MPa, Bambu "TPU for AMS" (Shore 68D) about 1190 MPa (makers' data sheets, collected in
  **ftc-print** `references/tpu.md`). Work the tension out at the softest and stiffest modulus the spool
  could be, and compare the drag with the motor's torque at the shaft. At 0.5% stretch and 30 mm² that
  is about 1.4-5 N for 95A grades but about 180 N for TPU for AMS, so read the spool label first. An
  earlier upper bound of 200 MPa for "hard TPU" was far too low.
- **Strip test, before a long TPU print:** print a 1.6 × 12 × 140 mm strip from the same spool, mark
  100 mm, hang 1 kg, measure the stretch in mm. Belt stretch % = 0.3 × that number, capped at 1%.
- **Deflection test, before powering the motor:** push the middle of a belt run with about 200 g. It
  should move 5-10 mm. Under 3 mm is too tight: don't run the motor.
- **Spin test:** with the belt off, each free (round-bore) pulley must spin by hand. A pulley pinched
  between spacer rings (19.8 + 2 + 2 mm in a 24.0 mm gap leaves 0.2 mm) can drag like an over-tight belt.
- **Prefer adjustable centres** (a slot or idler) when tension depends on a material property you have
  not measured.

## Pulleys

- **Key one pulley per belt.** A toothed belt between two driven (hex) shafts over-constrains them; make
  one hex and the other round-bore, free.
- **Groove clearance from the start.** Grooves modelled at exactly the belt tooth radius had to be
  widened by 0.2 mm after the build.
- **Width:** belt width at most the gap between bearings minus the flanges and spacers. An 18 mm belt
  in a 24 mm gap was too wide; 12 mm on a 19.8 mm pulley with 2 mm spacer rings fitted.
- **Axis vertical, 45° flanges,** so it prints with no supports and torque shears in the layer plane.

## Fins and cleats

- **Nothing rotating may touch a fixed surface.** A first plan had fins brushing a back plate and deck
  by 1-2 cm, the very friction the redesign was meant to remove. Run `belt_clearance` on every finned
  belt, hidden parts included, before proposing it.
- **Check the return run** as well as the working run. Cleats on a return run sat 1.1 mm from a frame
  channel, found only after building; shortened from 35.5 to 31.5 mm they cleared by 5.1 mm.
- **Size fins against the game piece and the channel.** Fins too short didn't reach the piece; too
  many fins carried a piece on their tips and pinched it on the roof. Fewer cleats, one piece per
  pocket.
- **Root fillets stiffen the backing** at each fin. Wrap the belt round the smallest pulley in CAD or
  by hand and check it seats without riding up.

## Material and printing

- **Plain TPU 95A** (or another soft grade). Belts need a soft, stretchy grade to bend round a small
  pulley and go on over the flanges; rigid plastics won't. Hard grades such as Bambu "TPU for AMS"
  (Shore 68D, about 130 times stiffer than Bambu TPU 95A and only 31% elongation across the layers,
  per ftc-print `references/tpu.md`) are wrong for belts. Check the spool's product name and Shore hardness.
- Feed soft TPU from an external spool rather than an automatic material system, dry it first, print slowly.
- **Before fitting:** wrap a new belt round the smallest pulley by hand.
- **Plates:** a 59-tooth HTD 5 mm ring with 53 mm fins is about 200 mm across; a 72-tooth ring with
  31.5 mm cleats about 180 mm. Each usually needs its own plate. A second plate costs a plate swap, not
  hours: print time comes from volume, height and speed.
