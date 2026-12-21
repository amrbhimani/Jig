# 014: Heavy packages are held to measured versions; the 1,000 MB limit stays

Date: 2026-12-20. Files: `engine/pyproject.toml`, `scripts/install_size.py`. Spec: section 10
(install size under 1 GB, kernel included).

## Question

On Linux the install measures 991.5 MB: environment 895.2 (88.9 of it compiled bytecode) and Python
96.4. CI and the release workflow fail above 1,000 MB. Can a package be left out? If not, how do we
stop a dependency's new release from breaking a Jig release?

## Measured

The ten largest packages on Linux x86_64, Python 3.12, from a fresh install of the resolved wheels.
They match the sizes in CI's log.

| Package | MB | Who loads it |
|---|---|---|
| cadquery-ocp-novtk 8.0.1.1.0 | 394.7 | Jig (`OCP`) and build123d |
| scipy 1.18.1 | 111.9 | build123d on import; Jig in `render/lod.py` |
| threejs-materials 1.2.5 | 90.1 | build123d on import (`exporters3d.py`); not Jig |
| numpy 2.5.5 | 52.8 | Jig and build123d |
| fonttools 4.69.1 | 28.7 | build123d on import; not Jig |
| ezdxf 1.4.5 | 26.7 | build123d on import; not Jig |
| pillow 13.0.0 | 20.4 | Jig |
| cryptography 51.0.1 | 15.5 | the MCP library, on import; not Jig |
| jedi 0.20.2 | 14.6 | nothing; IPython requires it, build123d requires and imports IPython |
| lib3mf 2.5.0 | 6.1 | Jig (`export/formats.py`) and build123d |

All 78 packages come to 803.0 MB without bytecode.

## Finding: nothing can be left out

- build123d 0.14 has no option that drops any of these. They are plain requirements, and its extras
  (`ocp-vscode`, `development`, `stubs`, `docs`) only add packages.
- threejs-materials is 90 MB because of 86 MB of textures Jig never uses, but `import build123d` fails
  without the package. build123d 0.12 and later need version 1.2.1 or newer, and every one of those
  downloads as 86 to 90 MB. build123d 0.11 does not need it, but uses an older kernel (7.9).
- jedi is the only one of the ten that nothing loads. IPython requires it, so no supported install omits
  it, and it is 14.6 MB.
- Deleting files or packages after the install was ruled out: it is not a supported install, and the
  next upgrade would undo it.

## Choice

The four largest packages may not move past the versions measured without a change here:

| Package | Bound | build123d's own bound |
|---|---|---|
| cadquery-ocp-novtk | `>=8.0.1.1.0,<8.0.2` | `>=8.0,<8.1` |
| scipy | `>=1.18.1,<1.19` | none |
| threejs-materials | `>=1.2.5,<1.2.6` | `>=1.2.1,<1.3` |
| numpy | `>=2.5.5,<2.6` | `>=2,<3` |

- threejs-materials is held to one version because its patch releases have added files: 1.2.1 downloads
  as 86.2 MB, 1.2.3 as 89.8 MB.
- scipy matters most. build123d does not limit it, and 2.0.0rc1 came out on 2026-12-20.
- The limit stays at 1,000 MB and stays a failure. The spec's figure holds, so there is no reason to
  raise it.

These bounds do not make the install smaller. The resolved versions, and so the 991.5 MB, are unchanged.

## What this does not cover

Python itself and the other 74 packages can still grow by more than the 8.5 MB left. cryptography is
left unbounded on purpose, because it needs security updates. If CI's size check fails, look at its list
of the ten largest packages first.

Installing without `--compile-bytecode` saves 88.9 MB; the first run is then slower. The plugin's `uvx`
start does not ask for bytecode.

## Raising a bound

Change it in `engine/pyproject.toml`, run `uv lock`, and read the size in CI's Linux package job before
merging. Asking build123d to make threejs-materials optional would save the most.
