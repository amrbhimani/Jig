"""Decision 012: a part translated from another kernel whose volume differs by more than 0.01 % but
at most 0.1 % is a kernel-difference note, not a mismatch; above 0.1 % it stays a mismatch, and
Jig's own geometry keeps the 0.01 % of G8. Synthetic: the test robot with its recorded numbers moved."""

import shutil

import pytest

from jig.snapshot import store
from jig.snapshot.verify import verify


def _robot(clean_dir, tmp_path, application, scale, part="turret-plate"):
    root = tmp_path / "snap"
    shutil.copytree(clean_dir / "snapshot", root)
    m = store.read_manifest(root)
    store.write_json(root / store.MANIFEST, m.model_copy(update={"source_application": application}))
    st = store.read_structure(root)
    comp = next(c for c in st.components if c.id == part)
    comp.source.volume_mm3 *= scale
    store.write_json(root / store.STRUCTURE, st)
    return root


@pytest.mark.parametrize("application, scale, mismatch, note", [
    ("Autodesk Fusion", 1.0003, False, True),   # 0.03 %, the real robot's median: a note
    ("Autodesk Fusion", 0.9991, False, True),   # 0.09 % under: a note
    ("Autodesk Fusion", 1.0012, True, False),   # 0.12 %, the 20-tooth gear's figure: still a mismatch
    ("jig.testrobot", 1.0003, True, False),     # Jig's own geometry: 0.01 % (G8)
    ("Autodesk Fusion", 1.00005, False, False),  # inside 0.01 %: a plain pass
])
def test_kernel_band(clean_dir, tmp_path, application, scale, mismatch, note):
    r = verify(_robot(clean_dir, tmp_path, application, scale))
    assert (r["mismatch_count"] == 1) is mismatch
    assert bool(r["kernel_difference"]) is note
    assert r["ok"] is not mismatch
    assert r["translated"] is (application != "jig.testrobot")
    if note:
        k = r["kernel_difference"][0]
        assert k["component"] == "turret-plate"
        assert k["volume_rel_diff"] == pytest.approx(abs(1 - 1 / scale), rel=0.05)
    if mismatch:
        assert [c["what"] for c in r["mismatches"][0]["checks"]] == ["volume_mm3"]


def test_kernel_band_never_hides_another_failure(clean_dir, tmp_path):
    """A box that is off stays a mismatch; only the volume inside the band becomes the note."""
    root = _robot(clean_dir, tmp_path, "Autodesk Fusion", 1.0005)
    st = store.read_structure(root)
    comp = next(c for c in st.components if c.id == "turret-plate")
    comp.source.bbox_max_mm = (comp.source.bbox_max_mm[0] + 0.5, *comp.source.bbox_max_mm[1:])
    store.write_json(root / store.STRUCTURE, st)
    r = verify(root)
    assert r["mismatch_count"] == 1 and [c["what"] for c in r["mismatches"][0]["checks"]] == ["bbox_max_mm"]
    assert [k["component"] for k in r["kernel_difference"]] == ["turret-plate"]
    assert r["tolerances"]["kernel_volume_rel_ratio"] == 0.001
