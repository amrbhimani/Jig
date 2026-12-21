# Part format: picking faces and edges

Never refer to a face or edge by number. A rule picks by what the geometry is, and every fillet, chamfer and shell states `count`: a rule that matches nothing (`selector_no_match`) or a different number (`selector_count`) is an error that lists what was found.

**Face groups of a feature**, written `Feature.group`:

| Group | Faces |
|---|---|
| `top` `bottom` `right` `left` `back` `front` | flat faces the feature made facing +Z, -Z, +X, -X, +Y, -Y (still found after later features trim or merge them) |
| `start` `end` `sides` | extrude and cut only: the face at the sketch plane, the far face, and the side walls |
| `walls` | hole only: the round (and cone) walls |
| `faces` | every face the feature made (fillet, chamfer, shell, pattern: the new faces) |

`Plate.top` is every upward flat face lying on a plane of one of Plate's faces. After a hole through it, it is still one face (with holes). After a tab extruded on it, the part of it still showing.

**Trap: a feature joined on top of another also owns the plane it stands on.** A hub extruded from `Disc.top` has its own bottom face at the disc's top, so `Hub.top` matches the hub's top *and* the disc's top around it (2 faces). For the far face of an extrude use `Hub.end`; for the face it started from, `Hub.start`.

**Filter rules**, `faces(...)` and `edges(...)`, filters separated by commas, all must hold:

| Filter | Meaning |
|---|---|
| `planar`, `cylindrical`, `conical`, `spherical`, `toroidal` | face type (also written `type=planar`) |
| `line`, `circle`, `arc`, `circular` | edge type (`circle` = full circle, `circular` = circle or arc) |
| `parallel=Z` | edges running along Z; flat faces whose normal is along Z; round faces with their axis along Z; circles lying in a plane square to Z |
| `perpendicular=Z` | edges square to Z (horizontal edges); faces whose normal is square to Z |
| `normal=+Z` | flat faces facing +Z (sign required) |
| `r=2.2`, `d=hole_d` | radius or diameter of a circle, arc or round face (expressions allowed) |
| `of=Plate.sides` | edges touching at least one face of that group (faces: belonging to it) |
| `within=Plate.sides` | edges whose faces all belong to that group |
| `max=Z`, `min=Z` | keep only the items with the highest or lowest centre along that axis (applied last) |

A YAML list of rules is their union: `edges: [edges(circle, d=10, max=Z), edges(circle, d=10, min=Z)]`.

Patterns that work:

```yaml
edges(parallel=Z, within=Plate.sides)        # the 4 vertical corner edges of a rectangular plate
edges(parallel=Z)                            # every vertical edge (on a plain box: 4)
edges(of=Plate.top)                          # every edge around the top face (box: 4, plus hole rims)
edges(line, of=Plate.top)                    # only the straight top edges (box: 4)
edges(circle, d=hole_d, max=Z)               # the top rim of every hole of that size
edges(line, perpendicular=Z, of=Hex bore.sides)   # both end outlines of a hex bore (12)
faces(normal=+Z, max=Z)                      # the highest flat upward face(s)
```

Count carefully before you write `count`: a slot or a hole cut through a plate adds edges and faces; a fillet adds faces. If unsure, build without the fillet first, then add it and read the error, which says how many the rule matched.
