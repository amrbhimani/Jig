"""Drive `jig mcp` over stdio, as Claude Code does: list, build, rebuild, render, errors, progress."""

import json
import sys
import time
from pathlib import Path

import anyio
import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

BRACKET = Path(__file__).resolve().parents[2] / "examples" / "parts" / "motor-bracket.yaml"
BRACKET_VOLUME_MM3 = 8946.300956  # docs/decisions/001-part-format.md, Fusion and native agree


def _params(cwd) -> StdioServerParameters:
    # -I: the server's working folder must not shadow any module.
    return StdioServerParameters(command=sys.executable, args=["-I", "-m", "jig.cli", "mcp"], cwd=str(cwd))


def _json(result) -> dict:
    return json.loads(result.content[0].text)


def run(coro_fn, cwd):
    async def main():
        async with Client(_params(cwd), read_timeout_seconds=120) as client:
            return await coro_fn(client)

    return anyio.run(main)


@pytest.mark.slow
def test_build_rebuild_render_and_errors(tmp_path):
    timings = {}

    async def session(c):
        tools = {t.name: t for t in (await c.list_tools()).tools}
        assert {"build", "measure", "render", "export", "physics_run", "server_status"} <= set(tools)
        assert "mcp" not in tools
        assert tools["build"].input_schema["required"] == ["part"]

        # First build in a fresh server.
        t = time.perf_counter()
        r = await c.call_tool("build", {"part": str(BRACKET), "brep": "bracket.brep"})
        timings["first_build_s"] = time.perf_counter() - t
        assert not r.is_error, r.content[0].text
        first = _json(r)
        assert abs(first["volume_mm3"] - BRACKET_VOLUME_MM3) < 1e-3
        assert first["cached_features"] == 0

        # Same part, one parameter changed: only what follows it rebuilds.
        t = time.perf_counter()
        r = await c.call_tool("build", {"part": str(BRACKET), "set": ["corner_r=3"]})
        timings["rebuild_s"] = time.perf_counter() - t
        second = _json(r)
        assert not r.is_error
        assert second["cached_features"] == second["features"] - 1
        assert second["volume_mm3"] > first["volume_mm3"]  # smaller corner fillets keep more plastic
        assert second["params"]["corner_r"] == 3

        # Measure goes through the same warm cache.
        r = await c.call_tool("measure", {"file": str(BRACKET), "holes": True})
        assert not r.is_error and _json(r)["ok"]

        # Render the built part, with the pictures returned as images.
        r = await c.call_tool("render", {"file": "bracket.brep", "views": ["iso", "top"], "size": 256,
                                         "out": "renders", "include_images": True})
        assert not r.is_error, r.content[0].text
        out = _json(r)
        assert len(out["pictures"]) == 2
        assert all((tmp_path / p["path"]).is_file() for p in out["pictures"])
        images = [b for b in r.content if b.type == "image"]
        assert len(images) == 2 and images[0].mime_type == "image/png"

        # Errors are tool errors with the JigError JSON, and the server carries on.
        r = await c.call_tool("build", {"part": str(BRACKET), "set": ["no_such=1"]})
        assert r.is_error and _json(r)["error"]["code"] == "unknown_param"
        r = await c.call_tool("render", {"file": "missing.brep"})
        assert r.is_error and _json(r)["error"]["code"] == "file_not_found"
        r = await c.call_tool("build", {})
        assert r.is_error and _json(r)["error"]["code"] == "bad_arguments"
        r = await c.call_tool("render", {"file": "bracket.brep", "views": ["sideways"]})
        assert r.is_error and _json(r)["error"]["code"] == "bad_arguments"
        r = await c.call_tool("no_such_tool", {})
        assert r.is_error and _json(r)["error"]["code"] == "unknown_tool"
        (tmp_path / "bad.yaml").write_text("jig_part: 0\nname: x\nfeatures: [\n", encoding="utf-8")
        r = await c.call_tool("build", {"part": "bad.yaml"})
        assert r.is_error and _json(r)["ok"] is False

        r = await c.call_tool("build", {"part": str(BRACKET)})
        assert not r.is_error and _json(r)["cached_features"] == first["features"]

        status = _json(await c.call_tool("server_status", {}))
        assert status["failed_calls"] == 5  # the unknown tool never reaches the engine
        assert status["part_cache"]["limit"] == 256

    run(session, tmp_path)
    print("\nMCP timings:", {k: round(v, 3) for k, v in timings.items()})
    assert timings["rebuild_s"] < 1.0  # spec section 10


@pytest.mark.slow
def test_progress_is_reported(tmp_path):
    seen = []

    async def on_progress(progress, total, message):
        seen.append((progress, message))

    async def session(c):
        r = await c.call_tool("build", {"part": str(BRACKET)}, progress_callback=on_progress)
        assert not r.is_error

    run(session, tmp_path)
    assert seen and seen[0][1] == "build: started"
