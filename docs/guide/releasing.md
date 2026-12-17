# Releasing (for the repository owner)

A release is one deliberate step: pushing a version tag. Everything before it is checked in CI;
everything after it runs in `.github/workflows/release.yml`. Nothing is published by any other
workflow.

## What the release workflow does

On a pushed tag `vX.Y.Z`:

1. **build**: checks that the tag, `engine/pyproject.toml`, `jig --version`, the plugin's
   `plugin.json`, the marketplace entry, the plugin's `.mcp.json` engine pin and `CHANGELOG.md`
   all say the same version (`scripts/version.py --tag`), then builds the wheel and the sdist
   once.
2. **test**: on macOS, Linux and Windows, installs that wheel into a fresh environment and runs the
   default test suite against the installed package, not the source tree
   (`scripts/test_wheel.py`), and checks the install size is under 1 GB.
3. **github-release**: creates the GitHub release for the tag with both files attached and the
   tag's section of `CHANGELOG.md` as its notes.
4. **pypi**: uploads both files to PyPI with trusted publishing. **Skipped unless you have set it
   up** (below).

If any step fails, later steps do not run; delete the tag, fix, and tag again.

## Before the first release

### The PyPI name

`jig` on PyPI belongs to an unrelated project, so the engine is published as **`jig-cad`**
(decision 011); the command is still `jig`. To use another name, change `name` in
`engine/pyproject.toml` and run `uv lock` in `engine/` before the first upload. After the first
upload the name is fixed.

### PyPI trusted publishing (optional; without it, releases go to GitHub only)

1. Sign in to PyPI and open **Your account → Publishing → Add a new pending publisher**.
2. Fill in: PyPI project name `jig-cad`, owner `amrbhimani`, repository `Jig`, workflow name
   `release.yml`, environment name `pypi`.
3. In the GitHub repository: **Settings → Environments → New environment** named `pypi`. Adding
   yourself as a required reviewer there makes every upload wait for your click.
4. **Settings → Secrets and variables → Actions → Variables → New repository variable**:
   `PYPI_PUBLISH` = `true`.

No PyPI token is stored anywhere: the upload uses GitHub's OpenID Connect identity.

### Optional: private words for the privacy check

CI's privacy check finds home-folder paths and email addresses in any tracked file. To also catch
your hub and project names, add a repository **secret** `JIG_PRIVATE_WORDS` with them, comma
separated. On your own machine, the check reads them from `jig-local.json`.

## Each release

From the repository root, on an up-to-date `main` with CI green:

```bash
python scripts/version.py --set 0.2.0
```

This writes the version into `engine/pyproject.toml`, `engine/src/jig/__init__.py`,
`engine/uv.lock`, `plugin/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, and
pins the plugin's `.mcp.json` to start the engine from the tag `v0.2.0`, so users of that plugin
version get that engine version.

Then:

1. In `CHANGELOG.md`, rename `## [Unreleased]` to `## [0.2.0] - YYYY-MM-DD` and start a new empty
   `## [Unreleased]` above it. (For 0.1.0 the section is already there, headed
   `## [0.1.0] - not yet tagged`: replace "not yet tagged" with the date. The version is already
   0.1.0 everywhere, but run `python scripts/version.py --set 0.1.0` anyway: it is what pins the
   plugin's `.mcp.json` to the tag `v0.1.0`; until then it starts the engine from a fixed commit.)
2. Check and commit:

   ```bash
   python scripts/version.py --tag v0.2.0
   git commit -am "Release 0.2.0"
   ```

3. Push the commit, wait for CI to pass on it, then tag and push the tag:

   ```bash
   git tag v0.2.0
   git push origin v0.2.0
   ```

4. Watch the **Release** workflow in the Actions tab. When it is done, the release page has
   `jig_cad-0.2.0-py3-none-any.whl` and `jig_cad-0.2.0.tar.gz`, and, if set up, PyPI has
   `jig-cad 0.2.0`.

After the release, users update with `uv tool upgrade jig-cad` and, in Claude Code, by updating
the `jig` marketplace (`/plugin marketplace update jig`).

## What was not run

This workflow has never been triggered: no tag has been pushed and nothing has been published.
`scripts/version.py --set` and `--tag` were run on a copy of the repository; `uv build` and the
wheel tests were run on macOS. The workflow files were checked to be valid YAML but were not run
by GitHub, and no linter was run on them.
