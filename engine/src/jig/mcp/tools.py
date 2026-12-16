"""Turn the `jig` argparse tree into MCP tool definitions, and tool arguments back into argv.

Nothing here knows any command by name. A leaf parser (`jig build`, `jig physics run`)
becomes one tool named by its path with underscores (`build`, `physics_run`, `fusion_script`).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from typing import Any

from jig.core import JigError

# Commands that are not tools: the server itself.
EXCLUDED = {("mcp",)}

IMAGE_FLAG = "include_images"

RETURNS = (
    "Returns one compact JSON object, the same as `jig {cmd}` prints: lengths in mm, angles in "
    "degrees, mass in g, every number's unit in its key name. Pictures and geometry are written "
    "to files and returned as paths. On failure the result is a tool error holding "
    '{{"ok": false, "error": {{"code", "message", ...numbers needed to fix it}}}}.'
)


@dataclass
class Arg:
    dest: str
    kind: str  # positional | option | flag
    option: str | None  # the long option string, for options and flags
    schema: dict
    required: bool
    many: str | None = None  # None | "nargs" | "append"


@dataclass
class ToolSpec:
    name: str
    path: tuple[str, ...]  # argv words that select the command, e.g. ("physics", "run")
    description: str
    args: list[Arg] = field(default_factory=list)

    @property
    def command(self) -> str:
        return " ".join(self.path)

    def input_schema(self) -> dict:
        props: dict[str, Any] = {}
        required = []
        for a in self.args:
            props[a.dest] = a.schema
            if a.required:
                required.append(a.dest)
        if IMAGE_FLAG not in props:
            props[IMAGE_FLAG] = {
                "type": "boolean",
                "description": "also return the PNG pictures named in the result as images "
                "(default false: paths only)",
            }
        schema: dict[str, Any] = {"type": "object", "properties": props, "additionalProperties": False}
        if required:
            schema["required"] = required
        return schema

    def argv(self, arguments: dict | None) -> list[str]:
        """The `jig` argv for these tool arguments. Unknown or missing arguments are JigErrors."""
        arguments = dict(arguments or {})
        arguments.pop(IMAGE_FLAG, None)
        known = {a.dest for a in self.args}
        unknown = sorted(set(arguments) - known)
        if unknown:
            raise JigError("bad_arguments", f"{self.name}: unknown argument(s) {', '.join(unknown)}",
                           unknown=unknown, allowed=sorted(known))
        positional: list[str] = []
        options: list[str] = []
        for a in self.args:
            if a.dest not in arguments or arguments[a.dest] is None:
                if a.required:
                    raise JigError("bad_arguments", f"{self.name}: '{a.dest}' is required",
                                   missing=a.dest)
                continue
            v = arguments[a.dest]
            if a.kind == "flag":
                if v is True:
                    options.append(a.option)
                elif v is not False:
                    raise JigError("bad_arguments", f"{self.name}: '{a.dest}' must be true or false",
                                   argument=a.dest)
                continue
            values = v if isinstance(v, list) else [v]
            words = [_word(x) for x in values]
            if a.kind == "positional":
                positional += words
            elif a.many == "append":
                for w in words:
                    options.append(f"{a.option}={w}")
            elif a.many == "nargs":
                if words:
                    options.append(a.option)
                    options += words
            else:
                options.append(f"{a.option}={words[0]}")
        # "--" keeps a positional that starts with "-" from being read as an option.
        if any(p.startswith("-") for p in positional):
            return [*self.path, *options, "--", *positional]
        return [*self.path, *positional, *options]


def _word(x: Any) -> str:
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, (dict, list)):
        import json

        return json.dumps(x)
    return str(x)


def _json_type(action: argparse.Action) -> str:
    t = action.type
    if t is int:
        return "integer"
    if t is float:
        return "number"
    return "string"


def _arg(action: argparse.Action) -> Arg | None:
    if isinstance(action, (argparse._HelpAction, argparse._VersionAction, argparse._SubParsersAction)):
        return None
    if action.help == argparse.SUPPRESS:
        return None
    desc = (action.help or "").replace("%(default)s", str(action.default))
    if action.option_strings:
        longs = [o for o in action.option_strings if o.startswith("--")]
        option = longs[0] if longs else action.option_strings[0]
    else:
        option = None
    if isinstance(action, (argparse._StoreTrueAction, argparse._StoreFalseAction,
                           argparse._StoreConstAction)) and action.nargs == 0:
        schema = {"type": "boolean"}
        if desc:
            schema["description"] = desc
        return Arg(action.dest, "flag", option, schema, False)
    item: dict[str, Any] = {"type": _json_type(action)}
    if action.choices is not None:
        item["enum"] = list(action.choices)
    many = None
    if isinstance(action, argparse._AppendAction):
        many = "append"
    elif action.nargs in ("+", "*") or isinstance(action.nargs, int) and action.nargs > 1:
        many = "nargs"
    if many:
        schema = {"type": "array", "items": item}
        if action.nargs == "+" or many == "append" and action.required:
            schema["minItems"] = 1
    else:
        schema = item
    if (action.metavar and isinstance(action.metavar, str) and action.metavar not in desc
            and action.choices is None):
        desc = f"{desc} (form: {action.metavar})" if desc else f"form: {action.metavar}"
    if action.default not in (None, argparse.SUPPRESS) and not isinstance(action.default, list | tuple):
        schema["default"] = action.default
    elif isinstance(action.default, list | tuple) and action.default:
        schema["default"] = list(action.default)
    if desc:
        schema["description"] = desc
    if option is None:
        required = action.nargs not in ("?", "*")
        return Arg(action.dest, "positional", None, schema, required, many)
    return Arg(action.dest, "option", option, schema, bool(action.required), many)


def _walk(parser: argparse.ArgumentParser, path: tuple[str, ...], help_text: str, out: list[ToolSpec]):
    subs = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    if subs:
        sp = subs[0]
        helps = {ca.dest: ca.help or "" for ca in sp._choices_actions}
        seen = set()
        for name, child in sp.choices.items():
            if id(child) in seen:  # aliases
                continue
            seen.add(id(child))
            _walk(child, (*path, name), helps.get(name, ""), out)
        return
    if path in EXCLUDED or not path:
        return
    args = [a for a in (_arg(x) for x in parser._actions) if a is not None]
    cmd = " ".join(path)
    first = help_text.strip() or (parser.description or "").strip() or f"jig {cmd}"
    first = first[0].upper() + first[1:]
    parts = [first.rstrip(".") + "."]
    if parser.description and parser.description.strip() not in first:
        parts.append(parser.description.strip())
    parts.append(RETURNS.format(cmd=cmd))
    name = "_".join(p.replace("-", "_") for p in path)
    out.append(ToolSpec(name=name, path=path, description=" ".join(parts), args=args))


def discover_tools(parser: argparse.ArgumentParser | None = None) -> list[ToolSpec]:
    """One ToolSpec per leaf command of the `jig` command line, sorted by name."""
    if parser is None:
        from jig.cli import _build_parser

        parser = _build_parser()
    out: list[ToolSpec] = []
    _walk(parser, (), "", out)
    return sorted(out, key=lambda t: t.name)
