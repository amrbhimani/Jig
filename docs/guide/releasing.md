# Releasing (for the repository owner)

A release is one deliberate step: pushing a version tag. Everything before it is checked in CI;
everything after it runs in `.github/workflows/release.yml`. Nothing is published by any other
workflow.

## What the release workflow does

It runs on a pushed tag `vX.Y.Z`. It also runs on every push to a branch named `release-*`, as a
rehearsal: jobs 1 and 2 only, with the version taken from `engine/pyproject.toml`. Jobs 3 and 4 need a
tag, so a branch publishes nothing.

1. **build**: checks that the tag, `engine/pyproject.toml`, `jig --version`, the plugin's
   `plugin.json`, the marketplace entry, every engine pin (the plugin's `.mcp.json` and
   `engine.md`, and tagged install lines) and `CHANGELOG.md` all say the same version (`scripts/version.py --tag`), then builds the wheel and the sdist
   once.
2. **test**: on macOS, Linux and Windows, installs that wheel into a fresh environment and runs the
   default test suite against the installed package, not the source tree
   (`scripts/test_wheel.py`). Before the tests it installs the wheel once more on its own and checks that
   this takes under 1 GB.
3. **github-release**: creates the GitHub release for the tag with both files attached and the
   tag's section of `CHANGELOG.md` as its notes.
4. **pypi**: uploads both files to PyPI with trusted publishing. **Skipped unless the repository
   variable `PYPI_PUBLISH` is `true`** (below).

The GitHub release and the PyPI upload both wait for the tests on all three systems. They do not wait
for each other.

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

Do this from the repository root, on an up-to-date `main` with CI green. The commands use 0.1.0, the
first release; put the new version in for later ones. `scripts/version.py` needs Python 3.11 or
newer, so run it through uv.

1. **Start from a clean, current `main`.** After the pull, the first command must list no changed file.
   The second must say `completed success` for the commit you are on:

   ```bash
   git switch main && git pull --ff-only && git status --short
   ```

   ```bash
   gh run list --workflow CI --commit "$(git rev-parse HEAD)"
   ```

   **Start a release branch.** Until the tag exists on GitHub, a plugin pinned to it cannot start its
   engine. New users install the plugin from `main`, so the release commit must not reach `main`
   before the tag does.

   ```bash
   git switch -c release-0.1.0
   ```

2. **Set the version.**

   ```bash
   uv run --no-project python scripts/version.py --set 0.1.0
   ```

   This writes the version into `engine/pyproject.toml`, `engine/uv.lock`,
   `plugin/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`. It also moves the engine
   pin to the tag `v0.1.0` in every file that has one: `plugin/.mcp.json`, which starts the engine,
   `plugin/skills/jig-planner/references/engine.md`, and any install line already tied to a tag.
   `jig --version` reads the installed package, so it needs no change. Run it for 0.1.0 too, although
   the version is already 0.1.0 everywhere: until then the plugin starts the engine from a fixed
   commit.

3. **First release only: tie the install lines to the tag.** The install lines in `README.md`,
   `docs/guide/getting-started.md` and `docs/guide/troubleshooting.md` install whatever is on `main`.
   To give users the release, change `Jig#subdirectory=engine` to `Jig@v0.1.0#subdirectory=engine` in
   all three. On a Mac:

   ```bash
   sed -i '' 's/Jig#subdirectory=engine/Jig@v0.1.0#subdirectory=engine/' README.md docs/guide/getting-started.md docs/guide/troubleshooting.md
   ```

   For later releases, step 2 moves these lines and the check in step 6 fails if one names another
   version.

4. **Write the changelog date.** For 0.1.0, replace "not yet tagged" in the heading
   `## [0.1.0] - not yet tagged` with the date. For later versions, rename
   `## [Unreleased]` to `## [0.2.0] - YYYY-MM-DD` and start a new empty `## [Unreleased]` above it.
   The check in step 6 fails without a date. For 0.1.0 on a Mac, with today's date:

   ```bash
   sed -i '' "s/^## \[0.1.0\] - not yet tagged/## [0.1.0] - $(date +%Y-%m-%d)/" CHANGELOG.md
   ```

   The whole section becomes the text of the GitHub release,
   so read it through.

