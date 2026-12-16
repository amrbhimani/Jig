## What this changes

## How it was checked

- [ ] `uv run pytest` and `uv run ruff check .` pass in `engine/`
- [ ] the slow set if the audit, pipeline or test robot changed: `uv run pytest -m "slow and not fusion"`
- [ ] `docs/guide/commands.md` regenerated if a command or option changed (`uv run python ../scripts/gen_commands.py`)
- [ ] nothing personal or from a team's robot (`python scripts/check_private.py`)
