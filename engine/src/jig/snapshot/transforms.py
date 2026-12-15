"""4x4 placement helpers (numpy only). A placement maps part frame to robot frame, mm.

Stored as 16 floats, row-major. In memory as a (4, 4) float64 array.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

IDENTITY16: tuple[float, ...] = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)


def to_matrix(flat: Sequence[float]) -> np.ndarray:
    """16 row-major floats -> (4, 4) array."""
    return np.asarray(flat, dtype=np.float64).reshape(4, 4)


def to_flat(m: np.ndarray) -> list[float]:
    """(4, 4) array -> 16 row-major floats, with -0.0 and float noise cleaned to 1e-12."""
    out = []
    for v in np.asarray(m, dtype=np.float64).reshape(16):
        v = float(v)
        r = round(v)
        if abs(v - r) < 1e-12:
            v = float(r)
        out.append(v + 0.0)
    return out


def translation(x: float = 0.0, y: float = 0.0, z: float = 0.0) -> np.ndarray:
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def rotation(axis: Sequence[float], angle_deg: float, origin: Sequence[float] = (0, 0, 0)) -> np.ndarray:
    """Rotation by angle_deg (right-hand rule) about the line through origin along axis."""
    a = np.asarray(axis, dtype=np.float64)
    n = np.linalg.norm(a)
    if n == 0:
        raise ValueError("rotation axis has zero length")
    x, y, z = a / n
    t = math.radians(angle_deg)
    c, s = math.cos(t), math.sin(t)
    C = 1 - c
    r = np.array(
        [
            [c + x * x * C, x * y * C - z * s, x * z * C + y * s],
            [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
            [z * x * C - y * s, z * y * C + x * s, c + z * z * C],
        ]
    )
    # snap exact quarter turns so placements stay clean
    r[np.abs(r) < 1e-15] = 0.0
    m = np.eye(4)
    m[:3, :3] = r
    o = np.asarray(origin, dtype=np.float64)
    m[:3, 3] = o - r @ o
    return m


def rot_x(angle_deg: float) -> np.ndarray:
    return rotation((1, 0, 0), angle_deg)


def rot_y(angle_deg: float) -> np.ndarray:
    return rotation((0, 1, 0), angle_deg)


def rot_z(angle_deg: float) -> np.ndarray:
    return rotation((0, 0, 1), angle_deg)


def compose(*ms: np.ndarray) -> np.ndarray:
    """compose(A, B, C) = A @ B @ C (C applied first)."""
    out = np.eye(4)
    for m in ms:
        out = out @ m
    return out


def apply(m: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Transform an (N, 3) array of points."""
    p = np.asarray(points, dtype=np.float64)
    return p @ m[:3, :3].T + m[:3, 3]


def apply_dir(m: np.ndarray, vectors: np.ndarray) -> np.ndarray:
    return np.asarray(vectors, dtype=np.float64) @ m[:3, :3].T


def inverse(m: np.ndarray) -> np.ndarray:
    """Inverse of a rigid placement (rotation + translation)."""
    r = m[:3, :3]
    out = np.eye(4)
    out[:3, :3] = r.T
    out[:3, 3] = -r.T @ m[:3, 3]
    return out


def is_rigid(m: np.ndarray, tol: float = 1e-6) -> bool:
    """True if the 3x3 part is a proper rotation (no scale, no mirror) and the last row is 0 0 0 1."""
    r = m[:3, :3]
    if not np.allclose(m[3], (0, 0, 0, 1), atol=tol):
        return False
    return bool(np.allclose(r @ r.T, np.eye(3), atol=tol) and abs(np.linalg.det(r) - 1) < tol)


def box_corners(lo: Sequence[float], hi: Sequence[float]) -> np.ndarray:
    lo = np.asarray(lo, dtype=np.float64)
    hi = np.asarray(hi, dtype=np.float64)
    return np.array([[(lo, hi)[i][0], (lo, hi)[j][1], (lo, hi)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)])


def transform_box(m: np.ndarray, lo: Sequence[float], hi: Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
    """Axis-aligned box that contains the transformed box (conservative)."""
    pts = apply(m, box_corners(lo, hi))
    return pts.min(axis=0), pts.max(axis=0)
