# Fusion export suite (G8), 2026-12-20

24 parts: 8 examples, 10 format-trial references, 5 brief parts, and the Fusion export case
`fusion-cases/yz-polygons-off-centre`. Each part goes through four steps in Autodesk Fusion
(2707.1.23, sandbox):

1. **Export.** The script writer's script makes the part, checking it after every feature, then saves it.
2. **Parameter change.** One parameter is changed in the saved part, checked against a native rebuild, then restored.
3. **Re-import.** The saved part is opened, imported read-only and closed.
4. **Score.** `jig fusion-suite-score`. A part passes when every feature, the final body, the parameter change and the re-imported STEP all match the native build: volume within 0.01 %, box within 0.001 mm, same face count.

`score.json` is the full score. The commits it was scored at: 34e4e5c (two-sided through-all
extents) and 36d72b1 (part documents re-import). format-trial/10-two-tab-clamp was rescored offline
after pipeline 72ff42b (a symmetric extrude or cut is one solid), from the same saved Fusion results:
its Fusion script did not change, only its native face count (15 to 14). The table's times are
seconds: inside Fusion, then the whole MCP call.

**23 of 24 pass. The other is the expected STEP fallback.**

| Part | Status | Export: final volume diff | Faces (native/Fusion) | Parameter change | Change matches | Re-import | Export s (in Fusion) | Params s | Export call s | Re-import calls s |
|---|---|---|---|---|---|---|---|---|---|---|
| examples/coverage-block | pass | 7.3e-15 | 63/63 | block_l = 66.0 | yes | yes | 14.5 | 13.3 | 45.2 | 54.4 |
| examples/electronics-cup | pass | 4.0e-16 | 23/23 | box_l = 33.0 | yes | yes | 13.6 | 16.6 | 17.8 | 55.4 |
| examples/fence-wall | pass | 7.5e-16 | 18/18 | height = 101.2 | yes | yes | 15.3 | 14.5 | 19.4 | 45.5 |
| examples/loft-fallback | fallback (Neck) | 2.7e-11 | 12/12 | base_w = 22.0 | no | yes | 14.4 | 15.8 | 17.9 | 53.5 |
| examples/motor-bracket | pass | 4.1e-15 | 41/41 | plate_w = 61.6 | yes | yes | 15.5 | 20.5 | 19.3 | 46.6 |
| examples/motor-plate | pass | 3.3e-15 | 27/27 | plate_w = 52.8 | yes | yes | 14.9 | 22.6 | 18.6 | 43.3 |
| examples/pulley-blank | pass | 7.4e-14 | 88/88 | teeth = 17 | yes | yes | 14.1 | 20.4 | 18.4 | 46.6 |
| examples/spacer | pass | 3.6e-14 | 7/7 | od = 11.0 | yes | yes | 17.2 | 17.1 | 21.2 | 28.6 |
| format-trial/01-motor-plate | pass | 3.3e-15 | 27/27 | plate_w = 52.8 | yes | yes | 15.0 | 17.4 | 18.8 | 52.2 |
| format-trial/02-pulley-blank | pass | 6.2e-14 | 25/25 | track_d = 26.4 | yes | yes | 18.8 | 20.4 | 22.8 | 50.7 |
| format-trial/03-spacer | pass | 3.6e-14 | 7/7 | od = 11.0 | yes | yes | 21.6 | 22.9 | 25.5 | 52.2 |
| format-trial/04-motor-bracket | pass | 4.1e-15 | 41/41 | plate_w = 61.6 | yes | yes | 23.0 | 26.8 | 27.0 | 50.0 |
| format-trial/05-fence-wall | pass | 2.7e-16 | 15/15 | (no parameters) | n/a | yes | 18.4 |  | 22.6 | 50.1 |
| format-trial/06-standoff-block | pass | 1.1e-15 | 17/17 | (no parameters) | n/a | yes | 37.6 |  | 58.0 | 54.8 |
| format-trial/07-electronics-cup | pass | 3.9e-16 | 23/23 | (no parameters) | n/a | yes | 35.5 |  | 50.2 | 54.4 |
| format-trial/08-servo-horn-adapter | pass | 4.5e-14 | 12/12 | (no parameters) | n/a | yes | 35.9 |  | 53.8 | 59.1 |
| format-trial/09-belt-guard | pass | 5.7e-16 | 14/14 | (no parameters) | n/a | yes | 36.6 |  | 50.4 | 53.2 |
| format-trial/10-two-tab-clamp | pass | 4.6e-16 | 14/14 | (no parameters) | n/a | yes | 30.1 |  | 48.2 | 55.1 |
| briefs/rail-sensor-mount/rail-cover-strip | pass | 1.2e-16 | 8/8 | strip_len = 280.5 | yes | yes | 39.9 | 38.3 | 52.8 | 53.4 |
| briefs/rail-sensor-mount/sensor-bracket | pass | 8.3e-16 | 20/20 | base_t = 4.4 | yes | yes | 36.3 | 42.6 | 56.3 | 52.2 |
| briefs/rail-sensor-mount/sensor-plate | pass | 2.0e-15 | 8/8 | plate_t = 3.3 | yes | yes | 42.4 | 42.6 | 55.9 | 44.3 |
| briefs/transfer-fin/drive-hub | pass | 4.9e-14 | 9/9 | hub_d = 26.4 | yes | yes | 41.4 | 44.5 | 56.5 | 49.2 |
| briefs/transfer-fin/fin | pass | 3.5e-16 | 6/6 | fin_len = 40.15 | yes | yes | 40.4 | 42.1 | 51.7 | 56.7 |
| fusion-cases/yz-polygons-off-centre | pass | 4.7e-16 | 19/19 | bar_len = 66.0 | yes | yes | 43.6 | 46.7 | 60.5 | 59.5 |


## Notes

- **examples/loft-fallback.** This is a STEP fallback by design: Fusion's loft is outside the supported set, so the native "Neck" is imported. The export and re-import match. The parameter change cannot drive a STEP body, so it does not match.
- **format-trial/10-two-tab-clamp.** It failed at first on the face count: native 15, Fusion 14, volume identical.
  - The "Saddle" cut is a circle on XZ cut symmetric through all. The native builder made a symmetric extrude as two halves, and `clean()` left the saddle's cylinder as two faces split at the mid plane. Fusion makes one face, the true topology.
  - Fixed in the native builder (pipeline 72ff42b): a symmetric extrude or cut is one solid. Native is now 14 faces and the part passes, rescored from the saved Fusion results. No other suite part's expectations moved, apart from rounding at 1e-14.
- **The finger rotor A fault (run2e).** The hex bore came out half cut because the retired `setAllExtent(Symmetric)` made a one-sided through-all from the mid plane. Re-exported with the fix, every feature matches (16,714.30 mm³, 20 faces). The `fusion-cases` part pins this case down.
- **Before 36d72b1, every re-import was empty.** A single-part document keeps its bodies in the root component, which the importer reported and skipped, and the score skipped a re-import with no STEP. Both are fixed. Scored the old way, all 23 single-part documents fail.
- **Call times.** The coverage-block export call time includes the runner's own write time. Opening a saved document takes 40–55 s, most of each re-import call.
