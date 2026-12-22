"""Links and forward kinematics through the joint graph (numpy only).

How occurrences are grouped into links (sets that always move together):

1. Rigid joints and rigid groups join their occurrences.
2. A child occurrence is carried by its parent (Fusion stores children relative to the parent),
   unless the child, or something rigidly joined to it, is one side of a non-rigid joint; then
   the joint, not the parent, decides where it is.
3. Suppressed joints are ignored.
4. A part grounded inside an assembly is fixed to that assembly, not to the world: it moves with it.

What stays put: every part grounded at the top level. Together they are one fixed body, so a joint on a
way between two of them closes a loop through the ground and cannot be moved on its own either (the
error names both parts: in a CAD where only one is really fixed, the other should not be grounded).
Where jointed parts reach nothing grounded at the top level, one link with a part grounded inside its
assembly stays put, if there is one.

Which side of a joint moves: the side that reaches a grounded link through the other joints
stays put and the other side moves. If neither side reaches ground, occurrence_two stays put
(Fusion's convention). If the two sides are connected another way, the joint closes a loop and
cannot be moved on its own (error ``closed_loop``).

A pose maps joint names to values (one number for one-degree-of-freedom joints, or a dict of
dof name -> value). Joints left out stay at their saved value. Each joint's motion is applied
about its saved axis, and transforms compose from ground outward, so a joint carried by another
joint (a flywheel on a turret) moves with it.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from typing import NamedTuple

import numpy as np

from jig.core import JigError
from jig.snapshot import transforms as tf
from jig.snapshot.models import Joint, Occurrence, RigidGroup, RotateDof, SlideDof

PoseValues = Mapping[str, float | Mapping[str, float]]


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.p = list(range(n))

    def find(self, a: int) -> int:
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.p[rb] = ra
            else:
                self.p[ra] = rb


def joint_delta(joint: Joint, values: Mapping[str, float] | float | None) -> np.ndarray:
    """4x4 motion of occurrence_one's side relative to occurrence_two's side, in the robot frame
    of the saved pose, for the given values (absolute joint values, not offsets)."""
    if values is None:
        return np.eye(4)
    if not isinstance(values, Mapping):
        if len(joint.dofs) != 1:
            raise JigError(
                "joint_needs_named_values",
                f"joint {joint.name!r} has {len(joint.dofs)} degrees of freedom; give name.dof=value",
                joint=joint.name,
                dofs=[d.name for d in joint.dofs],
                fix="give each degree of freedom by name: {joint: {dof: value}} (or joint.dof=value on the command line)",
            )
        values = {joint.dofs[0].name: float(values)}
    known = {d.name for d in joint.dofs}
    unknown = sorted(set(values) - known)
    if unknown:
        raise JigError("unknown_dof", f"joint {joint.name!r} has no dof {unknown}", joint=joint.name, dofs=sorted(known),
                       fix="use one of the dof names in dofs")
    slides = np.eye(4)
    rots = np.eye(4)
    for d in joint.dofs:
        if d.name not in values:
            continue
        v = float(values[d.name])
        if isinstance(d, RotateDof):
            lo, hi, cur, unit = d.min_deg, d.max_deg, d.value_deg, "deg"
        else:
            lo, hi, cur, unit = d.min_mm, d.max_mm, d.value_mm, "mm"
        eps = 1e-9
        if (lo is not None and v < lo - eps) or (hi is not None and v > hi + eps):
            raise JigError(
                "joint_value_out_of_limits",
                f"{joint.name} {d.name} = {v} {unit} is outside its limits",
                joint=joint.name,
                dof=d.name,
                **{f"value_{unit}": v, f"min_{unit}": lo, f"max_{unit}": hi},
                fix="give a value inside the joint's limits, or fix the limits in the CAD if they are wrong (a locked joint, min = max, cannot move at all)",
            )
        delta = v - cur
        if delta == 0:
            continue
        if isinstance(d, SlideDof):
            slides = slides @ tf.translation(*(np.asarray(d.axis) * delta))
        else:
            rots = rots @ tf.rotation(d.axis, delta, d.origin_mm)
    return slides @ rots


class TreeEdge(NamedTuple):
    """One joint in the tree that forward kinematics walks: the child link's motion is the
    parent's motion times the joint's motion (or its inverse when the joint's moving side,
    occurrence_one, is the parent's side)."""

    parent: int  # link index
    child: int  # link index
    joint: str
    inverse: bool


class KinematicGraph:
    """Links and joint graph for one snapshot. Build once; ask for placements per pose."""

    def __init__(self, occurrences: list[Occurrence], joints: list[Joint], rigid_groups: list[RigidGroup]) -> None:
        self.occurrences = occurrences
        self.index = {o.id: i for i, o in enumerate(occurrences)}
        self.joints = {j.name: j for j in joints if not j.suppressed}
        for j in self.joints.values():
            for side in (j.occurrence_one, j.occurrence_two):
                if side not in self.index:
                    raise JigError("joint_unknown_occurrence", f"joint {j.name!r} names unknown occurrence {side!r}", joint=j.name, occurrence=side,
                                   fix="re-import the snapshot: a joint names an occurrence that is not in it")
        for g in rigid_groups:
            for o in g.occurrences:
                if o not in self.index:
                    raise JigError("rigid_group_unknown_occurrence", f"rigid group {g.name!r} names unknown occurrence {o!r}", group=g.name, occurrence=o,
                                   fix="re-import the snapshot: a rigid group names an occurrence that is not in it")
        n = len(occurrences)
        uf = _UnionFind(n)
        for o in occurrences:
            if o.grounded and o.parent is not None:
                uf.union(self.index[o.id], self.index[o.parent])
        for j in self.joints.values():
            if j.type == "rigid":
                uf.union(self.index[j.occurrence_one], self.index[j.occurrence_two])
        for g in rigid_groups:
            ids = [self.index[o] for o in g.occurrences]
            for i in ids[1:]:
                uf.union(ids[0], i)
        jointed_roots = {
            uf.find(self.index[side])
            for j in self.joints.values()
            if j.type != "rigid"
            for side in (j.occurrence_one, j.occurrence_two)
        }
        for o in occurrences:
            if o.parent is None:
                continue
            if uf.find(self.index[o.id]) in jointed_roots:
                continue
            uf.union(self.index[o.id], self.index[o.parent])
        roots = sorted({uf.find(i) for i in range(n)})
        self.link_ids = {r: k for k, r in enumerate(roots)}
        self.link_of = [self.link_ids[uf.find(i)] for i in range(n)]
        self.link_members: list[list[str]] = [[] for _ in roots]
        for i, o in enumerate(occurrences):
            self.link_members[self.link_of[i]].append(o.id)
        # grounded at the top level: one fixed body, however many links
        self._fixed = {k for k, mem in enumerate(self.link_members)
                       if any(occurrences[self.index[m]].grounded and occurrences[self.index[m]].parent is None for m in mem)}
        # joint edges between links
        self.edges: dict[int, list[tuple[str, int]]] = {}
        for j in self.joints.values():
            if j.type == "rigid":
                continue
            a = self.link_of[self.index[j.occurrence_two]]
            b = self.link_of[self.index[j.occurrence_one]]
            if a == b:
                continue  # both sides already rigid together: the joint cannot move
            self.edges.setdefault(a, []).append((j.name, b))
            self.edges.setdefault(b, []).append((j.name, a))
        held = [k for k, mem in enumerate(self.link_members) if k not in self._fixed and any(occurrences[self.index[m]].grounded for m in mem)]
        still = self._fixed | {k for k in held if k not in self.edges} | self._held_roots([k for k in held if k in self.edges])
        self.link_grounded = [k in still for k in range(len(self.link_members))]
        self._roots = self._find_roots()
        self._tree = self._build_tree()
        self._moves_cache: dict[str, list[str]] = {}

    @property
    def roots(self) -> list[int]:
        """Links forward kinematics starts from: grounded links first, then one link per group
        of jointed links that reaches no ground (its occurrence_two side stays put)."""
        return list(self._roots)

    def tree(self) -> list[TreeEdge]:
        """The joints forward kinematics walks, breadth-first from the roots, as
        (parent link, child link, joint, inverse). Joints not in the tree close loops."""
        return list(self._tree)

    def _build_tree(self) -> list[TreeEdge]:
        out: list[TreeEdge] = []
        done: set[int] = set(self._roots)  # none of them is carried by a joint from another
        used: set[str] = set()
        for r in self._roots:
            q = deque([r])
            while q:
                k = q.popleft()
                for name, other in self.edges.get(k, ()):
                    if name in used or other in done:
                        continue
                    used.add(name)
                    done.add(other)
                    j = self.joints[name]
                    forward = self.link_of[self.index[j.occurrence_one]] == other
                    out.append(TreeEdge(k, other, name, not forward))
                    q.append(other)
        return out

    # ------------------------------------------------------------ structure

    def _held_roots(self, held: list[int]) -> set[int]:
        """For each group of jointed links that reaches nothing fixed: the one link holding a part
        grounded inside its assembly that stays put. Of several, the one most often on a joint's still
        side (occurrence_two), then the first in the browser."""
        out: set[int] = set()
        side = dict.fromkeys(held, 0)
        for j in self.joints.values():
            if j.type != "rigid":
                for o, d in ((j.occurrence_two, -1), (j.occurrence_one, 1)):
                    k = self.link_of[self.index[o]]
                    if k in side:
                        side[k] += d
        left = set(held)
        while left:
            group = self._reach([min(left)], skip=None)
            if not group & self._fixed:
                out.add(min(left & group, key=lambda k: (side[k], self.index[self.link_members[k][0]])))
            left -= group
        return out

    def _find_roots(self) -> list[int]:
        """Links that stay put first, then one root per joint-connected group with none."""
        roots = [k for k, g in enumerate(self.link_grounded) if g]
        reached = self._reach(roots, skip=None)
        for j in self.joints.values():
            if j.type == "rigid":
                continue
            a = self.link_of[self.index[j.occurrence_two]]
            if a not in reached:
                roots.append(a)
                reached |= self._reach([a], skip=None)
        return roots

    def _reach(self, starts: list[int], skip: str | None) -> set[int]:
        seen = set(starts)
        q = deque(starts)
        while q:
            k = q.popleft()
            for name, other in self.edges.get(k, ()):
                if name == skip or other in seen:
                    continue
                seen.add(other)
                q.append(other)
        return seen

    def link_index(self, occurrence_id: str) -> int:
        return self.link_of[self.index[occurrence_id]]

    def moving_links(self, joint_name: str) -> set[int]:
        j = self._joint(joint_name)
        if j.type == "rigid":
            return set()
        a = self.link_of[self.index[j.occurrence_two]]
        b = self.link_of[self.index[j.occurrence_one]]
        if a == b:
            return set()
        from_b = self._reach([b], skip=j.name)
        from_a = self._reach([a], skip=j.name)
        roots = set(self._roots)
        if b in from_a:
            raise JigError("closed_loop", f"joint {j.name!r} is part of a closed loop and cannot move on its own", joint=j.name,
                           fix="move the loop's driving joint instead, or leave this joint at its saved value")
        if self._fixed & from_a and self._fixed & from_b:
            one, two = sorted((self._fixed_part(from_a), self._fixed_part(from_b)), key=self.index.__getitem__)
            raise JigError("closed_loop", f"joint {j.name!r} is on a way between two grounded parts, {one!r} and {two!r}, so it cannot move on its own",
                           joint=j.name, grounded=[one, two],
                           fix="if only one of them is really fixed, unground the other in Fusion and import again; if both are, the joints between them form a loop")
        if roots & from_b and not roots & from_a:
            return from_a
        return from_b

    def moved_by(self, joint_name: str) -> list[str]:
        """Occurrence ids that move when this joint moves (saved order)."""
        if joint_name not in self._moves_cache:
            links = self.moving_links(joint_name)
            self._moves_cache[joint_name] = [o.id for i, o in enumerate(self.occurrences) if self.link_of[i] in links]
        return self._moves_cache[joint_name]

    def _joint(self, name: str) -> Joint:
        try:
            return self.joints[name]
        except KeyError:
            raise JigError("unknown_joint", f"no joint named {name!r}", joint=name, joints=sorted(self.joints),
                           fix="use a joint name from joints (suppressed joints cannot be posed)") from None

    # ------------------------------------------------------------ placements

    def _fixed_part(self, links: set[int]) -> str:
        """The first part grounded at the top level on these links."""
        members = [self.index[m] for k in links & self._fixed for m in self.link_members[k]]
        return next(self.occurrences[i].id for i in sorted(members) if self.occurrences[i].grounded and self.occurrences[i].parent is None)

    def link_transforms(self, pose: PoseValues | None) -> list[np.ndarray]:
        """Motion of every link from the saved pose (4x4 each)."""
        pose = dict(pose or {})
        for name in pose:
            self._joint(name)
        deltas = {name: joint_delta(self.joints[name], v) for name, v in pose.items()}
        n_links = len(self.link_members)
        T: list[np.ndarray | None] = [None] * n_links
        tree_joints: set[str] = set()
        for r in self._roots:
            if T[r] is None:
                T[r] = np.eye(4)
        for e in self._tree:
            tree_joints.add(e.joint)
            d = deltas.get(e.joint)
            if d is None:
                T[e.child] = T[e.parent]
            else:
                T[e.child] = T[e.parent] @ (tf.inverse(d) if e.inverse else d)
        for k in range(n_links):
            if T[k] is None:
                T[k] = np.eye(4)
        # joints that close loops must agree with the tree
        for name, j in self.joints.items():
            if j.type == "rigid" or name in tree_joints:
                continue
            a = self.link_of[self.index[j.occurrence_two]]
            b = self.link_of[self.index[j.occurrence_one]]
            if a == b:
                continue
            want = T[a] @ deltas.get(name, np.eye(4))
            if not np.allclose(want, T[b], atol=1e-6):
                raise JigError("closed_loop", f"joint {name!r} closes a loop; this pose would break it", joint=name,
                               fix="give the loop's joints values that keep it closed, or move only the driving joint")
        return T  # type: ignore[return-value]

    def placements(self, saved: list[np.ndarray], pose: PoseValues | None) -> list[np.ndarray]:
        """World placements of all occurrences for a pose (saved placements in occurrence order)."""
        if not pose:
            return list(saved)
        T = self.link_transforms(pose)
        out = []
        for i, m in enumerate(saved):
            t = T[self.link_of[i]]
            out.append(m if t is None or np.array_equal(t, np.eye(4)) else t @ m)
        return out
