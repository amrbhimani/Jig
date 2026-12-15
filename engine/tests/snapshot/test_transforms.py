import numpy as np
import pytest

from jig.snapshot import transforms as tf


def test_rotation_right_hand_about_offset_axis():
    m = tf.rotation((0, 0, 1), 90, origin=(10, 0, 0))
    assert np.allclose(tf.apply(m, np.array([[20.0, 0, 5]])), [[10, 10, 5]])
    assert np.allclose(tf.apply_dir(m, np.array([[1.0, 0, 0]])), [[0, 1, 0]])


def test_rot_x_sends_z_to_minus_y():
    assert np.allclose(tf.apply(tf.rot_x(90), np.array([[0, 0, 1.0]])), [[0, -1, 0]])


def test_compose_order_and_inverse():
    a, b = tf.translation(5, 0, 0), tf.rot_z(90)
    m = tf.compose(a, b)  # rotate first, then translate
    assert np.allclose(tf.apply(m, np.array([[1.0, 0, 0]])), [[5, 1, 0]])
    assert np.allclose(m @ tf.inverse(m), np.eye(4))
    assert tf.is_rigid(m)
    assert not tf.is_rigid(np.diag([2.0, 1, 1, 1]))


def test_flat_round_trip_is_row_major_and_clean():
    m = tf.compose(tf.translation(1, 2, 3), tf.rot_y(90))
    flat = tf.to_flat(m)
    assert len(flat) == 16 and flat[3] == 1.0 and flat[7] == 2.0 and flat[11] == 3.0
    assert flat[12:] == [0.0, 0.0, 0.0, 1.0]
    assert all(x in (-1.0, 0.0, 1.0, 2.0, 3.0) for x in flat)  # float noise removed
    assert np.allclose(tf.to_matrix(flat), m)


def test_transform_box():
    lo, hi = tf.transform_box(tf.rot_z(90), (0, 0, 0), (2, 1, 1))
    assert np.allclose(lo, [-1, 0, 0]) and np.allclose(hi, [0, 2, 1])


def test_rotation_needs_axis():
    with pytest.raises(ValueError):
        tf.rotation((0, 0, 0), 10)
