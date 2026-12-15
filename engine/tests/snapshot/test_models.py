import pytest
from pydantic import ValidationError

from jig.snapshot import transforms as tf
from jig.snapshot.models import (
    Component,
    Joint,
    Manifest,
    Occurrence,
    RotateDof,
    SlideDof,
    SourceDocument,
    Structure,
)


def manifest(**kw):
    base = {
        "robot_name": "r",
        "source_application": "test",
        "documents": [SourceDocument(key="root", name="Robot", version=3, is_root=True)],
        "imported_at": "2026-12-15T00:00:00Z",
        "importer": "test",
    }
    return Manifest(**{**base, **kw})


def test_manifest_defaults_and_root_document():
    m = manifest()
    assert (m.units.length, m.units.angle, m.units.mass, m.up_axis) == ("mm", "deg", "g", "+z")
    with pytest.raises(ValidationError):
        manifest(documents=[SourceDocument(key="a", name="A"), SourceDocument(key="b", name="B")])
    with pytest.raises(ValidationError):
        manifest(documents=[SourceDocument(key="a", name="A", is_root=True), SourceDocument(key="a", name="B")])


def test_extra_fields_rejected():
    with pytest.raises(ValidationError):
        manifest(colour="red")


def test_placement_checks():
    Occurrence(id="a:1", name="a:1", component="a", placement=tf.IDENTITY16)
    with pytest.raises(ValidationError):
        Occurrence(id="a:1", name="a", component="a", placement=[1.0] * 15)
    bad = list(tf.IDENTITY16)
    bad[12] = 1.0
    with pytest.raises(ValidationError):
        Occurrence(id="a:1", name="a", component="a", placement=bad)


def test_structure_references_and_order():
    c = Component(id="c", name="C")
    o1 = Occurrence(id="p:1", name="p", component="c", placement=tf.IDENTITY16)
    o2 = Occurrence(id="p:1+q:1", name="q", component="c", parent="p:1", placement=tf.IDENTITY16)
    Structure(components=[c], occurrences=[o1, o2])
    with pytest.raises(ValidationError):
        Structure(components=[c], occurrences=[o2, o1])  # child before parent
    with pytest.raises(ValidationError):
        Structure(components=[], occurrences=[o1])  # unknown component


def test_limits_are_explicit():
    RotateDof(axis=(0, 0, 1), origin_mm=(0, 0, 0), value_deg=0, limits="none")
    with pytest.raises(ValidationError):  # axes must be unit vectors
        RotateDof(axis=(0, 0, 2), origin_mm=(0, 0, 0), value_deg=0, limits="none")
    with pytest.raises(ValidationError):
        RotateDof(axis=(0, 0, 1), origin_mm=(0, 0, 0), value_deg=0, min_deg=0, max_deg=10, limits="none")
    with pytest.raises(ValidationError):
        SlideDof(axis=(0, 0, 1), value_mm=0, min_mm=10, max_mm=0, limits="both")
    SlideDof(axis=(0, 0, 1), value_mm=0, min_mm=0, limits="min_only")


def test_joint_dof_pattern():
    rot = RotateDof(axis=(0, 0, 1), origin_mm=(0, 0, 0), value_deg=0, limits="none")
    j = Joint(name="J", type="revolute", occurrence_one="a", occurrence_two="b", dofs=[rot])
    assert j.no_limits
    with pytest.raises(ValidationError):
        Joint(name="J", type="slider", occurrence_one="a", occurrence_two="b", dofs=[rot])
    with pytest.raises(ValidationError):
        Joint(name="J", type="rigid", occurrence_one="a", occurrence_two="b", dofs=[rot])
