"""Pictures of whole robots, grouped hole callouts, close-ups that see into solid, hidden
parts, and the presented-result picture set."""

import numpy as np
import pytest
from PIL import Image

from jig.core import JigError
from jig.render import (
    closeup,
    hole_patterns,
    picture_set,
    pose_strip,
    render_snapshot,
    samples,
    scene_view,
    snapshot_items,
)
from jig.render.annotate import wrap
from jig.render.labels import id_ranges
from jig.render.robot import parse_pose


def not_blank(path, min_ink=0.02):
    a = np.asarray(Image.open(path).convert("L"))
    return float((a < 245).mean()) > min_ink


# ---------------------------------------------------------------- hole groups


def grid(nx, ny, pitch, dia=4.4, start=1):
    hs = []
    for i in range(nx):
        for j in range(ny):
            hs.append({"id": f"H{start + len(hs)}", "diameter_mm": dia,
                       "center_mm": (i * pitch, j * pitch, 0.0), "axis": (0, 0, 1)})
    return hs


def test_id_ranges():
    assert id_ranges(["H1", "H2", "H3"]) == "H1 to H3"
    assert id_ranges(["H1", "H2", "H3", "H5", "H6", "H7", "H9"]) == "H1 to H3, H5 to H7, H9"
    assert id_ranges(["H4"]) == "H4"


def test_hole_patterns_grid_row_single():
    holes = grid(5, 3, 8.0) + [
        {"id": f"H{16 + k}", "diameter_mm": 3.2, "center_mm": (60 + 12 * k, 0, 0),
         "axis": (0, 0, 1)} for k in range(4)] + [
        {"id": "H20", "diameter_mm": 8.0, "center_mm": (-40, -40, 0), "axis": (0, 0, 1)}]
    groups = {g["kind"]: g for g in hole_patterns(holes)}
    g = groups["grid"]
    assert len(g["ids"]) == 15 and g["pitch_mm"] == pytest.approx(8.0)
    assert g["text"] == "H1 to H15: 15 x dia 4.4 on an 8 mm grid (5 x 3)"
    assert groups["row"]["text"].startswith("H16 to H19: 4 x dia 3.2")
    assert "12 mm" in groups["row"]["text"]
    assert groups["single"]["text"] == "H20 dia 8.0"


def test_wrap_keeps_every_word_when_it_fits():
    s = "Tightest clearance: 2.28 mm between Sensor bracket and REV Core Hex Motor, saved pose"
    lines = wrap(s, 300, 20)
    assert len(lines) > 1 and " ".join(lines) == s
    cut = wrap(s * 10, 300, 20, max_lines=2)
    assert len(cut) == 2 and cut[-1].endswith("...")


# ---------------------------------------------------------------- close-ups


def test_closeup_inside_solid_is_cut_and_labelled(tmp_path):
    import build123d as bd

    shell = bd.Box(120, 120, 120)  # surrounds the gap on every side
    a = bd.Pos(-8, 0, 0) * bd.Box(12, 20, 20)
    b = bd.Pos(8, 0, 0) * bd.Box(12, 20, 20)
    items = [{"shape": shell, "name": "Housing"}, {"shape": a, "name": "Gear A:1"},
             {"shape": b, "name": "Gear B:1"}]
    r = closeup(items, (0, 0, 0), 30, tmp_path / "c.png", focus=["Gear A:1", "Gear B:1"],
                clearance=((-2, 0, 0), (2, 0, 0)), size_px=512,
                caption="Gear A and Gear B are 4.0 mm apart; " * 3, inset=items)
    assert r["cut"] is True
    assert {"Gear A", "Gear B"} <= set(r["labels"])
    assert r["clearance_mm"] == pytest.approx(4.0)
    assert abs(np.dot(r["view_direction"], (1, 0, 0))) < 0.2  # square to the gap
    assert not_blank(r["pictures"][0]["path"])
    # never cut: the housing hides everything
    r2 = closeup(items, (0, 0, 0), 30, tmp_path / "c2.png", focus=["Gear A:1"],
                 clearance=((-2, 0, 0), (2, 0, 0)), size_px=256, cut="never", labels=False)
    assert r2["cut"] is False


