"""Write docs/guide/commands.md from the `jig` command line's own help, so it cannot drift.

    cd engine && uv run python ../scripts/gen_commands.py           # rewrite the file
    cd engine && uv run python ../scripts/gen_commands.py --check   # CI: fail if it is stale

Runs in the engine's environment (it imports jig.cli). The help is rendered at a fixed width,
so the file is the same on every system.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs" / "guide" / "commands.md"
WIDTH = "100"

HEADER = """# Command reference

Every `jig` command and its options, taken from the command line's own help. Do not edit this
file by hand: it is written by `scripts/gen_commands.py`, and CI fails when it is out of date.
To refresh it, from `engine/`:

```bash
uv run python ../scripts/gen_commands.py
```

Every command prints one line of JSON. `"ok": true` means it worked; on a problem you get
`"ok": false` and an `error` with a `code`, a `message` and often a `fix` (see
[troubleshooting](troubleshooting.md)). Lengths are in mm, angles in degrees, masses in grams.
The same commands are tools of the MCP server (`jig mcp`), which is how Claude Code calls them.

"""


def _subparsers(parser: argparse.ArgumentParser):
    for action in parser._actions:  # argparse keeps no public list of sub-commands
        if isinstance(action, argparse._SubParsersAction):
            helps = {a.dest: a.help for a in action._choices_actions}
            seen = set()
            for name, sub in action.choices.items():
                if id(sub) in seen:  # aliases
                    continue
                seen.add(id(sub))
                yield name, helps.get(name), sub


def _section(path: list[str], helptext: str | None, parser: argparse.ArgumentParser, level: int):
    out = [f"{'#' * level} `{' '.join(path)}`", ""]
    if helptext:
        out += [helptext[0].upper() + helptext[1:] + ("" if helptext.endswith(".") else "."), ""]
    out += ["```text", parser.format_help().rstrip(), "```", ""]
    for name, h, sub in _subparsers(parser):
        out += _section(path + [name], h, sub, min(level + 1, 4))
    return out


def render() -> str:
    os.environ["COLUMNS"] = WIDTH
    from jig.cli import _build_parser

    parser = _build_parser()
    parser.prog = "jig"
    lines = [HEADER.rstrip(), "", "## Contents", ""]
    subs = list(_subparsers(parser))
    for name, h, _ in subs:
        lines.append(f"- [`jig {name}`](#jig-{name}): {h or ''}")
    lines += ["", "## `jig`", "", "```text", parser.format_help().rstrip(), "```", ""]
    for name, h, sub in subs:
        lines += _section(["jig", name], h, sub, 2)
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if the committed file is stale")
    args = ap.parse_args(argv)
    text = render()
    if args.check:
        old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if old.replace("\r\n", "\n") != text:
            print(f"{OUT.name} is out of date: run `uv run python ../scripts/gen_commands.py` in "
                  "engine/ and commit the result.")
            return 1
        print(f"{OUT.name} is up to date")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT} ({len(text.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
