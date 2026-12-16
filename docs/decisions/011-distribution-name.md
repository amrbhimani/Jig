# 011: The engine is distributed as `jig-cad`; the command and package stay `jig`

Date: 2026-12-16. Files: `engine/pyproject.toml`. Spec: Milestone 5 (one-command install).

## Question

The engine's distribution was named `jig`. Can it be published under that name?

## Finding

No. `https://pypi.org/pypi/jig/json` answers 200: `jig` on PyPI is an unrelated project (a git
pre-commit tool, latest 0.1.11). `jig-cad`, `jig-robot` and `jig-engine` answered 404 (free) on
2026-12-15.

## Choice

- Distribution name `jig-cad` (`[project] name`), chosen as the shortest free name that says
  what it is. Wheel file: `jig_cad-<version>-py3-none-any.whl`.
- The import package stays `jig` (`[tool.uv.build-backend] module-name = "jig"`) and the
  command stays `jig`, so no code, test, skill or document that runs `jig ...` changes.
- Installing from the repository (`uvx --from git+https://...#subdirectory=engine jig`) is
  unaffected by the name.

## Consequences

- `importlib.metadata.version("jig-cad")` is the installed version (not `"jig"`).
- If both this and the unrelated `jig` were installed in one environment, they would clash on
  the `jig` command. Jig is meant to live in its own tool environment (`uv tool install`), so
  this should not happen in practice.
- The owner may prefer another free name; changing it is one line in `engine/pyproject.toml`
  plus `uv lock`, before the first upload. After the first PyPI upload, it is fixed.
