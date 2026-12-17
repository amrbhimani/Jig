"""Print plates: parts turned to their print orientation, on the bed, apart, inside it."""

import numpy as np
import pytest

from jig.core import JigError
from jig.export import check_plate, export_plate, layout_plate, orientation_matrix, read_back
from jig.render import samples

EXAMPLES = __import__("pathlib").Path(__file__).resolve().parents[2] / "examples" / "parts"


@pytest.fixture(scope="module")
def bracket():
    return samples.bracket()


def test_orientation_matrix_maps_normal_down_and_x_along():
    r = orientation_matrix((0, 1, 0), (1, 0, 0))
    assert r @ np.array([0, 1, 0]) == pytest.approx([0, 0, -1])
    assert r @ np.array([1, 0, 0]) == pytest.approx([1, 0, 0])
    assert np.linalg.det(r) == pytest.approx(1.0)
    with pytest.raises(JigError) as e:
        orientation_matrix((0, 0, -1), (0, 0.5, 0.5))
    assert e.value.code == "bad_orientation"


@pytest.mark.parametrize("fmt", ["3mf", "step"])
def test_plate_round_trip(bracket, tmp_path, fmt):
    bed = (180, 180, 180)
    parts = [{"shape": bracket, "name": "Bracket", "copies": 3},
             # the wall's back face (y = +15 in the part frame) down on the bed
             {"shape": bracket, "name": "Bracket on its back",
              "print_orientation": {"bed_normal": (0, 1, 0)}}]
    r = export_plate(parts, tmp_path / f"plate.{fmt}", bed, spacing_mm=6)
    assert len(r["layout"]) == 4
    c = check_plate(r["path"], bed, 6)
    assert c["problems"] == []
    assert c["min_gap_mm"] >= 6 - 1e-3
    back = {b["name"]: b for b in read_back(r["path"])}
    tol = 1e-6 if fmt == "step" else 5e-3
    for b in back.values():
        assert b["volume_mm3"] == pytest.approx(bracket.volume, rel=tol)
    # flat on its base it stands 30 mm (its z); on its back it stands 30 mm (its y)
    lay = {e["name"]: e for e in r["layout"]}
    assert lay["Bracket #1"]["height_mm"] == pytest.approx(30)
    assert lay["Bracket on its back"]["height_mm"] == pytest.approx(30)
    lo = np.asarray(back["Bracket on its back"]["bbox_mm"][0])
    assert lo[2] == pytest.approx(0, abs=1e-6)


def test_plate_too_small_names_what_does_not_fit(bracket):
    with pytest.raises(JigError) as e:
        layout_plate([{"shape": bracket, "copies": 5}], (60, 60, 60))
    assert e.value.code == "plate_too_small"
    assert e.value.data["not_placed"]


def test_part_too_tall(bracket):
    with pytest.raises(JigError) as e:
        layout_plate([bracket], (200, 200, 20))
    assert e.value.code == "part_too_tall"
    assert e.value.data["height_mm"] == pytest.approx(30)


def test_quarter_turn_when_it_fits(bracket):
    # a 40 x 30 footprint on a 32 x 50 bed fits only turned
    lay = layout_plate([bracket], (36, 50, 50), spacing_mm=2)
    assert lay[0]["turned"]
    assert lay[0]["max_mm"][0] <= 36 and lay[0]["max_mm"][1] <= 50
    # a fixed bed_x forbids turning
    with pytest.raises(JigError):
        layout_plate([{"shape": bracket, "print_orientation": {"bed_normal": (0, 0, -1),
                                                               "bed_x": (1, 0, 0)}}],
                     (36, 50, 50), spacing_mm=2)


def test_part_file_on_plate(tmp_path):
    from jig.export.plate import _entries

    src = (EXAMPLES / "spacer.yaml").read_text(encoding="utf-8")
    f = tmp_path / "spacer.yaml"
    f.write_text(src + "\nprint_orientation: {bed_normal: [0, 0, 1]}\n", encoding="utf-8")
    e = _entries([str(f)])
    assert list(e[0]["bed_normal"]) == [0, 0, 1]
    r = export_plate([str(f)], tmp_path / "p.3mf", (100, 100, 100))
    assert check_plate(r["path"], (100, 100, 100))["problems"] == []


def test_print_time_estimate_matches_its_formula():
    """A 20 mm cube, 3 walls of 0.45 mm, 15 % infill, PETG at 12 mm3/s, 0.2 mm layers."""
    import build123d as bd

    from jig.export import estimate_print_time, print_rate_mm3_s

    cube = bd.Box(20, 20, 20, align=(bd.Align.MIN, bd.Align.MIN, bd.Align.MIN))
    r = estimate_print_time([{"name": "cube", "shape": cube}])
    shell = 6 * 400 * 1.35
    infill = (8000 - shell) * 0.15
    want_s = 360 + shell / 6 + infill / 12 + 100 * 4
    assert r["hours"] * 3600 == pytest.approx(want_s, rel=1e-6)
    assert r["layers_count"] == 100
    assert r["low_hours"] < r["hours"] < r["high_hours"]
    assert r["estimate"] is True
    assert print_rate_mm3_s("bambu_tpu_95a") == 3.0
    assert print_rate_mm3_s("bambu_petg_basic") == 12.0
    assert print_rate_mm3_s("Prusament PLA") == 15.0
    # more infill takes longer; a thin part is all shell
    assert estimate_print_time([{"shape": cube}], infill_percent=50)["hours"] > r["hours"]
    with pytest.raises(JigError):
        estimate_print_time([{"shape": cube}], layer_height_mm=0)


def test_plate_command_reports_the_estimate(tmp_path, capsys):
    from jig.cli import main

    out = tmp_path / "plate.3mf"
    assert main(["plate", str(EXAMPLES / "spacer.yaml") + "=2", "--bed-mm", "256", "256", "256",
                 "-o", str(out)]) == 0
    import json

    d = json.loads(capsys.readouterr().out)
    pt = d["print_time_estimate"]
    assert pt["low_hours"] < pt["hours"] < pt["high_hours"]
    assert "slicer" in pt["method"]


def test_plate_reads_the_part_files_print_orientation(tmp_path):
    """With no orientation given, the plate uses PartFile.print_orientation (validated by the part
    loader), from a .yaml path or from a build result; one given on the entry wins."""
    from jig.export.plate import _entries
    from jig.part import build

    src = (EXAMPLES / "spacer.yaml").read_text(encoding="utf-8")
    f = tmp_path / "spacer.yaml"
    f.write_text(src + "\nprint_orientation: {bed_normal: [1, 0, 0], bed_x: [0, 1, 0], reason: layer lines}\n",
                 encoding="utf-8")
    for entry in (str(f), build(f)):
        e = _entries([entry])[0]
        assert list(e["bed_normal"]) == [1, 0, 0] and list(e["bed_x"]) == [0, 1, 0] and e["fixed_x"]
    e = _entries([{"path": str(f), "print_orientation": {"bed_normal": (0, 0, 1)}}])[0]
    assert list(e["bed_normal"]) == [0, 0, 1] and e["bed_x"] is None
    plain = _entries([str(EXAMPLES / "spacer.yaml")])[0]
    assert list(plain["bed_normal"]) == [0, 0, -1]
