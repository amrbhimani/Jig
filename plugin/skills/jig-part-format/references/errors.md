# Part format: errors and fixes

Every error is JSON: `{"ok": false, "error": {"code", "message", ...}}`. The message names the feature and field.

| Code | Meaning | Fix |
|---|---|---|
| `bad_yaml` | not valid YAML | check indentation; quote text that has `:` or `#` |
| `bad_feature` | a feature does not start with `kind: Name` | `- extrude: Plate`, kind first |
| `bad_field` | unknown, missing or wrong-valued field; or a pair rule (`distance` or `through_all`; `plane` or `on`; `features` or `bodies`) | use the field names above exactly |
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
| `bad_selector` | rule syntax, unknown group or filter | groups and filters are listed above |
| `split_body` | the result is in separate pieces | make the pieces touch, or use `op: new` for a separate body |
| `empty_result` | a cut removed everything | check direction and position |
| `which_body`, `unknown_body`, `no_body` | several bodies and no `body:`; wrong name; nothing to work on yet | add `body: Name` |
| `kernel_failed` | the geometry kernel could not make a fillet, chamfer or shell | smaller size, fewer edges, or fillet before cutting nearby features |
| `bad_value`, `bad_count` | a size of 0 or less, an angle out of range, a count that is not a whole number | fix the value |
