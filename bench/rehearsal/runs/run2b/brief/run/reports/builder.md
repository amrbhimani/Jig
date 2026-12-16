# Builder report: finger-rotor-a (loop 3)

- Status: pass. Part stage 10/10 (R1 to R10), 0 fail, 0 unknown. Engine run loop 5; failure loops so far R1: 1, R2: 1, R4: 1.
- Fix: Finger 1 extrude distance was `(finger_thick) + -1.5` (4.5 mm, top at z 4.5); set to `finger_thick` (6 mm, brief param). Finger 1 top now at z 6 (measured: -30,25,5.9 inside; -30,25,6.1 outside).
- Part file: <scratch>/rehearsal/run2/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml
- Engine: 1 body, volume 16426.3 mm3, bbox [-36, -43.9, 0, 36, 43.9, 15] (72 x 87.8 x 15), 20 faces, mass 20.04 g at 1.22 g/cm3.
- Requirements not met: none.
- Assumptions the brief left open (unchanged): hex flats facing +-Z; material written "TPU" to match R5; no edge breaks or fillets.
