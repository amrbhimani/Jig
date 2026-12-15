"""Bounding-volume tree over axis-aligned boxes (numpy only).

Used for the first-pass search: which occurrences are within a distance of a point, a box, or
each other. Distances here are between boxes, so they are lower bounds on the true distance
between parts; refine survivors with meshes or exact shapes.
"""

from __future__ import annotations

import numpy as np

LEAF_SIZE = 4


def box_distance(lo1: np.ndarray, hi1: np.ndarray, lo2: np.ndarray, hi2: np.ndarray) -> np.ndarray:
    """Distance between boxes (0 if they touch or overlap). Broadcasts over leading axes."""
    gap = np.maximum(0.0, np.maximum(lo2 - hi1, lo1 - hi2))
    return np.sqrt((gap * gap).sum(axis=-1))


class BVH:
    """Static tree over N boxes. ``query_box``, ``query_point`` and ``pairs`` return box indices."""

    def __init__(self, lo: np.ndarray, hi: np.ndarray) -> None:
        self.lo = np.asarray(lo, dtype=np.float64).reshape(-1, 3)
        self.hi = np.asarray(hi, dtype=np.float64).reshape(-1, 3)
        n = len(self.lo)
        self.order = np.arange(n)
        self.node_lo: list[np.ndarray] = []
        self.node_hi: list[np.ndarray] = []
        self.node_left: list[int] = []
        self.node_right: list[int] = []
        self.node_start: list[int] = []
        self.node_count: list[int] = []
        if n:
            self._build(0, n)
        self.node_lo_arr = np.array(self.node_lo).reshape(-1, 3)
        self.node_hi_arr = np.array(self.node_hi).reshape(-1, 3)

    def __len__(self) -> int:
        return len(self.lo)

    def _build(self, start: int, end: int) -> int:
        idx = self.order[start:end]
        lo = self.lo[idx].min(axis=0)
        hi = self.hi[idx].max(axis=0)
        node = len(self.node_lo)
        self.node_lo.append(lo)
        self.node_hi.append(hi)
        self.node_left.append(-1)
        self.node_right.append(-1)
        self.node_start.append(start)
        self.node_count.append(end - start)
        if end - start <= LEAF_SIZE:
            return node
        centres = (self.lo[idx] + self.hi[idx]) * 0.5
        axis = int(np.argmax(centres.max(axis=0) - centres.min(axis=0)))
        sorted_idx = idx[np.argsort(centres[:, axis], kind="stable")]
        self.order[start:end] = sorted_idx
        mid = (start + end) // 2
        left = self._build(start, mid)
        right = self._build(mid, end)
        self.node_left[node] = left
        self.node_right[node] = right
        self.node_count[node] = 0
        return node

    def query_box(self, lo, hi, distance_mm: float = 0.0) -> list[int]:
        """Indices of boxes within distance_mm of the box [lo, hi], sorted."""
        if not len(self):
            return []
        qlo = np.asarray(lo, dtype=np.float64)
        qhi = np.asarray(hi, dtype=np.float64)
        out: list[int] = []
        stack = [0]
        while stack:
            k = stack.pop()
            if box_distance(self.node_lo_arr[k], self.node_hi_arr[k], qlo, qhi) > distance_mm:
                continue
            if self.node_left[k] < 0:
                s, c = self.node_start[k], self.node_count[k]
                idx = self.order[s : s + c]
                d = box_distance(self.lo[idx], self.hi[idx], qlo, qhi)
                out.extend(int(i) for i in idx[d <= distance_mm])
            else:
                stack.append(self.node_left[k])
                stack.append(self.node_right[k])
        return sorted(out)

    def query_point(self, point, distance_mm: float = 0.0) -> list[int]:
        p = np.asarray(point, dtype=np.float64)
        return self.query_box(p, p, distance_mm)

    def pairs(self, distance_mm: float = 0.0) -> list[tuple[int, int]]:
        """All pairs (i < j) of boxes within distance_mm of each other, sorted."""
        if len(self) < 2:
            return []
        out: set[tuple[int, int]] = set()
        stack = [(0, 0)]
        while stack:
            a, b = stack.pop()
            if box_distance(self.node_lo_arr[a], self.node_hi_arr[a], self.node_lo_arr[b], self.node_hi_arr[b]) > distance_mm:
                continue
            leaf_a = self.node_left[a] < 0
            leaf_b = self.node_left[b] < 0
            if leaf_a and leaf_b:
                ia = self.order[self.node_start[a] : self.node_start[a] + self.node_count[a]]
                ib = self.order[self.node_start[b] : self.node_start[b] + self.node_count[b]]
                d = box_distance(self.lo[ia][:, None, :], self.hi[ia][:, None, :], self.lo[ib][None, :, :], self.hi[ib][None, :, :])
                for x, y in zip(*np.nonzero(d <= distance_mm)):
                    i, j = int(ia[x]), int(ib[y])
                    if i != j:
                        out.add((min(i, j), max(i, j)))
            elif a == b:
                left, right = self.node_left[a], self.node_right[a]
                stack.extend([(left, left), (right, right), (left, right)])
            elif leaf_a or (not leaf_b and self._size(b) >= self._size(a)):
                stack.extend([(a, self.node_left[b]), (a, self.node_right[b])])
            else:
                stack.extend([(self.node_left[a], b), (self.node_right[a], b)])
        return sorted(out)

    def _size(self, k: int) -> float:
        return float(np.prod(np.maximum(self.node_hi_arr[k] - self.node_lo_arr[k], 1e-9)))
