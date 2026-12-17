# jig.parts: the parts library (spec 6.1)

The parts library holds published dimensions of goBILDA and REV parts, looked up by part number. It also checks a snapshot's bought parts against them.

## Data

The data is in `engine/src/jig/parts/data/library.json`. `scripts/build_parts_library.py` writes the file, and CI checks the two still agree. It holds 129 part numbers and 13 families, drawn from 54 sources.

- **Where every value comes from.** Every value is copied from one row of the `ftc-parts` skill's reference files (`plugin/skills/ftc-parts/references/gobilda.md` and `rev.md`). Each source records the vendor page or drawing (title and URL) and the reference file and section the value was read from.
- **Nothing is guessed.** A dimension with no source is left out. Values the skill flags as conflicting are left out, or kept with a note and not compared. Examples:
  - the 1611 bearing's mass;
  - the HD Hex Motor's diameter (38.8 mm on the drawing, 37 mm in the docs);
  - the long Through Bore Bearing's length.
- **Derived values.** Eight values add two sourced values, and their note says so:
  - a Yellow Jacket motor's overall length is its body length plus the 23.5 mm shaft;
  - a socket screw's overall length is its 4 mm head plus its length under the head;
  - the goBILDA servo's height is its case plus its spline.
- **Families.** A family (for example `1120-NNNN-LLLL`) holds the sizes all its members share. A part number that matches a family but is not itself named in a source gets only the family's sizes, and `listed` is false. The check then reports it as an unknown, even if every family size matches.
- **Listed part numbers.** Only part numbers the references name are listed: written out, given as a range ("88 (-1772)"), joined with slashes ("1601-0014-0004/0005"), or covered by an SKU rule the reference states (`1120-00NN-LLLL` with the bundle's lengths, `1501-0006-LLL0` with the standoff list).
- **Tests that enforce this.** One test checks that every listed part number and every non-derived number appears in the reference text. Another checks that every value names a known source.
- **Not in the library:** the standard parts in `standards.md` (metric screws, bearings, belts), which have no vendor part number, and anything the references leave out. The test robot's 96 mm wheel is one example.

## API

```python
from jig.parts import lookup, lookup_dict, check_component, check_snapshot, audit_findings
lookup("1120-0015-0384 U-Channel v3:2")     # Entry (or None); also takes a component name
lookup_dict("REV-41-1300")                  # JSON with source title, URL and reference row per dim
check_snapshot(snap, holes=False, tol=None) # {"counts", "tolerance", "results", "time_s"}
audit_findings(snap)                        # (findings, unknowns, checked) in jig.audit.report's shapes
```

CLI commands:

- `jig parts lookup PART_NUMBER`
- `jig parts check SNAPSHOT [--holes] [--tolerance-mm 0.5] [--mass-tolerance 0.15] [--all]`

Errors are `no_part_number` and `part_not_in_library`.

## What the check compares

| Check | How | Tolerance |
|---|---|---|
| Overall size | The entry's envelope dims (length, width, a diameter counted on two axes …) are paired with the component's part-frame bounding box, using the pairing with the smallest worst difference. The box is the source CAD's own (`Component.source`), or the coarse mesh's if the source gave none. | 0.5 mm (REV's general drawing tolerance for whole millimetres) |
| Mass, where published | The source CAD's mass, else body volume × density | 15 % |
| Bore count and pitch (`--holes`, goBILDA channels) | The exact shape's 14 mm bores, grouped by axis, then counted and spaced along the longest axis | count exact; pitch 0.3 mm |

Each component gets one status:

- `mismatch`: at least one comparison is out of tolerance.
- `pass`: every comparison is within tolerance and nothing is unknown.
- `unknown`: anything else. A part number not in the library, one listed only by family, or one with nothing to compare is never a pass.

Components with no part number are counted (`no_part_number`) and not checked.

In `audit_findings`, the check name is `parts`. A size or bore mismatch is a `warning`; a mismatch on mass alone is a `note`. Confidence is `measured`. Unknowns get kind `part_not_checked`.

## Results on the test robot (2026-12-16)

The clean test robot (revision 2) gives 9 pass, 8 unknown and 1 mismatch, with 17 components that have no part number.

- **Pass:** both 1120 rails, both Yellow Jacket motors (the 19.2:1 one also matches the published 437 g within 1 %), the Core Hex motor, the 14 mm REX flanged bearing, the 48 mm REX shaft and the M4 × 8 screw.
- **Unknown:** the wheel (3614, not in the references), and seven components listed only by family: four REX shafts in lengths no source names, the 96 mm low-side channel, the 360 mm goRAIL and the 56T belt.
- **Mismatch:** the 16T pulley (3417-4008-0016) is drawn 24 mm across, where goBILDA publishes a 28 mm flange (one check with `axes: 2`: a diameter spans two box axes and is reported once, the worse of the two). This is a real difference in the test robot's simplified model, not a check error.

The planted variant models the 15-hole rails 376 mm long under the 384 mm part number. It adds exactly one mismatch: `length_mm` published 384, modelled 376, −8 mm, on both rail occurrences. With `--holes`, the rails still show 15 bores at 24 mm, because only the ends were cut.

Timings on this Mac: `jig parts check` takes 0.33 s from the command line (0.02 s through the MCP server with the snapshot loaded), because it reads only the snapshot's JSON and loads no kernel. With `--holes` it takes 4.8 s, mostly loading the kernel; one channel takes about 0.55 s.

## Limits

- **Orientation.** The box comparison assumes the part frame is aligned with the part, as vendor STEP models are. A part modelled at an angle inside its own component reads as a size mismatch.
- **Size only.** The check compares overall size. A pulley with the right flange and the wrong tooth count passes on size. Tooth counts, bores and hole patterns are in `lookup` for design work, but are compared only for channel bores.
- **No real robot yet.** It has not been run on a real team's import, where the box comes from Fusion's own bounding box of vendor models.

## MCP

`parts_lookup` and `parts_check` are MCP tools like every other command (the server builds its tools from the `jig` parser). `tests/mcp/test_parts_tools.py` runs both through the engine: an unknown part number is a tool error; a mismatch is a normal result with `status` `fail`; a second check reuses the loaded snapshot.

## Not done

- **Audit wiring.** The check is not wired into `jig audit` yet; the audit's owner does that. `audit_findings` is ready to append.
- **Test robot pulley.** Its pulley could be redrawn at the published 28 mm flange (`jig.testrobot`, which belongs to another session). That would move the belt.
