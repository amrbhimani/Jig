"""verify catches tampering, prepare works from STEP alone, and the CLI prints one JSON document."""

import json
import shutil

import pytest

from jig.cli import main
from jig.core import JigError
from jig.snapshot import store
from jig.snapshot.loader import load
from jig.snapshot.prepare import prepare
from jig.snapshot.verify import verify


def _copy(src, dst):
    shutil.copytree(src / "snapshot", dst)
    return dst


def test_verify_clean_robot(faulty_dir):
    r = verify(faulty_dir / "snapshot", source="both")
    assert r["ok"] and r["mismatch_count"] == 0 and r["checked"] > 0 and not r["unchecked"]


def test_verify_reports_every_disagreeing_part(faulty_dir, tmp_path):
    root = _copy(faulty_dir, tmp_path / "snap")
    st = store.read_structure(root)
    hood = next(c for c in st.components if c.id == "shooter-hood")
    plate = next(c for c in st.components if c.id == "turret-plate")
    hood.source.volume_mm3 *= 1.01
    hood.source.face_count += 1
    plate.source.bbox_max_mm = (plate.source.bbox_max_mm[0] + 0.5, *plate.source.bbox_max_mm[1:])
    store.write_json(root / store.STRUCTURE, st)
    r = verify(root)
    assert not r["ok"] and r["mismatch_count"] == 2
    by = {m["component"]: {c["what"] for c in m["checks"]} for m in r["mismatches"]}
    assert by == {"shooter-hood": {"volume_mm3", "face_count"}, "turret-plate": {"bbox_max_mm"}}


def test_prepare_from_step_only(clean_dir, tmp_path):
    root = _copy(clean_dir, tmp_path / "raw")
    shutil.rmtree(root / store.CACHE_DIR)
    shutil.rmtree(root / store.MESH_DIR)
    m = store.read_manifest(root)
    store.write_json(root / store.MANIFEST, m.model_copy(update={"stage": "raw"}))
    with pytest.raises(JigError) as e:
        load(root)
    assert e.value.code == "snapshot_not_prepared"
    r = prepare(root)
    assert r["issues"] == 0
    snap = load(root)
    ref = load(clean_dir / "snapshot")
    assert len(snap._vertices) == len(ref._vertices)
    assert verify(root)["ok"]


def test_not_a_snapshot(tmp_path):
    with pytest.raises(JigError) as e:
        load(tmp_path)
    assert e.value.code == "not_a_snapshot"
    with pytest.raises(JigError) as e:
        load(tmp_path / "nowhere")
    assert e.value.code == "snapshot_not_found"
    (tmp_path / "manifest.json").write_text('{"format": "something-else"}', encoding="utf-8")
    with pytest.raises(JigError) as e:
        load(tmp_path)
    assert e.value.code == "not_a_snapshot"


def _run(capsys, *argv):
    code = main(list(argv))
    out = capsys.readouterr().out
    assert out.count("\n") == 1, out  # one compact JSON document
    return code, json.loads(out)


def test_cli_info_verify_pose(faulty_dir, capsys):
    snap = str(faulty_dir / "snapshot")
    code, r = _run(capsys, "snapshot", "info", snap)
    assert code == 0 and r["ok"]
    assert r["unknowns"]["joints_without_limits"] == ["Turret"]
    assert r["unknowns"]["components_at_default_material"] == ["turret-cover"]
    code, r = _run(capsys, "snapshot", "verify", snap)
    assert code == 0 and r["ok"] and r["mismatch_count"] == 0
    code, r = _run(capsys, "snapshot", "pose", snap, "--joint", "Lift=100", "--joint", "Turret=90")
    assert code == 0 and r["changed_count"] == 8
    carriage = next(c for c in r["changed"] if c["occurrence"] == "Lift:1+Lift Carriage:1")
    assert carriage["placement"][11] == 100.0


def test_cli_errors_are_json(faulty_dir, capsys):
    code, r = _run(capsys, "snapshot", "pose", str(faulty_dir / "snapshot"), "--joint", "Lift=900")
    assert code != 0 and r["error"]["code"] == "joint_value_out_of_limits"
    code, r = _run(capsys, "snapshot", "pose", str(faulty_dir / "snapshot"), "--joint", "Lift")
    assert r["error"]["code"] == "bad_joint_value"


def test_prepare_in_worker_processes_matches_one_process(clean_dir, tmp_path, monkeypatch):
    import numpy as np

    from jig.snapshot import prepare as prep
    from jig.snapshot.prepare import prepare_workers

    monkeypatch.setattr(prep, "PARTS_PER_WORKER", 2)  # workers are replaced many times (this hung once)

    assert prepare_workers(3) == 1  # a few parts: no processes started
    out = {}
    for n in (1, 3):
        root = _copy(clean_dir, tmp_path / f"w{n}")
        shutil.rmtree(root / store.CACHE_DIR)
        shutil.rmtree(root / store.MESH_DIR)
        prepare(root, workers=n)
        out[n] = (np.load(root / store.MESH_VERTICES), np.load(root / store.MESH_TRIANGLES),
                  store.read_structure(root).model_dump(), [i.model_dump() for i in store.read_manifest(root).issues])
    assert np.array_equal(out[1][0], out[3][0]) and np.array_equal(out[1][1], out[3][1])
    assert out[1][2] == out[3][2] and out[1][3] == out[3][3]
