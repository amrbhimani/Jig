# jig.parts: the parts library (spec 6.1)

The parts library holds published dimensions of goBILDA and REV parts, looked up by part number. It also checks a snapshot's bought parts against them.

## Data

The data is in `engine/src/jig/parts/data/library.json`. `scripts/build_parts_library.py` writes the file, and CI checks the two still agree. It holds 132 part numbers and 13 families, drawn from 57 sources.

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

Three things are not compared, because the comparison would say something false:

- **Pieces.** An assembly that carries a part number and holds several bodies' worth of parts (a servo with its case, gears and stickers) is the part; its pieces often carry the same number. They are not compared with the whole part's size. `drawn_in_pieces` lists those numbers.
- **Mass at the default material.** A body left at the design's default material weighs whatever that material makes it. The modelling check reports the material.
- **A box at an angle.** A size that disagrees in the part frame is measured again in the part's own tightest box, and is a mismatch only if that disagrees too.

## In `jig audit`

The audit's `parts` check runs `audit_findings` with `holes=True` over the robot's parts (field parts left out; with a focus, only the focus's parts). A size or bore mismatch is a `warning`; a mismatch on mass alone is a `note`. Confidence is `measured`. Unknowns:

| Kind | Meaning |
|---|---|
| `parts_not_in_library` | one for the whole robot, listing every part number the library does not hold |
| `parts_drawn_in_pieces` | one for the whole robot, listing every part number drawn as an assembly of pieces |
| `part_not_checked` | one part whose library entry had nothing to compare, with the reason |

## Results on the test robot (2026-12-16)

The clean test robot (revision 3) passes all 13 parts that have a number. The faulty one keeps its 16T pulleys (3417-4008-0016) at 24 mm, where goBILDA publishes a 28 mm flange: one mismatch, the 14th planted fault. Revision 2 has that mismatch, a wheel 38 mm wide where the 3614 is 32 mm, and five part numbers goBILDA does not sell.

The planted variant models the 15-hole rails 376 mm long under the 384 mm part number. It adds exactly one mismatch: `length_mm` published 384, modelled 376, −8 mm, on both rail occurrences. With `--holes`, the rails still show 15 bores at 24 mm, because only the ends were cut.

Timings on this Mac: `jig parts check` takes 0.33 s from the command line (0.02 s through the MCP server with the snapshot loaded), because it reads only the snapshot's JSON and loads no kernel. With `--holes` it takes 4.8 s, mostly loading the kernel; one channel takes about 0.55 s.

## Limits

- **Size only.** The check compares overall size. A pulley with the right flange and the wrong tooth count passes on size. Tooth counts, bores and hole patterns are in `lookup` for design work, but are compared only for channel bores.
- **Real robot.** Run once on a real team's import: every size mismatch it first gave was a piece of a numbered assembly, and every mass mismatch a default material. Both are now left out as above.

## MCP

`parts_lookup` and `parts_check` are MCP tools like every other command (the server builds its tools from the `jig` parser). `tests/mcp/test_parts_tools.py` runs both through the engine: an unknown part number is a tool error; a mismatch is a normal result with `status` `fail`; a second check reuses the loaded snapshot.
