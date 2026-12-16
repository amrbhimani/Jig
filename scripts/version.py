"""One version for the engine, the wheel, `jig --version` and the plugin.

The source is `version` in engine/pyproject.toml. Everything else must agree with it:

- engine/src/jig/__init__.py  `__version__` (what `jig --version` prints)
- engine/uv.lock               the jig-cad entry
- plugin/.claude-plugin/plugin.json          `version`
- .claude-plugin/marketplace.json            the jig plugin's `version`
- plugin/.mcp.json             with --tag: the engine it starts is pinned to that tag
- CHANGELOG.md                 with --tag: a `## [X.Y.Z]` section exists

    python scripts/version.py                  # check (CI); exit 1 on any mismatch
    python scripts/version.py --tag v0.2.0     # also check a release tag (release workflow)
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
CHANGELOG = ROOT / "CHANGELOG.md"
DIST = "jig-cad"
SEMVER = re.compile(r"^\d+\.\d+\.\d+([.-]?(a|b|rc|dev)\d+)?$")
INIT_RE = re.compile(r'^__version__ = "([^"]+)"', re.MULTILINE)
LOCK_RE = re.compile(r'(\[\[package\]\]\nname = "' + DIST + r'"\nversion = ")([^"]+)(")')
PIN_RE = re.compile(r"github\.com/amrbhimani/Jig@([^#\"}]+)#subdirectory=engine")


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
    if tag is not None:
        if tag != f"v{v}":
            problems.append(f"tag {tag} does not match the version: expected v{v}")
        if MCP.exists():
            pins = PIN_RE.findall(MCP.read_text(encoding="utf-8"))
            if pins and any(p != tag for p in pins):
                problems.append(f"plugin/.mcp.json starts the engine at {pins}, not at the tag "
                                f"{tag}: users of this release would run a different engine")
        if not CHANGELOG.exists() or f"## [{v}]" not in CHANGELOG.read_text(encoding="utf-8"):
            problems.append(f"CHANGELOG.md has no '## [{v}]' section")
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
    for path, where in ((PLUGIN, None), (MARKET, "jig")):
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if where is None:
            data["version"] = v
        else:
            for p in data.get("plugins", []):
                if p.get("name") == where:
                    p["version"] = v
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        changed.append(str(path.relative_to(ROOT)))
    if MCP.exists():
        text = MCP.read_text(encoding="utf-8")
        new = PIN_RE.sub(f"github.com/amrbhimani/Jig@v{v}#subdirectory=engine", text)
        if new != text:
            MCP.write_text(new, encoding="utf-8")
            changed.append("plugin/.mcp.json")
    return changed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--tag", help="also check a release tag, e.g. v0.2.0")
    g.add_argument("--set", metavar="X.Y.Z", help="write this version everywhere")
    args = ap.parse_args(argv)
    if args.set:
        for c in set_version(args.set):
            print(f"set {args.set} in {c}")
        print("Now add a '## [" + args.set + "]' section to CHANGELOG.md (docs/guide/releasing.md).")
        return 0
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
