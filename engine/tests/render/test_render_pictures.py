"""Every picture type: files exist, have the right size, are not blank and not clipped."""

import json
import os
import time
import xml.etree.ElementTree as ET

import numpy as np
import pytest
from PIL import Image

from jig.core import JigError
from jig.render import (
    before_after,
    closeup,
    find_holes,
    line_drawing,
    samples,
    scene_view,
    section_view,
    standard_views,
)
from jig.render.mesh import Mesh


@pytest.fixture(scope="module")
def bracket():
    return samples.bracket()


@pytest.fixture(scope="module")
def asm():
    return samples.assembly()


def ink_ratio(path) -> float:
    a = np.asarray(Image.open(path).convert("L"))
    return float((a < 245).mean())


def border_ink(path, px=6) -> float:
    a = np.asarray(Image.open(path).convert("L")) < 200
    edge = np.concatenate([a[:px].ravel(), a[-px:].ravel(), a[:, :px].ravel(),
                           a[:, -px:].ravel()])
    return float(edge.mean())


def test_standard_views(bracket, tmp_path):
    t = time.perf_counter()
    r = standard_views(bracket, tmp_path, name="b")
    elapsed = time.perf_counter() - t
    kinds = [p["kind"] for p in r["pictures"]]
    assert kinds == ["view"] * 4 + ["sheet"]
    for p in r["pictures"][:4]:
        assert Image.open(p["path"]).size == (1024, 1024)
        assert 0.1 < ink_ratio(p["path"]) < 0.8  # part fills the picture, not blank
        assert border_ink(p["path"]) < 0.01  # nothing clipped at the edges
    assert r["size_mm"] == pytest.approx([40, 30, 30])
    # Spec target is 2 s for three views; see docs/decisions/002. Shared CI runners vary too much
    # for a tight bound (one macOS run took 6.1 s), so CI only guards against a runaway.
    assert elapsed < (30.0 if os.environ.get("CI") else 4.0)


def test_flat_views_share_one_scale(bracket, tmp_path):
    r = standard_views(bracket, tmp_path, views=("front", "right"), sheet=False, name="s")
    widths = []
    for p in r["pictures"]:
        a = np.asarray(Image.open(p["path"]).convert("L"))[60:-140] < 245  # skip title, triad
        cols = np.flatnonzero(a.any(axis=0))
        widths.append(cols[-1] - cols[0])
    # front shows 40 mm across, right shows 30 mm across, at one scale
    assert widths[0] / widths[1] == pytest.approx(40 / 30, rel=0.03)


def test_scene_view_ghost_and_grey(asm, tmp_path):
    focus = [a for a in asm if a["name"] == "Bracket"]
    ctx = [a for a in asm if a["name"] != "Bracket"]
    for style in ("ghost", "grey"):
        r = scene_view(focus, ctx, tmp_path / f"scene_{style}.png", context_style=style)
        p = r["pictures"][0]["path"]
        assert Image.open(p).size == (1024, 1024)
        img = np.asarray(Image.open(p).convert("RGB")).astype(int)
        # the bracket's red is there
        red = (img[..., 0] > 150) & (img[..., 1] < 110) & (img[..., 2] < 110)
        assert red.mean() > 0.03
        assert r["context_parts"] == 7


def test_closeup_clearance(asm, tmp_path):
    r = closeup(asm, (4, 20, 34), 14, tmp_path / "c.png", focus=["Pulley", "Motor"],
                clearance=samples.PULLEY_MOTOR_GAP, caption="Pulley to motor")
    assert r["clearance_mm"] == pytest.approx(4.0)
    assert r["ghosted"] == []
    assert ink_ratio(r["pictures"][0]["path"]) > 0.3


def test_closeup_ghosts_what_hides_the_point(asm, tmp_path):
    # the shaft end in the left bearing block, seen from the front: the bracket stands in
    # front of it and is ghosted; the block holding the point is kept solid
    r = closeup(asm, (-50, 0, 30), 12, tmp_path / "hidden.png", view="front")
    assert r["ghosted"] == ["Bracket"]


def test_section_view(bracket, tmp_path):
    r = section_view(bracket, tmp_path / "sec.png", (0, 0, 0), (1, 0, 0))
    assert r["cut_faces"] == 1
    w, h = Image.open(r["pictures"][0]["path"]).size
    assert w > h > 700