5. **Change the pages that say the version is not out.** For 0.1.0: "not yet released" in `README.md`,
   "not yet tagged" in `docs/STATUS.md` and `docs/spec-coverage.md`. On a Mac:

   ```bash
   sed -i '' -e 's/version 0.1.0, not yet released/version 0.1.0/' -e 's/for version 0.1.0, which is not yet tagged\./for version 0.1.0./' -e 's/(version 0.1.0, not yet tagged)/(version 0.1.0)/' -e 's/Version 0.1.0 is not yet released, and nothing is published/Version 0.1.0 is released on GitHub as `v0.1.0`/' -e '/^- \*\*Release:\*\* 0.1.0 is not yet tagged/d' README.md docs/STATUS.md docs/spec-coverage.md
   ```

   If a line is marked `PENDING`, give its result, or say plainly that it is not known, and remove the
   lines in `docs/STATUS.md` and `docs/spec-coverage.md` that explain the mark. This finds
   what is left, and must print nothing when you are done:

   ```bash
   git grep -nE "not yet (tagged|released)|PENDING" -- README.md CHANGELOG.md docs ':!docs/guide/releasing.md'
   ```

6. **Check, commit and push the branch.** The check must end with `OK: one version, 0.1.0, tag v0.1.0`.

   ```bash
   uv run --no-project python scripts/version.py --tag v0.1.0
   ```

   ```bash
   git commit -am "Release 0.1.0"
   ```

   ```bash
   git push origin release-0.1.0
   ```

