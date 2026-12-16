"""Time the MCP server over stdio: start, first build, and one-parameter rebuilds.

Not a test (pytest does not collect it). Run from engine/:

    uv run python tests/mcp/timing.py examples/parts/motor-bracket.yaml [extra `jig mcp` args]

Each rebuild changes one parameter to a fresh value, after a build at the defaults, so every
timing is a real change and not a cache hit.
"""

import json
import sys
import tempfile
import time
from pathlib import Path

import anyio
from mcp import Client
from mcp.client.stdio import StdioServerParameters

PARAMS = [("corner_r", 3), ("tab_h", 26), ("hole_d", 5), ("plate_t", 5)]


async def main(part: str, extra: list[str]) -> None:
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as cwd:
        server = StdioServerParameters(
            command=sys.executable, args=["-I", "-m", "jig.cli", "mcp", *extra], cwd=cwd
        )
        async with Client(server) as client:
            t1 = time.perf_counter()
            print("start+initialize_s", round(t1 - t0, 3))
            await client.call_tool("build", {"part": part})
            print("first_build_s", round(time.perf_counter() - t1, 3))
            for name, base in PARAMS:
                times = []
                for rep in range(3):
                    await client.call_tool("build", {"part": part})
                    t = time.perf_counter()
                    result = await client.call_tool(
                        "build", {"part": part, "set": [f"{name}={base + 0.1 * rep}"]}
                    )
                    times.append(time.perf_counter() - t)
                out = json.loads(result.content[0].text)
                print(
                    name,
                    "times_s",
                    [round(x, 3) for x in times],
                    "cached",
                    out["cached_features"],
                    "/",
                    out["features"],
                )
            t = time.perf_counter()
            await client.call_tool("build", {"part": part})
            print("all_cached_s", round(time.perf_counter() - t, 4))
            status = await client.call_tool("server_status", {})
            print("peak_memory_mb", json.loads(status.content[0].text)["peak_memory_mb"])


if __name__ == "__main__":
    anyio.run(main, str(Path(sys.argv[1]).resolve()), sys.argv[2:])
