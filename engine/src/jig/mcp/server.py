"""The stdio MCP server, on the official MCP Python SDK's low-level server.

The low-level server is used (not the decorator-based one) because the tools are not Python
functions: their names and input schemas are read from the `jig` argparse tree at start-up.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

import anyio
import mcp_types as types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

import jig
from jig.mcp.engine import Engine
from jig.mcp.tools import IMAGE_FLAG, discover_tools

log = logging.getLogger("jig.mcp")

STATUS_TOOL = "server_status"
HEARTBEAT_S = 2.0
MAX_IMAGES = 8
MAX_IMAGE_BYTES = 4 * 1024 * 1024
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}

INSTRUCTIONS = """Jig engine: build, measure, check and picture robot parts headlessly.
Every tool is one `jig` command and returns the same compact JSON. Units are in the key names
(mm, deg, g, N, N_m, MPa, s). Relative paths are read from the server's working folder: {cwd}.
Errors come back as tool errors with {{"ok": false, "error": {{"code", "message", ...}}}}.
Calls run one at a time; the geometry kernel and a build cache stay loaded, so a rebuild after a
parameter change is fast. Start with `build` on a part .yaml file. For goBILDA and REV parts,
`parts_lookup` gives the published dimensions of a part number (each with its source) and
`parts_check` compares a snapshot's bought parts with them."""


def _dumps(obj: Any) -> str:
    from jig.errors import finite

    return json.dumps(finite(obj), separators=(",", ":"), allow_nan=False)


def _image_paths(obj: Any, out: list[str]) -> list[str]:
    if isinstance(obj, str):
        if Path(obj).suffix.lower() in IMAGE_TYPES and obj not in out:
            out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            _image_paths(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _image_paths(v, out)
    return out


def _images(result: dict) -> list[types.ImageContent]:
    blocks = []
    for p in _image_paths(result, []):
        path = Path(p)
        if len(blocks) >= MAX_IMAGES:
            break
        try:
            if not path.is_file() or path.stat().st_size > MAX_IMAGE_BYTES:
                continue
            data = base64.b64encode(path.read_bytes()).decode("ascii")
        except OSError:
            continue
        blocks.append(types.ImageContent(data=data, mime_type=IMAGE_TYPES[path.suffix.lower()]))
    return blocks


def build_server(engine: Engine | None = None) -> tuple[Server, Engine]:
    engine = engine or Engine()
    specs = {s.name: s for s in discover_tools(engine.parser)}
    tools = [types.Tool(name=s.name, description=s.description, input_schema=s.input_schema())
             for s in specs.values()]
    tools.append(types.Tool(
        name=STATUS_TOOL,
        description="State of this Jig server: working folder, calls made, warm-up time, build-cache "
        "and snapshot-cache use against their limits, peak memory in MB. Answers at once, even "
        "while another call runs.",
        input_schema={"type": "object", "properties": {}, "additionalProperties": False}))

    async def list_tools(ctx, params) -> types.ListToolsResult:
        return types.ListToolsResult(tools=tools)

    async def call_tool(ctx, params: types.CallToolRequestParams) -> types.CallToolResult:
        name = params.name
        arguments = dict(params.arguments or {})
        if name == STATUS_TOOL:
            return types.CallToolResult(content=[types.TextContent(text=_dumps(engine.status()))])
        spec = specs.get(name)
        if spec is None:
            err = {"ok": False, "error": {"code": "unknown_tool", "message": f"no tool named {name!r}",
                                          "tools": sorted(specs)}}
            return types.CallToolResult(content=[types.TextContent(text=_dumps(err))], is_error=True)
        want_images = bool(arguments.get(IMAGE_FLAG))

        done = anyio.Event()
        t0 = time.perf_counter()

        async def heartbeat():
            # Progress where the client asked for it: a tick every HEARTBEAT_S while the call runs.
            await _progress(ctx, 0.0, f"{spec.command}: started")
            while not done.is_set():
                with anyio.move_on_after(HEARTBEAT_S):
                    await done.wait()
                if not done.is_set():
                    s = time.perf_counter() - t0
                    await _progress(ctx, s, f"{spec.command}: running, {s:.0f} s")

        result: dict = {}
        is_error = True
        async with anyio.create_task_group() as tg:
            tg.start_soon(heartbeat)
            try:
                result, is_error = await anyio.to_thread.run_sync(engine.call, spec, arguments,
                                                                  abandon_on_cancel=True)
            finally:
                done.set()
        content: list = [types.TextContent(text=_dumps(result))]
        if want_images and not is_error:
            content += _images(result)
        return types.CallToolResult(content=content, is_error=is_error)

    server = Server(
        "jig",
        version=jig.__version__,
        instructions=INSTRUCTIONS.format(cwd=os.getcwd()),
        on_list_tools=list_tools,
        on_call_tool=call_tool,
    )
    return server, engine


async def _progress(ctx, progress: float, message: str) -> None:
    try:
        await ctx.session.report_progress(progress, None, message)
    except Exception as err:  # noqa: BLE001  progress is best effort; never fail a call over it
        log.debug("progress not sent: %s", err)


def serve(*, warm_up: bool = True, max_features: int | None = None,
          max_snapshots: int | None = None) -> None:
    kw = {}
    if max_features is not None:
        kw["max_features"] = max_features
    if max_snapshots is not None:
        kw["max_snapshots"] = max_snapshots
    engine = Engine(**kw)
    server, engine = build_server(engine)
    if warm_up:
        # Load the kernel while the client is still connecting; the first call waits on the lock.
        threading.Thread(target=_safe_warm_up, args=(engine,), daemon=True).start()

    async def main():
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())

    anyio.run(main)


def _safe_warm_up(engine: Engine) -> None:
    try:
        engine.warm_up()
    except Exception:  # a broken kernel shows up as errors on the calls that need it
        log.exception("warm-up failed")