def test_hidden_parts_hatched_and_named(tmp_path):
    import build123d as bd

    box = bd.Box(40, 40, 10)
    out = {}
    for hidden in (False, True):
        r = scene_view([{"shape": box, "name": "Deck", "hidden": hidden}], [],
                       tmp_path / f"h{hidden}.png", size_px=384)
        out[hidden] = np.asarray(Image.open(r["pictures"][0]["path"]).convert("L"), float)
    assert np.abs(out[True] - out[False]).mean() > 1.0  # stripes over the hidden part
    items = [{"shape": box, "name": "Deck (hidden)"}]
    from jig.render.items import as_items

    it = as_items(items)[0]
    assert it.hidden and it.short_name == "Deck"


# ---------------------------------------------------------------- whole robots


def test_parse_pose():
    assert parse_pose(["Lift=120", "Turret=-30.5"]) == {"Lift": 120.0, "Turret": -30.5}
    with pytest.raises(JigError):
        parse_pose(["Lift"])


def test_snapshot_items_legend(bench):
    items, info = snapshot_items(bench, {"Swing": 45}, color_by="subsystem")
    names = {it.short_name for it in items}
    assert "Floor Mat" not in names and "Swing Arm" in names
    assert info["drawn"] == len(items) and info["legend"]
    arm = next(it for it in items if it.short_name == "Swing Arm")
    assert arm.placement is not None


def test_render_snapshot_views_focus_near(bench, tmp_path):
    r = render_snapshot(bench, tmp_path, views=("iso", "front", "top"), pose={"Swing": 60},
                        color_by="subsystem", size_px=384)
    kinds = [p["kind"] for p in r["pictures"]]
    assert kinds.count("view") == 3 or len(r["pictures"]) >= 3
    for p in r["pictures"]:
        assert not_blank(p["path"])
    assert r["parts_drawn"] >= 7 and r["time_s"] < 30
    f = render_snapshot(bench, tmp_path, views=("iso",), focus=["Swing Arm"], size_px=384)
    assert len(f["pictures"]) == 1 and not_blank(f["pictures"][0]["path"])
    n = render_snapshot(bench, tmp_path, views=("auto",), near=(0, 0, 10, 30), size_px=384)
    assert n["parts_drawn"] >= 2
    with pytest.raises(JigError) as e:
        render_snapshot(bench, tmp_path, near=(5000, 5000, 5000, 1))
    assert e.value.code == "nothing_near"


def test_pose_strip(bench, tmp_path):
    r = pose_strip(bench, "Swing", tmp_path / "strip.png", values=[-90, 0, 90],
                   panel_px=256, view="top")
    img = Image.open(r["pictures"][0]["path"])
    assert img.width >= 3 * 256 and not_blank(r["pictures"][0]["path"])
    with pytest.raises(JigError) as e:
        pose_strip(bench, "Nope", tmp_path / "x.png")
    assert e.value.code == "unknown_joint"


def test_cli_snapshot(bench, tmp_path):
    from jig.cli import main

    assert main(["render", "--snapshot", str(bench.root), "--views", "iso", "--pose",
                 "Swing=30", "--out", str(tmp_path), "--size", "256"]) == 0
    assert list(tmp_path.glob("*.png"))


# ---------------------------------------------------------------- picture set


def test_picture_set(bench, tmp_path):
    import build123d as bd

    br = samples.bracket()
    P = np.eye(4)
    P[:3, 3] = (-60, -60, 10)  # on the base slab, clear of the arm
    placed = br.moved(bd.Location(bd.Vector(*P[:3, 3])))
    mast = bench.find("Mast")[0]
    d, p1, p2 = placed.distance_to_with_closest_points(bench.shape(mast))
    r = picture_set([{"shape": br, "name": "Sensor bracket", "placement": P}], tmp_path,
                    robot=bench, tightest={"points_mm": [tuple(p1), tuple(p2)],
                                           "clearance_mm": d,
                                           "parts": ["Sensor bracket", "Mast"]},
                    before={"Sensor bracket": bd.Box(40, 30, 5)}, size_px=384)
    kinds = [p["kind"] for p in r["pictures"]]
    assert kinds == ["parts", "in_place", "closeup_clearance", "before_after"]
    for p in r["pictures"]:
        assert not_blank(p["path"])
    assert r["sheet"] and not_blank(r["sheet"])
    with pytest.raises(JigError):
        picture_set([], tmp_path)


