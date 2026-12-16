"""A planner's sequence through one `jig mcp` server, as Claude Code drives it: load a snapshot,
audit with a focus, build a part, approve and check it against its brief, draw the picture set.
Run twice in the same server (cold, then warm), with the wall time of each step and the server's
peak memory printed. A long audit reports progress while it runs."""

from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import anyio
import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

pytestmark = pytest.mark.slow

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "briefs" / "transfer-fin"
HUB = "Transfer:1+Whip Hub:1"


@pytest.fixture(scope="module")
def clean_snapshot(tmp_path_factory) -> Path:
    from jig.testrobot.write import make_snapshot

    out = tmp_path_factory.getbasetemp() / "robots" / "clean"
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, faults=set())
    return out / "snapshot"


def _json(r) -> dict:
    return json.loads(r.content[0].text)


async def _sequence(c, work: Path, snap: Path, times: dict, tag: str):
    async def step(name, tool, args):
        t = time.perf_counter()
        r = await c.call_tool(tool, args)
        times[f"{tag}.{name}_s"] = time.perf_counter() - t
        assert not r.is_error, (name, r.content[0].text[:2000])
        return _json(r)

    info = await step("snapshot_info", "snapshot_info", {"dir": str(snap)})
    assert info["counts"]["occurrences"] > 50
    aud = await step("audit_focus", "audit", {"target": [str(snap)], "focus": [HUB], "out": str(work / f"audit-{tag}.json")})
    assert aud["counts"] == {"blocker": 0, "warning": 0, "note": 0}
    built = await step("build", "build", {"part": str(work / "parts" / "fin.yaml"), "brep": str(work / f"fin-{tag}.brep")})
    assert built["volume_mm3"] > 0
    await step("brief_freeze", "brief_freeze", {"brief": str(work / "brief.json"), "by": "user", "on": "2026-12-16"})
    chk = await step("check_with_pictures", "check", {"brief": str(work / "brief.json"), "parts": str(work / "parts"),
                                                       "snapshot": str(snap), "pictures": True,
                                                       "run_dir": str(work / f"run-{tag}")})
    assert chk["status"] == "pass", chk
    assert chk["pictures"] and all(Path(p).is_file() for p in chk["pictures"])
    return chk


def test_planner_sequence_in_one_process(tmp_path, clean_snapshot):
    work = tmp_path / "transfer-fin"
    shutil.copytree(EXAMPLE, work, ignore=shutil.ignore_patterns("*.lock.json", "versions", "run*"))
    times: dict = {}
    status = {}

    async def main():
        t0 = time.perf_counter()
        params = StdioServerParameters(command=sys.executable, args=["-I", "-m", "jig.cli", "mcp"], cwd=str(tmp_path))
        async with Client(params, read_timeout_seconds=900) as c:
            times["start_s"] = time.perf_counter() - t0
            t = time.perf_counter()
            await _sequence(c, work, clean_snapshot, times, "cold")
            times["cold_total_s"] = time.perf_counter() - t
            t = time.perf_counter()
            await _sequence(c, work, clean_snapshot, times, "warm")
            times["warm_total_s"] = time.perf_counter() - t
            status.update(_json(await c.call_tool("server_status", {})))

    anyio.run(main)
    assert status["snapshots"]["hits"] > 0  # the warm pass reused the loaded snapshot
    times["peak_memory_mb"] = status["peak_memory_mb"]
    times["warm_up_s"] = status["warm_up_s"]
    print("\nMCP planner sequence:", json.dumps({k: round(v, 2) if isinstance(v, float) else v for k, v in times.items()}))
    (tmp_path / "planner-times.json").write_text(json.dumps(times, indent=1), encoding="utf-8")
    # what the warm caches serve: the loaded snapshot and the part's feature results (the audit and
    # the check run their geometry again; their time depends on the machine's load)
    assert times["warm.snapshot_info_s"] < times["cold.snapshot_info_s"]
    assert times["warm.build_s"] <= times["cold.build_s"]


def test_a_long_audit_reports_progress(tmp_path, clean_snapshot):
    seen = []

    async def on_progress(progress, total, message):
        seen.append((progress, message))

    async def main():
        params = StdioServerParameters(command=sys.executable, args=["-I", "-m", "jig.cli", "mcp"], cwd=str(tmp_path))
        async with Client(params, read_timeout_seconds=900) as c:
            t = time.perf_counter()
            r = await c.call_tool("audit", {"target": [str(clean_snapshot)], "out": "report.json"}, progress_callback=on_progress)
            assert not r.is_error, r.content[0].text[:2000]
            return time.perf_counter() - t

    took = anyio.run(main)
    assert seen[0] == (0.0, "audit: started")
    running = [p for p, m in seen if m.startswith("audit: running")]
    from jig.mcp.server import HEARTBEAT_S

    assert took > 2 * HEARTBEAT_S  # a long call
    assert len(running) >= int(took / HEARTBEAT_S) - 2 and running == sorted(running) and running[-1] > HEARTBEAT_S
