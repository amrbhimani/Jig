# Part format: errors and fixes

Every error is JSON: `{"ok": false, "error": {"code", "message", "fix", ...}}`. The message names the feature and field; `fix` says what to change, and a file the fix names is one of these references. Codes in the first table are about the part file; the second table is about files, the system and Jig itself.

| Code | Meaning | Fix |
|---|---|---|
| `bad_yaml` | not valid YAML | check indentation; quote text that has `:` or `#` |
| `bad_feature` | a feature does not start with `kind: Name` | `- extrude: Plate`, kind first |
| `bad_field` | unknown, missing or wrong-valued field; or a pair rule (`distance` or `through_all`; `plane` or `on`; `features` or `bodies`) | use the field names exactly as `features.md` lists them for that kind |
| `bad_entity` | a sketch entity is malformed | one entity kind per list item; `circle` needs `d` or `r`; `rect` needs `center` or `corner` |
| `unknown_param` | a name that is not a parameter (or used before it is defined) | define it in `params`, above where it is used |
| `bad_units` | expression has the wrong unit (area, angle + length, length in a count) | fix the arithmetic; counts use `''` parameters |
| `bad_param_name`, `duplicate_param`, `duplicate_feature`, `bad_feature_name` | naming | rename |
| `unknown_feature`, `wrong_feature_kind` | a reference to a feature that is not above, or is the wrong kind | order features; `sketch:` must name a sketch |
| `sketch_not_closed` | an open end at the given point | make ends meet with identical coordinates |
| `outlines_touch` | two outlines touch or cross | separate them, or draw one combined outline with lines and arcs |
| `no_profile` | the sketch has no closed outline | add one; points alone only work for holes |
| `face_not_square` | `on:` face does not face along X, Y or Z | sketch on a base plane or a `plane` feature |
| `hole_needs_face`, `no_points`, `hole_sketch_curves` | hole sketch problems | hole sketches are `on:` a face and hold only points |
| `selector_no_match` | a rule picked nothing; `matched` says how many | fix the rule |
| `selector_count` | A rule matched a different number of edges or faces than its `count:`, often after a parameter change. | Check the rule still picks the edges you meant, then set `count:` to the new number. |
| `bad_selector` | rule syntax, unknown group or filter | the groups and filters in `selectors.md` |
| `split_body` | the result is in separate pieces | make the pieces touch, or use `op: new` for a separate body |
| `empty_result` | a cut removed everything | check direction and position |
| `which_body`, `unknown_body`, `no_body` | several bodies and no `body:`; wrong name; nothing to work on yet | add `body: Name` |
| `kernel_failed` | the geometry kernel could not make a fillet, chamfer or shell | smaller size, fewer edges, or fillet before cutting nearby features |
| `bad_value`, `bad_count`, `bad_radius` | a size of 0 or less, an angle out of range, a count that is not a whole number | fix the value |
| `bad_part` | the file is not a mapping of `name`, `params`, `features` (and `jig_part`) | the file fields in `features.md` |
| `bad_version` | `jig_part` is not 0 | set `jig_part: 0` or leave it out |
| `bad_param` | a parameter's value is not a number or an expression of earlier parameters | fix the value |
| `bad_set` | a `--set name=value` on the command line is malformed | `name=value`, a number or an expression |
| `duplicate_body` | two bodies with one name | rename one |
| `face_not_flat` | `on:` picked a curved face | sketch on a flat face |
| `not_patternable` | a pattern of a feature that made no material (a sketch, a plane, a fillet) | pattern the extrude, cut, revolve or hole |
| `bad_loft` | a lofted sketch has more than one outline, or holes | one closed outline each |

## Files, the system and Jig itself

| Code | Meaning | Fix |
|---|---|---|
| `file_not_found`, `folder_not_found` | the part file, or the folder an output goes into, does not exist | check the path; make the folder first |
| `is_a_folder`, `not_a_folder` | a folder where a file was wanted, or the reverse | give a file name inside the folder |
| `permission_denied`, `disk_full`, `file_exists`, `os_error` | the system refused | the message gives the system's reason |
| `not_utf8` | the part file is not UTF-8 text | save it as UTF-8 |
| `file_unreadable` | a .brep, .step or .stl that is not a valid file of its type | rebuild or re-export it |
| `no_solid`, `empty_shape` | the file holds no solid | rebuild the part |
| `number_out_of_range` | a value makes the arithmetic overflow or divide by zero | give sizes of a sensible scale; if they are sensible, it is a bug in Jig (below) |
| `out_of_memory` | ran out of memory | report it to the planner; do not simplify the part to get round it |
| `internal_error` | **a bug in Jig**, not in your part | do not change the part to work around it. Stop and report it to the planner with the error's `command`, `message` and `where` line (file and line in the engine), and what you ran; `JIG_DEBUG=1` adds the traceback |

**Numbers that are not finite.** NaN or infinity never reaches you as a number: the engine writes `null` and lists where under `not_finite` (for example `measured.min_mm[2]`). A `null` listed there was not measured. Never read it as 0, as a pass or as a measured value; report it as unknown, and to the planner if a check depends on it.
