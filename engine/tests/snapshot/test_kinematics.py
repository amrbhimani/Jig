"""Forward kinematics on hand-made assemblies, checked against hand-computed placements."""

import numpy as np
import pytest

from jig.core import JigError
from jig.snapshot import transforms as tf
from jig.snapshot.kinematics import KinematicGraph
from jig.snapshot.models import Joint, Occurrence, RigidGroup, RotateDof, SlideDof

I16 = tf.IDENTITY16


def occ(id_, parent=None, placement=None, grounded=False):
    return Occurrence(id=id_, name=id_, component="c", parent=parent, placement=placement or I16, grounded=grounded)


def revolute(name, one, two, axis, origin, lo=-180.0, hi=180.0):
    lim = "both" if lo is not None and hi is not None else "none"
    dof = RotateDof(axis=axis, origin_mm=origin, value_deg=0.0, min_deg=lo, max_deg=hi, limits=lim)
    return Joint(name=name, type="revolute", occurrence_one=one, occurrence_two=two, dofs=[dof])


def slider(name, one, two, axis, lo=0.0, hi=100.0):
    dof = SlideDof(axis=axis, value_mm=0.0, min_mm=lo, max_mm=hi, limits="both")
    return Joint(name=name, type="slider", occurrence_one=one, occurrence_two=two, dofs=[dof])


def rigid(name, one, two):
    return Joint(name=name, type="rigid", occurrence_one=one, occurrence_two=two)


def place(g, pose):
    saved = [tf.to_matrix(o.placement) for o in g.occurrences]
    return dict(zip([o.id for o in g.occurrences], g.placements(saved, pose)))


def arm_robot():
    """base (grounded) -> shoulder revolute about z through (100,0,0) -> upper arm
    -> elbow revolute about z through (300,0,0) -> forearm; a screw is a child of the upper arm;
    a bracket is a child of the base occurrence but sits on the slide joint."""
    occs = [
        occ("base", grounded=True),
        occ("upper"),
        occ("upper:screw", parent="upper", placement=tf.to_flat(tf.translation(200, 0, 0))),
        occ("fore", placement=tf.to_flat(tf.translation(300, 0, 0))),
        occ("base:carriage", parent="base"),
    ]
    joints = [
        revolute("Shoulder", "upper", "base", (0, 0, 1), (100, 0, 0)),
        revolute("Elbow", "fore", "upper", (0, 0, 1), (300, 0, 0), lo=-90, hi=90),
        slider("Lift", "base:carriage", "base", (0, 0, 1)),
    ]
    return KinematicGraph(occs, joints, [])


def test_nested_revolutes_hand_computed():
    g = arm_robot()
    p = place(g, {"Shoulder": 90, "Elbow": 90})
    # Shoulder 90 about z through (100,0,0): (x,y) -> (100 - y, x - 100)
    # screw at (200,0,0) -> (100, 100, 0), rotated by 90
    want_screw = np.array([[0, -1, 0, 100], [1, 0, 0, 100], [0, 0, 1, 0], [0, 0, 0, 1.0]])
    assert np.allclose(p["upper:screw"], want_screw)
    # forearm origin (300,0,0): elbow 90 about (300,0,0) leaves it; shoulder takes it to (100,200,0);
    # total rotation 180
    want_fore = np.array([[-1, 0, 0, 100], [0, -1, 0, 200], [0, 0, 1, 0], [0, 0, 0, 1.0]])
    assert np.allclose(p["fore"], want_fore)
    assert np.allclose(p["base"], np.eye(4))


def test_child_occurrence_is_carried_unless_jointed():
    g = arm_robot()
    assert g.moved_by("Shoulder") == ["upper", "upper:screw", "fore"]
    assert g.moved_by("Elbow") == ["fore"]
    assert g.moved_by("Lift") == ["base:carriage"]  # its own joint frees it from its parent
    p = place(g, {"Lift": 40})
    assert np.allclose(p["base:carriage"], tf.translation(0, 0, 40))
    assert np.allclose(p["upper"], np.eye(4))


