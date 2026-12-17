"""Field components: floor tiles and other field parts that are in the CAD but are not the robot.

A native test robot tags its tiles "field" in structure.json. A Fusion import has no such notion,
so the field is recorded in team.json (`field`, `not_field`), which a re-import carries over, and
the loader applies it as the tag "field" on those occurrences and everything inside them. The
audit then leaves field parts out of the robot's size, mass and rule checks (`ctx.robot_ids`) and
takes the field's top as the floor.

`propose` names candidates by two rules, each reported with the rule that fired:
- name: the occurrence is grounded (or inside a grounded one) and its name, its component's name
  or part number says "field" or "tile";
- size: a grounded part whose box is wider than SIZE_FACTOR times the rules' starting-size limit in
  x or y (no robot part can be: the whole robot must fit inside the limit).
`prepare` marks the proposals (marked_by "proposed") only while team.json says nothing about the
field, so a user's later choice is never overridden; the import command asks the user to confirm.
"""

from __future__ import annotations

import re
from pathlib import Path

from jig.core import JigError
from jig.snapshot import store
from jig.snapshot.models import FieldMark, Occurrence, Team

NAME_RE = re.compile(r"(?<![a-z])(field|tiles?)(?![a-z])", re.IGNORECASE)
SIZE_FACTOR = 1.25
TAG = "field"
RULE_NAME = "grounded, and its name says field or tile"
RULE_SIZE = "grounded, and wider than {w:g} mm ({f:g} x the {lim:g} mm starting-size limit)"


def _children(occs: list[Occurrence]) -> dict[str, list[str]]:
    kids: dict[str, list[str]] = {}
    for o in occs:
        if o.parent is not None:
            kids.setdefault(o.parent, []).append(o.id)
    return kids


def _below(oid: str, kids: dict[str, list[str]]) -> list[str]:
    out, stack = [], [oid]
    while stack:
        x = stack.pop()
        out.append(x)
        stack.extend(kids.get(x, []))
    return out


def resolve(occs: list[Occurrence], team: Team) -> dict[str, str]:
    """{occurrence id: why it is field} after the snapshot's own tags and team.json."""
    kids = _children(occs)
    ids = {o.id for o in occs}
    out: dict[str, str] = {}
    for o in occs:
        if TAG in o.tags:
            out[o.id] = "tagged field in the snapshot"
    for m in team.field:
        if m.occurrence in ids:
            for x in _below(m.occurrence, kids):
                out.setdefault(x, m.rule if x == m.occurrence else f"inside {m.occurrence}")
    for nid in team.not_field:
        if nid in ids:
            for x in _below(nid, kids):
                out.pop(x, None)
    return out


def apply_tags(occs: list[Occurrence], team: Team) -> list[Occurrence]:
    """The occurrences with the "field" tag exactly where resolve() says (the loader calls this)."""
    if not team.field and not team.not_field:
        return occs
    field = resolve(occs, team)
    out = []
    for o in occs:
        has = TAG in o.tags
        if (o.id in field) != has:
            tags = [*o.tags, TAG] if o.id in field else [t for t in o.tags if t != TAG]
            o = o.model_copy(update={"tags": tags})
        out.append(o)
    return out


def _size_limit_mm() -> float:
    from jig.audit.checks.rules import load_rules

    st = load_rules().get("starting_size_mm") or {}
    return float(min(st.get("x", 457.2), st.get("y", 457.2)))


def propose(snap) -> list[dict]:
    """Field candidates in a loaded snapshot that are not field yet: [{occurrence, name, rule}]."""
    import numpy as np

    occs = snap.structure.occurrences
    by_id = {o.id: o for o in occs}
    comps = snap.components
    field = {o.id for o in occs if TAG in o.tags}
    refused = set(snap.team.not_field)

    def grounded(o: Occurrence) -> bool:
        while o is not None:
            if o.grounded:
                return True
            o = by_id.get(o.parent) if o.parent else None
        return False

    def covered(oid: str) -> bool:  # it, or something above it, is field, refused or already proposed
        o = by_id.get(oid)
        while o is not None:
            if o.id in field or o.id in refused or o.id in proposed:
                return True
            o = by_id.get(o.parent) if o.parent else None
        return False

    out: list[dict] = []
    proposed: set[str] = set()
    for o in occs:  # parents come before children: the highest match wins
        if covered(o.id) or not grounded(o):
            continue
        c = comps[o.component]
        pn = c.part_number
        text = " ".join(t for t in (o.name, c.name, pn.kind if pn else None, pn.description if pn else None) if t)
        if NAME_RE.search(text):
            out.append({"occurrence": o.id, "name": o.name, "rule": RULE_NAME})
            proposed.add(o.id)
    lim = _size_limit_mm()
    wide = SIZE_FACTOR * lim
    ids, lo, hi = snap.world_boxes(None)
    for oid, a, b in zip(ids, lo, hi):
        o = by_id[oid]
        if covered(oid) or not grounded(o):
            continue
        w = float(np.max((b - a)[:2]))
        if w > wide:
            out.append({"occurrence": oid, "name": o.name, "width_mm": round(w, 1),
                        "rule": RULE_SIZE.format(w=round(wide, 1), f=SIZE_FACTOR, lim=lim)})
            proposed.add(oid)
    return out


