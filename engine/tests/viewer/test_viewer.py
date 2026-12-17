"""The viewer page, checked without a browser: one self-contained HTML file whose embedded
data decodes back to the snapshot's meshes and placements."""

import base64
import json
import re
import zlib

import numpy as np
import pytest

from jig.core import JigError
from jig.render import samples
from jig.viewer import view_part, view_snapshot
from jig.viewer.data import decode_mesh, joint_tree, part_scene, snapshot_scene, tree_placements


def read_page(path):
    text = path.read_text(encoding="utf-8")
    meta = json.loads(re.search(r'id="jig-meta">(.*?)</script>', text, re.DOTALL).group(1)
                      .replace("<\\/", "</"))
    raw = zlib.decompress(base64.b64decode(
        re.search(r'id="jig-data">(.*?)</script>', text, re.DOTALL).group(1)))
    return text, meta, raw


def test_page_is_self_contained(bench, tmp_path):
    r = view_snapshot(bench, tmp_path / "v.html")
    text, meta, raw = read_page(tmp_path / "v.html")
    assert r["bytes"] == (tmp_path / "v.html").stat().st_size
    assert meta["format"] == "jig-viewer" and meta["kind"] == "snapshot"
    assert len(raw) == meta["data_bytes"]
    # nothing fetched: no external script, style, image or fetch() of a URL
    assert not re.search(r'<(script|link|img)[^>]+(src|href)=', text)
    assert "http://" not in text and "https://" not in text
    assert "fetch(" not in text and "import(" not in text
    for needle in ("webgl2", "DecompressionStream", "jigViewer"):
        assert needle in text


def test_meshes_and_placements_match(bench, tmp_path):
    meta, raw = snapshot_scene(bench)
    saved = bench.placements(None)
    ids = [p.id for p in bench.iter_occurrences(None, geometry_only=True, include_hidden=True,
                                                exclude_tags=("reference",))]
    assert [i["id"] for i in meta["instances"]] == ids
    from jig.render.robot import component_mesh

    for inst in meta["instances"]:
        k = bench.graph.index[inst["id"]]
        m = np.asarray(inst["m"]).reshape(3, 4)
        assert np.allclose(m, saved[k][:3], atol=1e-5)
        rec = meta["meshes"][inst["mesh"]]
        v, t, e = decode_mesh(meta, raw, inst["mesh"])
        ref = component_mesh(bench, rec["component"])
        assert np.array_equal(t, ref.triangles)
        span = np.asarray(rec["span"])
        assert np.abs(v - ref.vertices).max() <= span.max() / 65535 + 1e-9
        assert e.size == 0 or e.max() < len(v)
    assert meta["bbox"][0][2] >= -1  # the floor mat (field) is not framed


def test_joint_tree_matches_snapshot_kinematics(bench):
    meta, _raw = snapshot_scene(bench)
    names = [j["name"] for j in meta["joints"]]
    assert "Swing" in names
    _roots, tree = joint_tree(bench.graph)
    for value in (-90.0, -20.0, 0.0, 45.0, 120.0):
        pose = {"Swing": value}
        ours = tree_placements(bench, tree, pose)
        ref = bench.placements(pose)
        for a, b in zip(ours, ref, strict=True):
            assert np.allclose(a, b, atol=1e-6)


def test_findings_become_markers(bench, tmp_path):
    rep = tmp_path / "report.json"
    arm = bench.find("Swing Arm")[0]
    pillar = bench.find("Stop Pillar")[0]
    rep.write_text(json.dumps({"findings": [
        {"id": "motion-0001", "severity": "error", "check": "motion", "summary": "arm hits",
         "parts": [arm, pillar], "pose": {"Swing": 20}},
        {"id": "x-1", "parts": ["no such part"]}]}), encoding="utf-8")
    meta, _ = snapshot_scene(bench, report=rep)
    assert [f["id"] for f in meta["findings"]] == ["motion-0001"]
    f = meta["findings"][0]
    assert f["pose"] == {"Swing": 20}
    assert len(f["at"]) == 3 and 0 < f["at"][2] < 200
    bad = tmp_path / "bad.json"
    bad.write_text("[]", encoding="utf-8")
    with pytest.raises(JigError) as e:
        snapshot_scene(bench, report=bad)
    assert e.value.code == "bad_report"


def test_unknown_joint_refused(bench):
    with pytest.raises(JigError) as e:
        snapshot_scene(bench, pose={"Nope": 1})
    assert e.value.code == "unknown_joint"


def test_part_page_has_holes_and_faces(tmp_path):
    shape = samples.bracket()
    meta, raw = part_scene(shape, "bracket")
    assert meta["kind"] == "part"
    assert [f["id"] for f in meta["faces"]] == [f"F{i + 1}" for i in range(len(shape.faces()))]
    assert meta["holes"] and all(h["id"].startswith("H") for h in meta["holes"])
    _v, t, _e = decode_mesh(meta, raw, 0)
    rec = meta["meshes"][0]
    off, n = rec["f"]
    fid = np.frombuffer(raw, dtype=np.uint16, count=n, offset=off)
    assert len(fid) == len(t) and fid.max() < len(meta["faces"])
    r = view_part(shape, tmp_path / "p.html", name="bracket")
    assert r["faces"] == len(meta["faces"]) and r["holes"] == [h["id"] for h in meta["holes"]]


def test_part_file_and_cli(tmp_path):
    from pathlib import Path

    from jig.cli import main

    part = Path(__file__).parents[2] / "examples" / "parts" / "spacer.yaml"
    out = tmp_path / "spacer.html"
    assert main(["view", str(part), "-o", str(out)]) == 0
    _text, meta, _raw = read_page(out)
    assert meta["kind"] == "part" and meta["faces"]


def test_snapshot_cli_with_pose(bench, tmp_path):
    from jig.cli import main

    out = tmp_path / "bench.html"
    assert main(["view", str(bench.root), "-o", str(out), "--pose", "Swing=30"]) == 0
    _text, meta, _raw = read_page(out)
    assert meta["pose"] == {"Swing": 30.0}
