"""One version for the engine, the wheel, `jig --version` and the plugin.

The source is `version` in engine/pyproject.toml. Everything else must agree with it:

- engine/src/jig/__init__.py  `__version__` (what `jig --version` prints)
- engine/uv.lock               the jig-cad entry
- plugin/.claude-plugin/plugin.json          `version`
- .claude-plugin/marketplace.json            the jig plugin's `version`
- the engine pin               with --tag: every `Jig@...#subdirectory=engine` a user or agent runs
                               (plugin/, README.md, docs/guide/, .github/) names that tag;
                               plugin/.mcp.json and the planner's engine.md must have one
- CHANGELOG.md                 with --tag: a `## [X.Y.Z] - YYYY-MM-DD` section exists

    python scripts/version.py                  # check (CI); exit 1 on any mismatch
    python scripts/version.py --tag v0.2.0     # also check a release tag (release workflow)
    python scripts/version.py --release        # the same, for the tag this version will get (release branch)
    python scripts/version.py --set 0.2.0      # write the new version everywhere (owner, before tagging)

Standard library only (Python 3.11+ for tomllib).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = ROOT / "engine" / "pyproject.toml"
INIT = ROOT / "engine" / "src" / "jig" / "__init__.py"
LOCK = ROOT / "engine" / "uv.lock"
PLUGIN = ROOT / "plugin" / ".claude-plugin" / "plugin.json"
MARKET = ROOT / ".claude-plugin" / "marketplace.json"
MCP = ROOT / "plugin" / ".mcp.json"
ENGINE_MD = ROOT / "plugin" / "skills" / "jig-planner" / "references" / "engine.md"
PIN_REQUIRED = (MCP, ENGINE_MD)  # start the engine: a missing pin would run whatever is on main
PIN_PLACES = ("plugin", "README.md", "docs/guide", ".github")  # not records: CHANGELOG.md, bench/
CHANGELOG = ROOT / "CHANGELOG.md"
DIST = "jig-cad"
SEMVER = re.compile(r"^\d+\.\d+\.\d+([.-]?(a|b|rc|dev)\d+)?$")
INIT_RE = re.compile(r'^__version__ = "([^"]+)"', re.MULTILINE)
LOCK_RE = re.compile(r'(\[\[package\]\]\nname = "' + DIST + r'"\nversion = ")([^"]+)(")')
JSON_VERSION_RE = re.compile(r'("version"\s*:\s*")[^"]+(")')
README = ROOT / "README.md"
README_RE = re.compile(r"\b([Vv]ersion )(\d+\.\d+\.\d+)")  # the number readers see
PIN_RE = re.compile(r"github\.com/amrbhimani/Jig@([^#\"}]+)#subdirectory=engine")


def pins() -> dict[Path, list[str]]:
    """Every file that pins the engine, with the refs it names. A required file is always listed."""
    out: dict[Path, list[str]] = {p: [] for p in PIN_REQUIRED}
    for place in PIN_PLACES:
        top = ROOT / place
        for path in sorted(top.rglob("*")) if top.is_dir() else [top]:
            if not path.is_file():
                continue
            try:
                found_here = PIN_RE.findall(path.read_text(encoding="utf-8"))
            except UnicodeDecodeError:
                continue  # a picture
            if found_here:
                out[path] = found_here
    return out


def source_version() -> str:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["version"]


def found() -> dict[str, str | None]:
    """Every place a version is written, with what it says (None when the file has none)."""
    out: dict[str, str | None] = {"engine/pyproject.toml": source_version()}
    m = INIT_RE.search(INIT.read_text(encoding="utf-8"))
    out["engine/src/jig/__init__.py"] = m.group(1) if m else None
    if m is None and "importlib.metadata" in INIT.read_text(encoding="utf-8"):
        out["engine/src/jig/__init__.py"] = "(read from the installed metadata)"
    m = LOCK_RE.search(LOCK.read_text(encoding="utf-8")) if LOCK.exists() else None
    out["engine/uv.lock"] = m.group(2) if m else None
    if PLUGIN.exists():
        out["plugin/.claude-plugin/plugin.json"] = json.loads(PLUGIN.read_text("utf-8")).get("version")
    if MARKET.exists():
        for p in json.loads(MARKET.read_text("utf-8")).get("plugins", []):
            if p.get("name") == "jig":
                out[".claude-plugin/marketplace.json"] = p.get("version")
    return out


def changelog_heading(v: str) -> str | None:
    if not CHANGELOG.exists():
        return None
    lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    return next((ln.strip() for ln in lines if ln.startswith(f"## [{v}]")), None)


def check(tag: str | None) -> list[str]:
    v = source_version()
    problems = []
    if not SEMVER.match(v):
        problems.append(f"engine/pyproject.toml version {v!r} is not X.Y.Z")
    for where, got in found().items():
        if got is None:
            problems.append(f"{where}: no version found (expected {v})")
        elif got != v and not got.startswith("(read from"):
            problems.append(f"{where}: {got} (expected {v})")
    if README.exists():
        for got in sorted({m[2] for m in README_RE.finditer(README.read_text("utf-8"))} - {v}):
            problems.append(f"README.md: says version {got} (expected {v})")
    if tag is not None:
        if tag != f"v{v}":
            problems.append(f"tag {tag} does not match the version: expected v{v}")
        for path, refs in pins().items():
            where = path.relative_to(ROOT).as_posix()
            if not refs:
                problems.append(f"{where}: no engine pin found (expected {tag})")
            elif wrong := sorted({ref for ref in refs if ref != tag}):
                problems.append(f"{where} pins the engine to {', '.join(wrong)}, not to the tag "
                                f"{tag}: users of this release would run a different engine")
        if not (heading := changelog_heading(v)):
            problems.append(f"CHANGELOG.md has no '## [{v}]' section")
        elif not re.fullmatch(r"## \[[^\]]+\] - \d{4}-\d{2}-\d{2}", heading):
            problems.append(f"CHANGELOG.md says '{heading}': give it the release date, "
                            f"'## [{v}] - YYYY-MM-DD'")
    return problems


def set_version(v: str) -> list[str]:
    if not SEMVER.match(v):
        raise SystemExit(f"{v!r} is not X.Y.Z")
    changed = []
    text = PYPROJECT.read_text(encoding="utf-8")
    new = re.sub(r'(?m)^(version = ")[^"]+(")', rf"\g<1>{v}\g<2>", text, count=1)
    if new != text:
        PYPROJECT.write_text(new, encoding="utf-8")
        changed.append("engine/pyproject.toml")
    text = INIT.read_text(encoding="utf-8")
    if INIT_RE.search(text):
        INIT.write_text(INIT_RE.sub(f'__version__ = "{v}"', text), encoding="utf-8")
        changed.append("engine/src/jig/__init__.py")
    if LOCK.exists():
        text = LOCK.read_text(encoding="utf-8")
        new = LOCK_RE.sub(rf"\g<1>{v}\g<3>", text)
        if new != text:
            LOCK.write_text(new, encoding="utf-8")
            changed.append("engine/uv.lock")
    for path in (PLUGIN, MARKET):  # one "version" each; edited as text, so the layout stays
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        new, n = JSON_VERSION_RE.subn(rf"\g<1>{v}\g<2>", text)
        if n != 1:
            raise SystemExit(f"{path.relative_to(ROOT).as_posix()}: expected one version, found {n}")
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed.append(path.relative_to(ROOT).as_posix())
    if README.exists():
        text = README.read_text(encoding="utf-8")
        new = README_RE.sub(rf"\g<1>{v}", text)
        if new != text:
            README.write_text(new, encoding="utf-8")
            changed.append("README.md")
    for path, refs in pins().items():
        if any(ref != f"v{v}" for ref in refs):
            text = path.read_text(encoding="utf-8")
            new = PIN_RE.sub(f"github.com/amrbhimani/Jig@v{v}#subdirectory=engine", text)
            path.write_text(new, encoding="utf-8")
            changed.append(f"{path.relative_to(ROOT).as_posix()} (engine pin)")
    return changed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--tag", help="also check a release tag, e.g. v0.2.0")
    g.add_argument("--release", action="store_true",
                   help="also check that everything is ready for this version's own tag")
    g.add_argument("--set", metavar="X.Y.Z", help="write this version everywhere")
    args = ap.parse_args(argv)
    if args.set:
        for c in set_version(args.set):
            print(f"set {args.set} in {c}")
        print(f"Now give CHANGELOG.md the heading '## [{args.set}] - YYYY-MM-DD' (docs/guide/releasing.md).")
        return 0
    if args.release:
        args.tag = f"v{source_version()}"
    for where, got in found().items():
        print(f"{got or '-':>12}  {where}")
    problems = check(args.tag)
    for p in problems:
        print("MISMATCH:", p)
    if not problems:
        print(f"OK: one version, {source_version()}" + (f", tag {args.tag}" if args.tag else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