def mark_proposals(root) -> dict | None:
    """After prepare: mark the proposals in team.json while it says nothing about the field yet.
    Returns what was marked (for prepare's reply), or None when there was nothing to decide."""
    from jig.snapshot.loader import load

    root = Path(root)
    team = store.read_team(root)
    if team.field or team.not_field:
        return None
    snap = load(root)
    if any(TAG in o.tags for o in snap.structure.occurrences):
        return None  # the snapshot marks its own field (the native test robot)
    props = propose(snap)
    if not props:
        return {"marked": [], "say": "No field components proposed: nothing grounded is named field or tile, or is wider "
                                     "than the starting-size limit. If the CAD has field tiles, mark them with "
                                     f"`jig snapshot field {root} --add NAME`."}
    team.field = [FieldMark(occurrence=p["occurrence"], rule=p["rule"], marked_by="proposed") for p in props]
    store.write_json(root / store.TEAM, team)
    return {"marked": props,
            "say": f"{len(props)} occurrence(s) marked as field (not the robot): " + "; ".join(f"{p['name']} ({p['rule']})" for p in props)
                   + ". Ask the user to confirm; `jig snapshot field --remove` undoes one."}


def _match(occs: list[Occurrence], key: str) -> list[str]:
    ids = [o.id for o in occs if o.id == key]
    if ids:
        return ids
    k = key.lower()
    return [o.id for o in occs if o.name.lower() == k or re.sub(r":\d+$", "", o.name).lower() == k]


def set_field(root, add=(), remove=(), *, by: str = "user") -> dict:
    """Mark occurrences (by id, name or base name) as field, or as robot; returns listing()."""
    root = Path(root)
    structure = store.read_structure(root)
    occs = structure.occurrences
    team = store.read_team(root)
    for key in [*add, *remove]:
        if not _match(occs, key):
            near = sorted({o.name for o in occs if key.lower() in o.name.lower()})[:10]
            raise JigError("unknown_occurrence", f"no occurrence named or with id {key!r}", occurrence=key, similar=near,
                           fix="give an occurrence id or a name from `jig snapshot info` or `jig snapshot tree` "
                               "(a base name like 'Field Tile (24 in)' marks every instance)")
    for key in add:
        for oid in _match(occs, key):
            team.not_field = [x for x in team.not_field if x != oid]
            team.field = [m for m in team.field if m.occurrence != oid] + [FieldMark(occurrence=oid, rule="by hand", marked_by=by)]
    for key in remove:
        for oid in _match(occs, key):
            team.field = [m for m in team.field if m.occurrence != oid]
            if oid in resolve(occs, team) and oid not in team.not_field:  # tagged natively, or inside a field occurrence
                team.not_field.append(oid)
    # confirming: a proposal the user leaves in place stays; one named in --add becomes "by hand"
    store.write_json(root / store.TEAM, Team.model_validate(team.model_dump()))
    return listing(root)


def listing(root) -> dict:
    """The field as the audit will see it: top-level field occurrences with why, and the count of parts."""
    root = Path(root)
    occs = store.read_structure(root).occurrences
    team = store.read_team(root)
    field = resolve(occs, team)
    by_id = {o.id: o for o in occs}
    top = [oid for oid in field if not (by_id[oid].parent and by_id[oid].parent in field)]
    marks = {m.occurrence: m for m in team.field}
    return {"field": [{"occurrence": oid, "name": by_id[oid].name, "why": field[oid],
                       **({"marked_by": marks[oid].marked_by} if oid in marks and marks[oid].marked_by else {})} for oid in top],
            "field_occurrences": len(field),
            "not_field": list(team.not_field)}