def test_absolute_values_from_saved_value():
    occs = [occ("a", grounded=True), occ("b")]
    dof = RotateDof(axis=(1, 0, 0), origin_mm=(0, 0, 0), value_deg=30.0, min_deg=0, max_deg=90, limits="both")
    j = Joint(name="J", type="revolute", occurrence_one="b", occurrence_two="a", dofs=[dof])
    g = KinematicGraph(occs, [j], [])
    assert np.allclose(place(g, {"J": 30})["b"], np.eye(4))
    assert np.allclose(place(g, {"J": 90})["b"], tf.rot_x(60))


def test_out_of_limits_and_unknown_joint():
    g = arm_robot()
    with pytest.raises(JigError) as e:
        place(g, {"Elbow": 91})
    assert e.value.code == "joint_value_out_of_limits"
    with pytest.raises(JigError) as e:
        place(g, {"Wrist": 1})
    assert e.value.code == "unknown_joint"


def test_ground_side_stays_put():
    # occurrence_one grounded: occurrence_two moves, the other way round
    occs = [occ("frame", grounded=True), occ("wheel")]
    g = KinematicGraph(occs, [revolute("Axle", "frame", "wheel", (0, 0, 1), (0, 0, 0))], [])
    assert g.moved_by("Axle") == ["wheel"]
    p = place(g, {"Axle": 90})
    assert np.allclose(p["frame"], np.eye(4))
    assert np.allclose(p["wheel"], tf.rot_z(-90))


def test_without_ground_occurrence_two_stays():
    occs = [occ("a"), occ("b")]
    g = KinematicGraph(occs, [revolute("J", "a", "b", (0, 0, 1), (0, 0, 0))], [])
    assert g.moved_by("J") == ["a"]


def test_rigid_joints_and_groups_make_links():
    occs = [occ("frame", grounded=True), occ("plate"), occ("arm"), occ("roller")]
    joints = [rigid("Plate", "plate", "frame"), revolute("Pivot", "arm", "plate", (1, 0, 0), (0, 0, 0))]
    g = KinematicGraph(occs, joints, [RigidGroup(name="Arm", occurrences=["arm", "roller"])])
    assert g.moved_by("Pivot") == ["arm", "roller"]
    assert g.link_index("plate") == g.link_index("frame")


def test_closed_loop():
    # four-bar: ground - crank - coupler - rocker - ground
    occs = [occ("g", grounded=True), occ("crank"), occ("coupler"), occ("rocker")]
    joints = [
        revolute("A", "crank", "g", (0, 0, 1), (0, 0, 0)),
        revolute("B", "coupler", "crank", (0, 0, 1), (50, 0, 0)),
        revolute("C", "rocker", "coupler", (0, 0, 1), (50, 100, 0)),
        revolute("D", "rocker", "g", (0, 0, 1), (0, 100, 0)),
    ]
    g = KinematicGraph(occs, joints, [])
    with pytest.raises(JigError) as e:
        g.moved_by("A")
    assert e.value.code == "closed_loop"
    with pytest.raises(JigError) as e:
        place(g, {"A": 10})
    assert e.value.code == "closed_loop"
    assert np.allclose(place(g, {"A": 0})["crank"], np.eye(4))


def test_multi_dof_needs_named_values():
    occs = [occ("a", grounded=True), occ("b")]
    dofs = [
        RotateDof(axis=(0, 0, 1), origin_mm=(0, 0, 0), value_deg=0, limits="none"),
        SlideDof(axis=(0, 0, 1), value_mm=0, min_mm=0, max_mm=10, limits="both"),
    ]
    g = KinematicGraph(occs, [Joint(name="Cyl", type="cylindrical", occurrence_one="b", occurrence_two="a", dofs=dofs)], [])
    with pytest.raises(JigError) as e:
        place(g, {"Cyl": 5})
    assert e.value.code == "joint_needs_named_values"
    p = place(g, {"Cyl": {"rotation": 90, "slide": 5}})
    assert np.allclose(p["b"], tf.compose(tf.translation(0, 0, 5), tf.rot_z(90)))


def test_suppressed_joint_is_ignored():
    occs = [occ("a", grounded=True), occ("b", parent="a")]
    j = revolute("J", "b", "a", (0, 0, 1), (0, 0, 0)).model_copy(update={"suppressed": True})
    g = KinematicGraph(occs, [j], [])
    with pytest.raises(JigError):
        g.moved_by("J")
    assert g.link_index("a") == g.link_index("b")
