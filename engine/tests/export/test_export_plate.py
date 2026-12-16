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

    src = (EXAMPLES / "spacer.yaml").read_text()
    f = tmp_path / "spacer.yaml"
    f.write_text(src + "\nprint_orientation: {bed_normal: [0, 0, 1]}\n")
    e = _entries([str(f)])
    assert list(e[0]["bed_normal"]) == [0, 0, 1]
    r = export_plate([str(f)], tmp_path / "p.3mf", (100, 100, 100))
    assert check_plate(r["path"], (100, 100, 100))["problems"] == []
