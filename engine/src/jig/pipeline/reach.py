"""How far one part can come relative to another through the joints between them, without moving
anything: an upper bound, for motion the audit cannot sweep (a closed loop, a part it could not read).

Every point of a link stays within a ball: from the first pivot on the way, the distances between one
pivot and the next (both sit on the link between them, so that distance never changes) plus the
furthest point of the part from the last pivot; a slide adds its travel. That holds for every way
through the joints, whatever the loop allows, so a part that is outside one such ball cannot be
reached. When the joints on a way all turn about parallel axes the part also keeps its place along the
axis, and distances are taken square to it. No limit of a turning joint is used."""

from __future__ import annotations

import heapq
import itertools
from dataclasses import dataclass

import numpy as np

PARALLEL = 1 - 1e-9


@dataclass
class Way:
    """One way from the part looked from to a link: anything on the link stays within `far` + its own
    reach from `ref` of `centre` (None: it only slides, by at most `far`)."""

    far: float
    ref: np.ndarray | None
    centre: np.ndarray | None
    axis: np.ndarray | None  # all turns parallel to this: distances square to it, no movement along it


class Reach:
    """The joints of an overlay as links and pivots. joints: only these may move (None: all)."""

    def __init__(self, ov, joints: set[str] | None = None) -> None:
        g = ov.graph
        self.g = g
        n = len(g.link_members)
        up = list(range(n))

        def find(x):
            while up[x] != x:
                x = up[x]
            return x

        # what stands still in the CAD is one node: grounded links, links with no joint
        still = sorted(set(g.roots) | {k for k in range(n) if not g.edges.get(k)})
        for a, b in itertools.pairwise(still):
            up[find(b)] = find(a)
        self.edges: dict[int, list[tuple[str, int]]] = {}
        free = [j for j in g.joints.values() if j.type != "rigid"]
        for j in free:
            if joints is not None and j.name not in joints:
                up[find(g.link_index(j.occurrence_one))] = find(g.link_index(j.occurrence_two))
        self.joints = {}
        for j in free:
            a, b = find(g.link_index(j.occurrence_one)), find(g.link_index(j.occurrence_two))
            if (joints is None or j.name in joints) and a != b:
                self.joints[j.name] = j
                self.edges.setdefault(a, []).append((j.name, b))
                self.edges.setdefault(b, []).append((j.name, a))
        self._find = find

    def node(self, occ: str) -> int:
        return self._find(self.g.link_index(occ))

    def in_loops(self) -> set[str]:
        """The joints that close a loop: without them the two sides are still joined (through the
        ground too: a linkage between two grounded parts is one)."""
        out = set()
        for name, j in self.joints.items():
            a, b = self.node(j.occurrence_one), self.node(j.occurrence_two)
            seen, todo = {a}, [a]
            for x in todo:
                for other, y in self.edges.get(x, ()):
                    if other != name and y not in seen:
                        seen.add(y)
                        todo.append(y)
            if b in seen:
                out.add(name)
        return out

    def between(self, a: int, b: int) -> list[str]:
        """The joints on one way from node a to node b ([] when none, or the same node)."""
        came: dict[int, tuple[str, int] | None] = {a: None}
        todo = [a]
        for x in todo:
            for name, y in self.edges.get(x, ()):
                if y not in came:
                    came[y] = (name, x)
                    todo.append(y)
        out, x = [], b
        while came.get(x):
            name, x = came[x]
            out.append(name)
        return out

    def ways(self, start: int) -> dict[int, list[Way]]:
        """For every node that can move relative to `start`: ways to it (each a bound on its own)."""
        out: dict[int, list[Way]] = {}
        for first, _ in self.edges.get(start, ()):
            for flat in (False, True):
                axis = _turn_axis(self.joints[first]) if flat else None
                if flat and axis is None:
                    continue
                self._walk(start, first, axis, out)
        return out

    def _walk(self, start: int, first: str, axis, out: dict[int, list[Way]]) -> None:
        tick = itertools.count()
        heap = [(0.0, next(tick), start, None, None, first)]
        done = set()
        while heap:
            far, _, node, ref, centre, only = heapq.heappop(heap)
            for name, other in self.edges.get(node, ()):
                if (only is not None and name != only) or other == start or (name, other) in done:
                    continue
                step = _through(self.joints[name], far, ref, centre, axis)
                if step is None:
                    continue
                f, r, c = step
                done.add((name, other))
                out.setdefault(other, []).append(Way(f, r, c, axis))
                heapq.heappush(heap, (f, next(tick), other, r, c, None))


def _turn_axis(j) -> np.ndarray | None:
    """The axis of a joint that only turns, about one line; else None."""
    if len(j.dofs) == 1 and j.dofs[0].kind == "rotate":
        return np.asarray(j.dofs[0].axis, dtype=float) / np.linalg.norm(j.dofs[0].axis)
    return None


def _square(p: np.ndarray, axis) -> np.ndarray:
    return p if axis is None else p - (p @ axis) * axis


def _through(j, far: float, ref, centre, axis):
    """(far, ref, centre) after joint j, or None when it gives no bound (an endless slide), or does not
    turn about the common axis."""
    if axis is not None:
        a = _turn_axis(j)
        if a is None or abs(float(a @ axis)) < PARALLEL:
            return None
    for d in j.dofs:
        if d.kind == "rotate":
            o = np.asarray(d.origin_mm, dtype=float)
            if centre is None:
                centre = o
            else:
                far += float(np.linalg.norm(_square(o - ref, axis)))
            ref = o
        elif d.min_mm is None or d.max_mm is None:
            return None
        else:
            far += max(abs(d.max_mm - d.value_mm), abs(d.value_mm - d.min_mm))
    return far, ref, centre


def can_reach(ways: list[Way], P: np.ndarray, T: np.ndarray, margin: float) -> bool:
    """Could a part with points P (n,3), on a link these ways lead to, come within margin of the
    triangles T (n,3,3) of the part looked from? True whenever it is not excluded (no way: no bound)."""
    from jig.pipeline.moving import nearest_radius

    lo, hi = T.reshape(-1, 3).min(axis=0), T.reshape(-1, 3).max(axis=0)
    for w in ways:
        if w.centre is None:
            if _gap(P.min(axis=0), P.max(axis=0), lo, hi) > w.far + margin:
                return False
            continue
        rel = P - w.ref
        if w.axis is None:
            far = w.far + float(np.linalg.norm(rel, axis=1).max())
            if _gap(w.centre, w.centre, lo, hi) > far + margin:
                return False
            continue
        far = w.far + float(np.linalg.norm(rel - np.outer(rel @ w.axis, w.axis), axis=1).max())
        p, t = P @ w.axis, T @ w.axis
        if p.min() > t.max() + margin or t.min() > p.max() + margin or nearest_radius(T, w.axis, w.centre) > far + margin:
            return False
    return True


def _gap(lo1, hi1, lo2, hi2) -> float:
    return float(np.linalg.norm(np.maximum(0.0, np.maximum(lo1 - hi2, lo2 - hi1))))