def test_section_of_a_mesh_uses_clipping(tmp_path):
    from jig.render.mesh import tessellate

    m = tessellate(samples.bracket())
    r = section_view({"mesh": m, "name": "coarse"}, tmp_path / "sec_mesh.png", (0, 0, 0),
                     (1, 0, 0))
    assert r["cut_faces"] == 0
    assert ink_ratio(r["pictures"][0]["path"]) > 0.1


def test_section_that_removes_everything(bracket, tmp_path):
    with pytest.raises(JigError) as e:
        section_view(bracket, tmp_path / "x.png", (-100, 0, 0), (1, 0, 0))
    assert e.value.code == "section_empty"


def test_before_after(bracket, tmp_path):
    import build123d as bd

    after = bracket - bd.Pos(0, 12.5, 20) * bd.Rot(90, 0, 0) * bd.Cylinder(7, 5)
    r = before_after(bracket, after, tmp_path / "ba.png")
    w, h = Image.open(r["pictures"][0]["path"]).size
    assert w > 1.8 * 768 and h > 768


def test_find_holes_skips_fillets(bracket):
    holes = find_holes(bracket)
    assert [h["id"] for h in holes] == ["H1", "H2", "H3"]
    assert [round(h["diameter_mm"], 3) for h in holes] == [4.4, 8.0, 4.4]
    assert holes[0]["center_mm"] == pytest.approx([-12, -4, 2.5])
    assert holes[1]["depth_mm"] == pytest.approx(5)


def test_line_drawing_png_and_svg(bracket, tmp_path):
    top = next(f for f in bracket.faces() if abs(f.center().Z - 30) < 1e-6)
    r = line_drawing(bracket, tmp_path, name="b",
                     labels=[{"name": "Wall.top", "face": top},
                             {"name": "Base.front", "point": (0, -15, 2.5),
                              "normal": (0, -1, 0)}])
    pic = r["pictures"][0]
    assert Image.open(pic["path"]).size[0] == 1024
    root = ET.parse(pic["svg"]).getroot()
    texts = [t.text for t in root.iter("{http://www.w3.org/2000/svg}text")]
    for want in ("H1 dia 4.4", "H2 dia 8.0", "H3 dia 4.4", "Wall.top", "Base.front", "40.0"):
        assert want in texts
    assert r["labels"] >= 7


def test_line_drawing_accepts_given_hole_numbering(bracket, tmp_path):
    holes = [dict(h, id=f"M{i}") for i, h in enumerate(find_holes(bracket), 1)]
    r = line_drawing(bracket, tmp_path, name="m", holes=holes, svg=True, views=("top",))
    texts = [t.text for t in ET.parse(r["pictures"][0]["svg"]).getroot().iter(
        "{http://www.w3.org/2000/svg}text")]
    assert "M1 dia 4.4" in texts and "M3 dia 4.4" in texts


def test_line_drawing_needs_exact_geometry(tmp_path):
    m = Mesh(np.eye(3), [[0, 1, 2]])
    with pytest.raises(JigError) as e:
        line_drawing(m, tmp_path)
    assert e.value.code == "needs_exact_geometry"


def test_unknown_view(bracket, tmp_path):
    with pytest.raises(JigError) as e:
        standard_views(bracket, tmp_path, views=("sideways",))
    assert e.value.code == "unknown_view"


def test_placed_meshes(tmp_path):
    items = samples.robot_stress(unique=10, instances=60)
    r = standard_views(items, tmp_path, views=("iso",), sheet=False, name="robot")
    assert ink_ratio(r["pictures"][0]["path"]) > 0.05


def test_files_as_input(bracket, tmp_path):
    import build123d as bd

    bd.export_brep(bracket, str(tmp_path / "b.brep"))
    bd.export_step(bracket, str(tmp_path / "b.step"))
    for f in ("b.brep", "b.step"):
        r = standard_views(str(tmp_path / f), tmp_path / f.replace(".", "_"), views=("top",),
                           sheet=False)
        assert r["size_mm"] == pytest.approx([40, 30, 30])


def test_cli_render(bracket, tmp_path, capsys):
    import build123d as bd

    from jig.cli import main

    src = tmp_path / "bracket.brep"
    bd.export_brep(bracket, str(src))
    assert main(["render", str(src), "--out", str(tmp_path / "out"), "--views", "iso",
                 "drawing"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert [p["kind"] for p in out["pictures"]] == ["view", "drawing"]
    assert main(["render", str(tmp_path / "missing.step")]) == 1
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "file_not_found"
