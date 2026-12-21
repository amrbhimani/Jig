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
  - `jig fusion-script part.yaml -o x.py` writes one self-contained script, and beside it the
    export record `x.export.json`: the part, the build's digest (the features and parameter values the part file
    declares, never a computed number, so it is the same on every system) and the
    document name the script will use (the engine's `Jig - <part> - <digest>`, or `--doc-name`).
  - `jig fusion-compare part.yaml output.txt` names the first feature where Fusion and native
    diverge, and writes the name Fusion saved the document under (the self-check's `document`,
    `name (2)` when the folder already held one) into the record beside the output
    (`output.export.json`, or `--record`).
  - `jig fusion-place-script` takes each part's document from `--doc`, else from the export record
    of the same build in `--exports` (default: the folder of `-o`), else the engine's default name;
    the reply's `document_from` says which. Two records of one build with different names are
    refused (`two_documents`).
  - `jig fusion-params ...` runs the live-parameter check.
- **Generated scripts** (updated after the fusion-place merge, 2026-12-16):
  - The write target comes from `jig-team.json`'s `fusion` section (project, `work_folder`,
    `work_subfolders`, `robot_copy`, `robot_originals`, `never_edit`), resolved by
    `jig.fusion.target` (standard library only). When `jig-local.json` names a
    `sandbox_project`, every write goes to that sandbox instead; never-edit and robot originals
    still apply. Both files are found upward from the current folder and from the part's folder.
  - The scripts carry only the two config file paths, never names, and paste in the same
    `target.py` and `guard_runtime.py`. Inside Fusion they assert the project (and the hub in
    sandbox mode), folder and document before any write.
  - They create a NEW document in one work subfolder (`--folder`; default the first subfolder, or
    `export-checks` in the sandbox).
  - `jig fusion-place-script` places parts in the robot copy; `jig fusion-copy-script` makes the
    copy, sandbox only.
  - The import commands (`fusion-import-script`, `fusion-candidates-script`) read
    `jig-local.json` if there is one, else `jig-team.json`: imports go into `robots/` beside the
    file found, and on a team machine the candidate listing reads `jig-team.json`'s project on
    the active hub without switching hubs. With neither file they stop with `no_config`.
    `testrobot fusion-scripts` builds the test robot in the sandbox and still needs
    `jig-local.json` (`no_local_config`).
  - Every script command's reply has `config: {decided_by, why}`; `-o` in a missing folder is
    `output_folder_missing`.
- **Results:** 8 example parts exported. Every feature matched native to within 1e-10 relative volume and 1e-7 mm bbox, with identical face counts, and every sketch was fully constrained. The tables are in decision record 001.
- **Documents left in sandbox `export-checks`:** "Jig - Motor bracket - d3a6af74", "Jig check - Motor bracket - r2", and "Jig check - <part>" with (2)/(3) suffixes. Two of the coverage-block documents (the plain name and "(2)") are from runs that exposed runtime bugs; they are kept as evidence and can be deleted.
