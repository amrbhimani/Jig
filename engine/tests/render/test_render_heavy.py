"""Whole-robot pictures of a heavy synthetic robot (slow set): about 1,500 occurrences, many of them
repeats, and 9.5 M triangles drawn at full coarse-mesh detail (the test robot plus its filler rack,
meshed finer than usual). Catches a return to drawing every coarse-mesh triangle: the picture
meshes (jig.render.lod) must be used, and must make the three views much faster."""

import json
import subprocess
import sys

import pytest

from jig.render import lod

pytestmark = pytest.mark.slow

SCRIPT = r"""
import json, resource, sys, time
from jig.snapshot.loader import load
from jig.render import render_snapshot
s = load(sys.argv[1])
t = time.perf_counter()
r = render_snapshot(s, sys.argv[2], views=("iso", "front", "top"), sheet=False, exclude_tags=("removed",))
unit = 1e6 if sys.platform == "darwin" else 1e3
print(json.dumps({"s": time.perf_counter() - t, "parts": r["parts_drawn"],
                  "drawn": r["triangles_drawn_per_view"],
                  "peak_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / unit}))
"""


@pytest.fixture(scope="module")
def heavy(tmp_path_factory):
    from jig.snapshot.prepare import prepare
    from jig.testrobot.write import make_snapshot

    out = tmp_path_factory.mktemp("heavy")
    make_snapshot(out, faults=set(), scale=1500, unique=150)
    summary = prepare(out / "snapshot", mesh_tolerance_mm=0.05, mesh_angular_tolerance_deg=10)
    return out / "snapshot", summary


def _draw(snap, out) -> dict:
    res = subprocess.run([sys.executable, "-c", SCRIPT, str(snap), str(out)], capture_output=True,
                         text=True, check=True)
    return json.loads(res.stdout.strip().splitlines()[-1])


def test_heavy_robot_views_use_picture_meshes(heavy, tmp_path):
    snap, summary = heavy
    assert summary["triangles"] > 2_000_000 and summary["picture_meshes"]["components"] >= 150
    fast = _draw(snap, tmp_path / "fast")
    (snap / lod.INDEX).rename(snap / "index-off.json")  # as a snapshot prepared without them
    try:
        full = _draw(snap, tmp_path / "full")
    finally:
        (snap / "index-off.json").rename(snap / lod.INDEX)
    print(f"\nheavy robot, three views: {fast['s']:.2f} s, {fast['drawn']:,} triangles, "
          f"{fast['peak_mb']:.0f} MB; without picture meshes {full['s']:.2f} s, "
          f"{full['drawn']:,} triangles, {full['peak_mb']:.0f} MB")
    assert fast["parts"] == full["parts"] > 1400
    assert full["drawn"] > 8_000_000
    assert fast["drawn"] < 0.4 * full["drawn"]
    assert fast["s"] < 0.5 * full["s"]
    assert fast["peak_mb"] < 4096
