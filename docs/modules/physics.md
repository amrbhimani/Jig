# physics session hand-over

- Module: engine/src/jig/physics/ (pure Python, no numpy; catalog import ~31 ms). CLI: jig physics list|describe|run.
- 39 calcs; data files in engine/src/jig/physics/data/*.json, every value with a source URL.
- Result.to_dict(): status pass|borderline|fail|unknown|info, governing check, value/limit/safety_factor, formula, assumptions, warnings, unknowns, inputs.
- Borderline = SF within 20% above required; any warning (creep, heat, servo current) turns pass into borderline.
- Printed parts default to across-layer allowable = min(datasheet Z, hobby ratio x XY).
- Spec section 5 "about 15 N" is NOT reproduced: sourced 95A grades give 1.4-5.0 N at 0.5% short x 30 mm^2; 15 N needs E = 100 MPa. Spec wording may need a fix (director).
- For other modules: anything needing physics should call jig.physics.catalog.run(name, inputs).