7. **Wait for CI and the Release workflow to pass on that commit.** On a release branch the Release
   workflow is a rehearsal: it builds the wheel and runs the whole default set on it, on three systems,
   and publishes nothing. Its `GitHub release` and `PyPI` jobs must show as skipped. Allow an hour. If a
   job fails, see [below](#when-a-job-fails). Both must say `success`:

   ```bash
   gh run list --branch release-0.1.0
   ```

   The test counts in `docs/STATUS.md` carry their date, so they need no change here. To bring them up to
   date, take them from the last line of `cd engine && uv run pytest -q` before step 6.

   The same test on your own machine takes about 15 minutes:

   ```bash
   cd engine && uv build && cd .. && uv run --no-project --python 3.12 python scripts/test_wheel.py
   ```

8. **Put it on `main` and tag it, in one push.** This is the step that publishes. A GitHub release
   can be deleted; an upload to PyPI cannot be undone. See first whether PyPI is on: with no
   `PYPI_PUBLISH` in this list, it goes to GitHub only.

   ```bash
   gh variable list
   ```

   `--atomic` makes both arrive or neither. If `main`
   has moved on, `--ff-only` stops: merge `main` into the branch and go back to step 6.

   ```bash
   git switch main
   ```

   ```bash
   git merge --ff-only release-0.1.0
   ```

   ```bash
   git tag v0.1.0
   ```

   ```bash
   git push --atomic origin main v0.1.0
   ```

9. **Watch the Release workflow** in the Actions tab. It tests everything once more, so allow an hour
   again. When it is done, the release page has
   `jig_cad-0.1.0-py3-none-any.whl` and `jig_cad-0.1.0.tar.gz`. PyPI has `jig-cad 0.1.0` only if you
   set it up; otherwise the `pypi` job shows as skipped.

10. **Check that the released plugin builds a part.** The second argument is an empty work folder:

    ```bash
    python3 bench/rehearsal/pin-check.py plugin/.mcp.json /tmp/jig-pin-check engine/examples/parts/motor-bracket.yaml
    ```

    It starts the server exactly as the plugin does, from the tag, and exits with an error if a part
    cannot be built. Listing the tools is not enough.

11. **If the changelog changes after the tag, update the release page.** The page keeps the text it was made with.
    From an up-to-date `main`, put the version's section in a file, read it, then send it:

    ```bash
    awk '/^## \[/{p=index($0,"## [0.1.0]")==1; next} p' CHANGELOG.md > /tmp/jig-notes.md
    ```

    ```bash
    gh release edit v0.1.0 --notes-file /tmp/jig-notes.md
    ```

### When a job fails

1. **Read why first.** A job that never got a machine ("The job was not acquired by Runner", most often
   on macOS) says nothing about the release. Open the run in the Actions tab and choose **Re-run failed
   jobs**. The jobs that wait for it then go on.
2. **A real failure on the release branch** costs nothing: fix it on `main`, merge `main` into the branch,
   and go back to step 6.
3. **A real failure on the tag.** Nothing has been published by the steps after the failure. The tag is
   already what the plugin on `main` starts, so do not leave it deleted. Fix the problem and release the
   next version. Moving the tag is possible only while no GitHub release exists, and anyone who has
   already started the plugin may keep the old engine from uv's cache.

### Updating, for users

- **Engine.** An install from `main` updates with `uv tool upgrade jig-cad`. An install from a tag stays
  on that tag: to move, run the install line again with the new tag. Put the new line in the release
  notes.
- **Plugin.** `claude plugin marketplace update jig`, then `claude plugin update jig@jig`, then start
  Claude Code again. This works only when the plugin's version has changed. With the same version,
  `update` says "already at the latest version" and keeps the old files; uninstalling and installing
  again after the marketplace update does replace them. Both were tried with Claude Code 2.1.352 on
  2026-12-21. So never change the plugin for users without a new version.

### Why the plugin's install line does not name the tag

`claude plugin marketplace add amrbhimani/Jig` follows `main`. Claude Code also accepts
`amrbhimani/Jig#v0.1.0`, but such a marketplace stays on that tag: `marketplace update` would never bring
0.1.1, and every user would have to remove and add it again. From `main`, the two update commands above
are enough. The engine is still fixed: the plugin's `.mcp.json` names the tag.

The price: a plugin installed between two releases has the text that is on `main` that day. So `main`'s
plugin must always work with the engine its own `.mcp.json` names (step 10 checks that).

## What can stop a release

- **Install size on Linux.** The workflow fails above 1,000 MB. On 2026-12-22 a clean
  install on Linux took 985.5 MB.
- **Time.** On Windows the default set took 32 minutes on 2026-12-22, and 36 on the installed wheel. The workflow stops a test job after
  60 minutes, and so does CI.
- **GitHub often has no Mac.** A macOS job can wait in the queue and be cancelled after 15 minutes. That says
  nothing about the release: run it again, as often as needed.

  ```bash
  gh run rerun <id> --failed
  ```

  `gh run list --branch release-0.1.0` gives the id.
- **Dependencies are resolved fresh.** The wheel tests do not use the lock file, so a new release of a
  dependency can break them although CI's main test jobs pass. build123d 0.15 did this; it is now
  held below 0.15, and the four heaviest packages are held to measured versions (decision 014).

## What has been run, and what not

On 2026-12-21 the commands of steps 1 to 8 were run on a copy of the repository on a Mac, without the
pushes and the `gh` commands. The version check passed, step 5's search printed nothing, and the wheel passed the whole
default set (947 passed, 10 skipped) and every smoke check.

The release workflow ran for the first time on 2026-12-22, for the release branch (effac21). It tested the
installed wheel with the whole default set on all three systems. Linux and macOS: 1,434 passed, 10
skipped. Windows: 1,431 passed, 12 skipped and 1 failed, a test that compared line ends; it is fixed since. The
`GitHub release` and `PyPI` jobs were skipped, as they should be for a branch.

Version 0.1.0 was released on 2026-12-22 with these steps:
- **Step 8:** the push of `main` and the tag together worked at the first try.
- **Step 9:** the workflow ran for the tag (51a2bd5). The installed wheel passed on Linux, Windows and macOS; macOS
  needed one rerun, because GitHub had no machine the first time. The `GitHub release` job made the page with the wheel
  and the sdist.
- **Step 10:** all six calls worked from the tag. The server's first start took 4.8 s with uv's cache warm.
- **Step 11:** the page's text was updated once, from the changelog on `main`.

**Not run yet:** the `pypi` job. `PYPI_PUBLISH` was not set, so 0.1.0 is on GitHub only.
