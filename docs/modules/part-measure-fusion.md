# jig.part, jig.measure, jig.fusion: hand-over

## Part format and build

```python
from jig.part import load_part, build, Cache
r = build("examples/parts/motor-bracket.yaml", {"corner_r": 3}, cache=Cache())
r.shape()       # one build123d shape for all bodies
r.summary()     # volume, bbox, faces, bodies, timings
r.features      # per feature: metrics, whether it came from the cache, Fusion plan data
```

- Errors are `JigError` with these codes:
  - `selector_no_match`, `selector_count`, `bad_selector`;
  - `split_body`, `kernel_failed`, `unknown_body`, `unknown_param`, `bad_folder`;
  - plus schema and unit errors, which name the feature, its kind and the field.
- `print_orientation: {bed_normal: [x,y,z], bed_x: [x,y,z]?, reason?}` (part frame; normalised, `bed_x` must be square to `bed_normal`). Kept by the builder (`r.print_orientation`), reported by `jig build`, and used by the pipeline's bed-fit and print-orientation checks when the brief does not give one.
- Decision record: `docs/decisions/001-part-format.md`.

## Measure

```python
from jig import measure as m
m.holes(m.load_shape("part.yaml"))
```

- **holes:** returns ids H1, H2, …, sorted by hole centre (x, then y, then z, rounded to 0.001 mm). This is the order the render session proposed for its drawing labels.
  - Each hole has `center_mm`, `ends_mm` (entry first), `axis` (pointing into the part), `diameter_mm`, `depth_mm` and `through`.
  - Counterbores and countersinks are listed too, also with `diameter_mm`.
  - Render can pass this list straight to `line_drawing(holes=...)`. There is one key difference: render's note says `diameter_mm`, and that is what measure now uses.
- **min_wall:** rays from sampled faces find the thinnest wall, then the 12 thinnest face pairs that do not touch are refined by their exact distance (`method`, `sampled_min_wall_mm`, `refined`). The motor plate's 2.80 mm wall now reads 2.80, not 2.82 or 2.92. Still an upper bound where a thinner wall lies between faces the rays never paired.
- **Other functions:** min_distance, point_inside, section, mass_properties and summary. All return plain dicts with unit-suffixed keys.

## Fusion

- **Commands:**
  - `jig fusion-script part.yaml -o x.py` writes one self-contained script.
  - `jig fusion-compare part.yaml output.txt` names the first feature where Fusion and native diverge.
  - `jig fusion-params ...` runs the live-parameter check.
- **Generated scripts:**
  - They read `jig-local.json` by absolute path when they run, so no names are embedded.
  - They create a NEW document and save it only into `parts` or `export-checks`.
- **Results:** 8 example parts exported. Every feature matched native to within 1e-10 relative volume and 1e-7 mm bbox, with identical face counts, and every sketch was fully constrained. The tables are in decision record 001.
- **Documents left in sandbox `export-checks`:** "Jig - Motor bracket - d3a6af74", "Jig check - Motor bracket - r2", and "Jig check - <part>" with (2)/(3) suffixes. Two of the coverage-block documents (the plain name and "(2)") are from runs that exposed runtime bugs; they are kept as evidence and can be deleted.
