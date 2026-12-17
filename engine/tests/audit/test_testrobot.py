"""The audit on the generated test robot, scored against its ground truth: the faulty robot (every
fault found, numbers within the scorer's tolerances, nothing extra), the clean robot (no blocker,
warning or unknown) and each fault switched on alone (found on its own).

The clean robot is not quite clean: each surgical-tubing whip's flat end corner reaches 45.11 mm
from its shaft (sqrt(45² + 3.175²)) and passes 4.89 mm from the hidden deck, under the preferred
5 mm, so the audit reports two clearance notes. That is a real property of the test robot (its
ground truth's clean claim of at least 5 mm is wrong), reported upstream, not filtered here."""

import pytest

from jig import audit
from jig.snapshot.loader import load
from jig.testrobot.robot import FAULTS

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def clean_report(clean_dir):
    return audit.run(load(clean_dir / "snapshot"))


def test_faulty_robot(faulty_dir):
    r = audit.run(load(faulty_dir / "snapshot"))
    s = audit.score(r, faulty_dir / "ground-truth.json")
    assert s["missed"] == []
    assert [m for m in s["matches"] if not m["numbers_agree"]] == []
    assert s["extra_findings"] == [] and s["extra_unknowns"] == []
    assert s["ok"]


def test_clean_robot(clean_report, clean_dir):
    r = clean_report
    assert r.counts()["blocker"] == 0 and r.counts()["warning"] == 0
    assert r.unknowns == []
    for f in r.findings:  # only clearance notes, above the floor and below the preferred clearance
        assert f["check"] == "clearance" and f["severity"] == "note", f["summary"]
        assert 3.0 <= f["numbers"]["clearance_mm"] < 5.0
    s = audit.score(r, clean_dir / "ground-truth.json")
    assert s["faults"] == 0 and s["missed"] == []


@pytest.mark.parametrize("fault", sorted(FAULTS))
def test_each_fault_alone(fault, tmp_path_factory, clean_report):
    from jig.testrobot.write import make_snapshot

    d = tmp_path_factory.getbasetemp() / "robots" / f"single-{fault}"
    if not (d / "ground-truth.json").is_file():
        make_snapshot(d, faults={fault})
    r = audit.run(load(d / "snapshot"))
    s = audit.score(r, d / "ground-truth.json")
    assert s["found"] == 1 and s["missed"] == []
    assert s["matches"][0]["numbers_agree"], s["matches"][0]["mismatches"]
    clean_notes = {f["summary"] for f in clean_report.findings}
    assert {e["summary"] for e in s["extra_findings"]} <= clean_notes
    assert s["extra_unknowns"] == []


def test_import_notes_are_not_read_failures(clean_dir, tmp_path):
    """Import issues that are facts about the CAD are worded as such; ones already dealt with are not
    unknowns; read failures keep "could not read everything"."""
    import shutil

    from jig.snapshot import store
    from jig.snapshot.models import ImportIssue

    root = tmp_path / "robot"
    shutil.copytree(clean_dir / "snapshot", root)
    m = store.read_manifest(root)
    m.issues = [
        ImportIssue(code="linked_out_of_date", message="linked document 'Arm': v4 used, v6 is the latest"),
        ImportIssue(code="child_geometry_removed", message="kept the 1 solid that is this component's own"),
        ImportIssue(code="geometry_unreadable", message="the file is damaged"),
        ImportIssue(code="joint_no_limits", message="rotation: limits none", joint="Turret"),
    ]
    store.write_json(root / store.MANIFEST, m)
    r = audit.run(load(root), checks=["unknowns"])
    texts = sorted(u["summary"] for u in r.unknowns if u.get("reason") in ("linked_out_of_date", "geometry_unreadable", "joint_no_limits", "child_geometry_removed"))
    assert texts == ["From the import: linked document 'Arm': v4 used, v6 is the latest",
                     "The import could not read everything: the file is damaged"]
