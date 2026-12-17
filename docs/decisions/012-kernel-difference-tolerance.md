# 012: A translated part's volume within 0.1 % is a kernel difference, not a mismatch

Date: 2026-12-16. Files: `engine/src/jig/snapshot/verify.py`,
`engine/tests/snapshot/test_verify_kernel.py`. Spec: 6.1 ("Check the import"), 12 G8.

## Question

`jig snapshot verify` compares each stored part with the numbers the source CAD reported, and
calls a volume more than 0.01 % off a mismatch. That figure comes from G8, which is about Jig's
own exports, where one kernel (OCC) made the geometry on both sides. Should a part that came from
another kernel (Fusion, through STEP) be held to the same figure?

## Finding

On the first real robot import, after the fixes for real causes, 46 of 365 parts still differed
from Fusion's volume. Their median difference was 0.03 %. Fusion's own four accuracy levels
spread about as much on a single part: one tyre measured 2597.69, 2596.90 and 2596.95 mm³ at
different levels. Two kernels integrate the same solid differently by about this amount, so
these parts are not wrong. Only 5 of the 46 were above 0.1 %: three copies of a 1.5 mm³ patch,
a 20-tooth gear at 0.12 % and a tapping screw at 0.6 %. None of the real robot's numbers or names
are in this repository.

## Choice

- For a snapshot whose `source_application` is not Jig's own (anything but `jig.testrobot`), a
  volume more than 0.01 % but at most 0.1 % off is listed under `kernel_difference` with both
  volumes and the relative difference. It is not a mismatch, and `ok` stays true if nothing else
  failed.
- Above 0.1 % it stays a mismatch.
- Only the volume check moves. A box, face count, centre of mass or body count that is off stays
  a mismatch on the same part. A part whose stored solid fails OCC's validity check stays a
  mismatch with every failing check ("the translation broke it"), even inside the band.
- Mesh-only parts keep their own tolerance, sized by the mesh deviation, as before.
- Jig's own geometry keeps the 0.01 % of G8. So does `jig fusion-compare`, which checks Jig's
  own exports.

## Consequences

- On the real robot this turns 41 of the 46 volume-only disagreements into notes. The five above
  0.1 % stay mismatches for a person to look at.
- The result has two new keys, `kernel_difference` and `translated`, and
  `tolerances.kernel_volume_rel_ratio` (null for Jig's own geometry). Nothing that reads the old
  keys changes.
- The four channel parts whose centre of mass is 0.03 to 0.08 mm off are not covered by this
  decision. They remain mismatches until a similar finding is made for centre of mass.
- The band is a constant (`KERNEL_VOLUME_REL_TOL`) and a keyword argument of `verify()`. It has
  no command-line flag: a team should not loosen it per run.
