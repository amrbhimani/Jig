# Builder report: Transfer paddle rotor (brief v3, loop 1)

- Status: pass (part stage 9/9: R1-R9). One counted check call used (engine loop 7). Token budget: 236547 of 250000 used.
- Change: parts/paddle-rotor.yaml param tip_radius 27 -> 32 (the brief v3 edit); nothing else changed.
- Part file: <run>/team/jig/briefs/paddle-rotor/parts/paddle-rotor.yaml. Volume 27998 mm3, bbox [-32, -10, 0, 32, 10, 72] (64 x 20 x 72 mm), 1 body, 16 faces, mass 34.2 g at 1.22 g/cm3.
- Measured before check: min wall 3.0 mm, bed section 388.9 mm2, all 10 R2 points as required; tip_radius=27 rebuilds to x +-27 (R9).
- Keep-outs R10-R14 and R16 not run here (later stage). By hand at a 32.04 mm sweep about shaft A (y -60, z 70): nearest R16 corner 34.9 mm, nearest R14 corner 36.4 mm, deck box 13 mm above the sweep top (z 102); all clear.
- Assumptions unchanged from v1: hex has a corner on +x (engine default); added param paddle_root = 7 mm (paddle start, inside the hub wall).
