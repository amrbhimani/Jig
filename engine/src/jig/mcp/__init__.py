"""MCP server: every `jig` command as a tool, with the geometry kernel kept loaded.

Start it with `jig mcp` (stdio). Tools are made from the same argparse definitions the
command line uses, so a command another module adds later appears as a tool unchanged.

Public API:
    discover_tools(parser=None) -> list[ToolSpec]   one ToolSpec per leaf command (name, schema, argv)
    ToolSpec.argv(arguments) -> list[str]           tool arguments -> the equivalent `jig` argv
    Engine(...)                                     runs one command in-process; holds the warm caches
    Engine.call(spec, arguments) -> (dict, bool)    result JSON (compact, rounded) and is_error
    serve(...)                                      run the stdio server until the client closes it
"""

from jig.mcp.engine import Engine
from jig.mcp.tools import ToolSpec, discover_tools

__all__ = ["Engine", "ToolSpec", "discover_tools", "serve"]


def serve(**kwargs) -> None:
    from jig.mcp.server import serve as _serve

    _serve(**kwargs)
