# Part format trial

The trial compares a mid-tier model writing parts in the Jig part format with the same model writing them in plain build123d. The results and what they mean are in `docs/decisions/005-part-format-trial.md`.

- `parts/`: ten part briefs, written the way a student would describe the part.
- `key/answer_key.py`: closed-form volume and bounding box for each part. Running it writes `answers.json`.
- `key/ref/`: a reference Jig file for each part. Each one matches its key.
- `harness/`: the scripts that build a run's folder, plus the grader.
- `results/graded.json`: one row per run (attempts, first-try result, errors, tokens, wall time).
- `results/runs/`: every attempt and its logged output, for all 60 runs.

## Running it again

Run these from the repo root after `uv sync` in `engine/`:

```bash
bench/format-trial/harness/setup.sh jig 04-motor-bracket 1
```

This makes `bench/format-trial/runs/jig/04-motor-bracket-r1/`, containing `brief.md`, `TASK.md`, `build.sh` and, for the Jig group, `SKILL.md`. Give a fresh agent the prompt "Read <folder>/TASK.md and do exactly what it says." Use `b123d` in place of `jig` for the build123d group.

`build.sh` keeps every attempt and its output in `attempts/`. To grade:

```bash
python3 bench/format-trial/harness/grade.py bench/format-trial/runs bench/format-trial/key/answers.json
```

A run is correct when it is one solid, its volume is within 0.1 % of the key and every box coordinate is within 0.01 mm. Token counts come from the agent harness, not from these scripts.
