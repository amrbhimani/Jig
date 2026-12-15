"""Every export is re-imported and compared with the source: volume and bounding box."""

import json
import zipfile

import numpy as np
import pytest

from jig.core import JigError
from jig.export import export, export_3mf, export_stl, read_back, round_trip
from jig.render import samples


@pytest.fixture(scope="module")
def bracket():
    return samples.bracket()


@pytest.fixture(scope="module")
def asm():
    return [(a["name"], a["shape"]) for a in samples.assembly()]


EXACT = {"step": 1e-7, "brep": 1e-9}
MESHED = {"stl": 5e-3, "3mf": 5e-3}


@pytest.mark.parametrize("fmt", ["step", "brep", "stl", "3mf"])
def test_round_trip_single(bracket, tmp_path, fmt):
    r = round_trip(bracket, tmp_path / f"b.{fmt}")
    c = r["check"]
    assert c["volume_error_ratio"] < {**EXACT, **MESHED}[fmt]
    # the bracket's extremes are flat faces, so even meshes keep the box exactly
    assert c["bbox_error_mm"] < 1e-5
    assert c["volume_mm3"] == pytest.approx(bracket.volume)


@pytest.mark.parametrize("fmt", ["step", "brep", "stl", "3mf"])
def test_round_trip_assembly(asm, tmp_path, fmt):
    r = round_trip(asm, tmp_path / f"a.{fmt}", tolerance_mm=0.01) if fmt in MESHED else \
        round_trip(asm, tmp_path / f"a.{fmt}")
    c = r["check"]
    assert c["volume_error_ratio"] < {**EXACT, **MESHED}[fmt]
    # curved extremes (pulley rim) sit within the mesh tolerance
    assert c["bbox_error_mm"] < (1e-5 if fmt in EXACT else 0.011)
    assert r["bodies"] == [n for n, _ in asm]


def test_step_keeps_names(asm, tmp_path):
    r = round_trip(asm, tmp_path / "a.step")
    assert r["check"]["names_back"] == [n for n, _ in asm]
    back = read_back(r["path"])
    for (name, shape), b in zip(asm, back):
        assert b["volume_mm3"] == pytest.approx(shape.volume, rel=1e-7), name


def test_3mf_one_object_per_body_in_mm(asm, tmp_path):
    r = export_3mf(asm, tmp_path / "a.3mf", tolerance_mm=0.02)
    assert r["objects"] == len(asm)
    back = read_back(r["path"])
    assert [b["name"] for b in back] == [n for n, _ in asm]
    assert all(b["unit_mm"] == 1.0 for b in back)
    for (name, shape), b in zip(asm, back):
        assert b["volume_mm3"] == pytest.approx(shape.volume, rel=5e-3), name
    with zipfile.ZipFile(r["path"]) as z:
        model = z.read("3D/3dmodel.model").decode()
    assert 'unit="millimeter"' in model
    assert r["triangles"] == sum(b["triangles"] for b in back)


def test_stl_triangle_count_and_tolerance(bracket, tmp_path):
    coarse = export_stl(bracket, tmp_path / "c.stl", tolerance_mm=0.2, angle_deg=30)
    fine = export_stl(bracket, tmp_path / "f.stl", tolerance_mm=0.005, angle_deg=5)
    assert fine["triangles"] > coarse["triangles"] > 100
    data = (tmp_path / "f.stl").read_bytes()
    n = int(np.frombuffer(data[80:84], "<u4")[0])
    assert n == fine["triangles"] and len(data) == 84 + 50 * n
    assert read_back(tmp_path / "f.stl")[0]["volume_mm3"] == pytest.approx(bracket.volume,
                                                                            rel=1e-3)


def test_named_inputs_and_paths(bracket, tmp_path):
    import build123d as bd

    bd.export_brep(bracket, str(tmp_path / "src.brep"))
    r = export(str(tmp_path / "src.brep"), tmp_path / "out.step")
    assert r["bodies"] == ["src"]
    r = export({"name": "Bracket", "shape": bracket}, tmp_path / "out2.3mf")
    assert r["bodies"] == ["Bracket"]
    assert read_back(r["path"])[0]["name"] == "Bracket"


def test_errors(bracket, tmp_path):
    with pytest.raises(JigError) as e:
        export(bracket, tmp_path / "x.obj")
    assert e.value.code == "unsupported_format"
    with pytest.raises(JigError) as e:
        export([], tmp_path / "x.step")
    assert e.value.code == "nothing_to_export"
    with pytest.raises(JigError) as e:
        export(tmp_path / "missing.brep", tmp_path / "x.step")
    assert e.value.code == "file_not_found"


def test_cli_export(bracket, tmp_path, capsys):
    import build123d as bd

    from jig.cli import main

    src = tmp_path / "bracket.step"
    bd.export_step(bracket, str(src))
    for fmt in ("step", "stl", "3mf", "brep"):
        out = tmp_path / f"o.{fmt}"
        assert main(["export", str(src), "--to", fmt, "-o", str(out)]) == 0
        r = json.loads(capsys.readouterr().out)
        assert r["ok"] and r["path"] == str(out)
        assert r["check"]["volume_error_ratio"] < 5e-3
        if fmt in ("stl", "3mf"):
            assert r["triangles"] > 0
    assert main(["export", str(src), "--to", "step"]) == 1  # would overwrite the input
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "same_file"