def test_sheet_shows_every_new_part(bench, tmp_path):
    """Two new parts: the phone sheet has each one's drawing, then in place (three tiles)."""
    import build123d as bd
    from PIL import Image

    P = np.eye(4)
    P[:3, 3] = (-60, -60, 10)
    Q = np.eye(4)
    Q[:3, 3] = (-60, 60, 10)
    r = picture_set([{"shape": samples.bracket(), "name": "Sensor bracket", "placement": P},
                     {"shape": bd.Box(30, 20, 3), "name": "Sensor plate", "placement": Q}],
                    tmp_path, robot=bench, size_px=256)
    assert [p["kind"] for p in r["pictures"]] == ["parts", "parts", "in_place"]
    w, h = Image.open(r["sheet"]).size
    assert (w // 640, h // 640) == (3, 1)


def test_sheet_layout(tmp_path):
    from PIL import Image

    from jig.render.present import sheet

    pngs = []
    for i in range(5):
        p = tmp_path / f"{i}.png"
        Image.new("RGB", (100, 80), (200, 30 * i, 0)).save(p)
        pngs.append(str(p))
    for n_parts, cols, rows in ((1, 3, 1), (2, 2, 2), (3, 3, 2)):
        keys = {"parts": [(f"P{i}", pngs[i]) for i in range(n_parts)], "in_place": pngs[3], "closeup": pngs[4]}
        w, h = Image.open(sheet(keys, tmp_path / f"s{n_parts}.png")).size
        assert (w // 640, h // 640) == (cols, rows), (n_parts, w, h)
    assert sheet({}, tmp_path / "none.png") is None


def test_drawing_groups_a_hole_grid(tmp_path):
    import build123d as bd

    from jig.render import line_drawing

    plate = bd.Box(60, 40, 4)
    for i in range(5):
        for j in range(3):
            plate -= bd.Pos(-16 + 8 * i, -8 + 8 * j, 0) * bd.Cylinder(2.2, 10)
    r = line_drawing(plate, tmp_path / "grid.png", size_px=768)
    texts = [g["text"] for g in r["hole_groups"]]
    assert texts == ["H1 to H15: 15 x dia 4.4 on an 8 mm grid (5 x 3)"]
    assert not_blank(r["pictures"][0]["path"], 0.01) if "pictures" in r else True


def test_snapshot_items_leave_out_removed_parts(bench):
    """A brief's removed or replaced parts (tagged "removed" in an overlay) are not drawn, even
    when the caller passes its own exclude_tags."""
    from jig.snapshot.overlay import Overlay

    items, _ = snapshot_items(bench)
    victim = next(it.ref for it in items if it.short_name == "Swing Arm")
    gone = Overlay(bench, [], removed={victim: "replaced"})
    for kw in ({}, {"exclude_tags": ()}, {"exclude_tags": ("field",)}):
        ids = {it.ref for it in snapshot_items(gone, **kw)[0]}
        assert victim not in ids and ids, kw


def test_superscripts_are_drawn_not_boxes():
    """The bundled font has no ³ or ²: they are drawn as small raised digits, so "mm³" differs
    from "mm" plus the font's missing-glyph box and is no wider than "mm3"."""
    from PIL import Image, ImageDraw

    from jig.render import annotate as an

    def ink(s, anchor="la"):
        im = Image.new("L", (200, 60), 0)
        an.text(ImageDraw.Draw(im), (100, 30), s, 24, fill=255, anchor=anchor, halo=False)
        a = np.asarray(im) > 0
        ys, xs = np.nonzero(a)
        return a, (xs.min(), ys.min(), xs.max(), ys.max())

    sup, box_sup = ink("12 mm³", "mm")
    _plain, box_plain = ink("12 mm3", "mm")
    tofu, _ = ink("12 mm\uffff", "mm")
    assert not np.array_equal(sup, tofu)
    assert box_sup[1] <= box_plain[1]  # the raised digit reaches at least as high
    assert an.text_size("12 mm³", 24)[0] < an.text_size("12 mm3", 24)[0]
    assert an.text_size("a²", 16)[0] > an.text_size("a", 16)[0]
    assert an._runs("mm³/s") == [("mm", False), ("3", True), ("/s", False)]
