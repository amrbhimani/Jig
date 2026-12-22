"""Drivetrain consistency: belt and chain length against pulley centres and tooth counts, gear
mesh distances, and two driven shafts on one toothed belt.

Tooth counts and pitches come from part numbers or names ("16 Tooth", "5mm HTD"); positions and
axes from the exact geometry. Anything that cannot be read is listed as unknown."""

from __future__ import annotations

import math

import numpy as np

from jig.audit import kinds as K
from jig.audit.checks.clearance import belt_pulleys, pulley_axis
from jig.audit.context import Ctx
from jig.audit.groups import bought_assembly
from jig.audit.report import finding, unknown

CENTRE_TOL_MM = 0.25  # belt: centre distance error accepted (belt stretch and tensioning)
GEAR_TOL_MODULE = 0.1  # gear: centre distance error accepted, as a fraction of the module


def belt_length(c: float, r1: float, r2: float) -> float:
    """Pitch length of an open belt around two pulleys of pitch radii r1, r2 at centre distance c."""
    dr = r1 - r2
    return 2 * math.sqrt(c * c - dr * dr) + math.pi * (r1 + r2) + 2 * dr * math.asin(dr / c)


def centre_for_length(length: float, r1: float, r2: float) -> float | None:
    lo, hi = abs(r1 - r2) + 1e-9, max(length, 1.0)
    if belt_length(lo, r1, r2) > length or belt_length(hi, r1, r2) < length:
        return None
    for _ in range(200):
        m = (lo + hi) / 2
        if belt_length(m, r1, r2) < length:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    belts = []
    for belt in ctx.robot_ids:
        if ctx.kind.get(belt) in ("belt", "chain"):
            belts.append(_belt(ctx, report, belt))
    gears = _gears(ctx, report)
    possible, no_belt = _possible_belts(ctx, report)
    report.checked["drivetrain"] = {"belts": belts, "gear_meshes": gears, "possible_belts": possible, "wraps_that_are_no_belt": no_belt, "belt_centre_tolerance_mm": CENTRE_TOL_MM, "gear_tolerance_module_ratio": GEAR_TOL_MODULE}


def _belt(ctx: Ctx, report, belt: str) -> dict:
    comp = ctx.comp_of[belt]
    pulleys = belt_pulleys(ctx, belt)
    row = {"belt": belt, "pulleys": pulleys}
    pitch = K.belt_pitch_mm(comp) or next((K.belt_pitch_mm(ctx.comp_of[p]) for p in pulleys if K.belt_pitch_mm(ctx.comp_of[p])), None)
    length = K.belt_pitch_length_mm(comp)
    teeth = [K.tooth_count(ctx.comp_of[p]) for p in pulleys]
    _two_driven(ctx, report, belt, pulleys, row)
    if len(pulleys) != 2:
        row["length_check"] = "not done"
        report.unknowns.append(
            unknown("unknowns", "belt_length_not_checked", f"{ctx.label(belt)} touches {len(pulleys)} pulleys; its length can only be checked for two.",
                    parts=[belt, *pulleys], names=[ctx.name(belt)], reason="the length check handles a belt around two pulleys")
        )
        return row
    missing = [w for w, v in (("belt pitch", pitch), ("belt length", length), ("pulley teeth", None if None in teeth else 1)) if v is None]
    if missing:
        row["length_check"] = "not done"
        report.unknowns.append(
            unknown("unknowns", "belt_length_not_checked", f"{ctx.label(belt)}: its {', '.join(missing)} cannot be read from the part names, so its length is unchecked.",
                    parts=[belt, *pulleys], names=[ctx.name(belt)], reason="tooth counts and pitch come from part numbers or names")
        )
        return row
    axes = [pulley_axis(ctx, p) for p in pulleys]
    if None in axes:
        row["length_check"] = "not done"
        report.unknowns.append(
            unknown("unknowns", "belt_length_not_checked", f"{ctx.label(belt)}: a pulley has no round face to read its axis from (a mesh, for example), so its length is unchecked.",
                    parts=[belt, *pulleys], names=[ctx.name(belt)], reason="no round face on a pulley")
        )
        return row
    (c1, a1, _), (c2, _a2, _) = axes
    rel = c2 - c1
    centre = float(np.linalg.norm(rel - (rel @ a1) * a1))
    r1, r2 = teeth[0] * pitch / (2 * math.pi), teeth[1] * pitch / (2 * math.pi)
    need = belt_length(centre, r1, r2)
    want_c = centre_for_length(length, r1, r2)
    row.update({"centre_distance_mm": centre, "belt_pitch_length_mm": length, "length_needed_mm": need, "centre_for_belt_mm": want_c, "pitch_mm": pitch, "teeth": teeth})
    if want_c is None or abs(centre - want_c) > CENTRE_TOL_MM:
        parts = sorted([belt, *pulleys])
        if ctx.in_focus(parts):
            err = (centre - want_c) if want_c is not None else float("nan")
            tight = want_c is not None and centre > want_c
            report.findings.append(
                finding(
                    "drivetrain",
                    "warning",
                    "measured",
                    parts,
                    [ctx.name(p) for p in parts],
                    f"{ctx.label(belt)} ({length:g} mm pitch length) needs pulley centres {want_c:.2f} mm apart; they are {centre:.2f} mm "
                    f"({abs(err):.2f} mm {'too far: it will not fit' if tight else 'too close: it will be slack'})." if want_c is not None else
                    f"{ctx.label(belt)} cannot reach around its pulleys at {centre:.2f} mm centres.",
                    numbers={"centre_distance_mm": centre, "centre_for_belt_mm": want_c if want_c is not None else -1.0, "centre_error_mm": err, "belt_pitch_length_mm": length, "length_needed_mm": need},
                    limit={"centre_error_mm": CENTRE_TOL_MM},
                    hidden_involved=any(ctx.hidden(p) for p in parts),
                    size=abs(err) if want_c is not None else 99.0,
                    draw={"focus": parts, "centre": ((c1 + c2) / 2).tolist(), "segment": [c1.tolist(), c2.tolist()], "label": f"centres {centre:.2f} mm"},
                )
            )
    return row


WRAP_MAX_RAD = math.radians(300)  # a belt's inner face wraps part of a turn; a hole goes all the way round
WRAP_GAP_MM = 3.0  # band seat radius minus the round it sits on (teeth, a crowned roller)
WRAP_AXIS_MM = 0.5  # the arc's axis and the round's axis this close: the band sits on the round


def _arcs(ctx: Ctx, o: str, convex: bool = False) -> list[dict]:
    """Concave (or convex) round faces of a part grouped by axis line and radius, with the angle they
    cover (faces split at a seam are added up). Arcs short of a whole turn are what a band wraps with."""
    groups: dict[tuple, dict] = {}
    for r in ctx.rounds(o):
        if r.convex != convex or r.t1 - r.t0 <= 1e-6:
            continue
        ang = r.area_mm2 / (r.radius_mm * (r.t1 - r.t0))
        d = np.asarray(r.axis, dtype=float)
        k = int(np.argmax(np.abs(d)))
        d = d if d[k] > 0 else -d  # one direction per axis line
        p = np.asarray(r.origin, dtype=float)
        p = p - (p @ d) * d  # the line's point nearest the origin
        key = (*np.round(d, 3).tolist(), *np.round(p, 3).tolist(), round(r.radius_mm, 3))
        g = groups.get(key)
        if g is None:
            groups[key] = {"round": r, "angle": ang}
        else:
            g["angle"] += ang
    groups = list(groups.values())
    return [g for g in groups if g["angle"] < WRAP_MAX_RAD]


BAND_TURN_RAD = math.radians(330)  # a closed band turns through at least a whole turn; the arcs may be a little short of it
BAND_THICKNESS_MM = 0.3  # how much a band's thickness may differ from one axis to the next


def _not_a_band(ctx: Ctx, band: str, axes: list[tuple]) -> str | None:
    """Why a part that wraps round faces on several axes is no belt (a case round a motor, a circuit
    board's rounded corners), or None. A belt runs over a different part on each of two axes or more, and
    there it is a band: an outer round face about the same axis, the same thickness from it at every
    axis, whose arcs close a loop (add up to a whole turn)."""
    parts = [ax[2] for ax in axes]
    if all(bought_assembly(ctx.snap, band, o) for p in parts for o in p):
        return "it and what it wraps are pieces of one bought part"
    if not any(p - q and q - p for i, p in enumerate(parts) for q in parts[i + 1:]):
        return "it wraps one part, not one on each axis"
    outer = _arcs(ctx, band, convex=True)
    thick, turn = [], 0.0
    for _, h, _others in axes:
        over = [g for g in outer if g["round"].parallel(h) and g["round"].axial_overlap(h) > 1e-6 and g["round"].offset_to(h) <= WRAP_AXIS_MM
                and g["round"].radius_mm > h.radius_mm]
        if over:
            g = min(over, key=lambda g: g["round"].radius_mm)
            thick.append(g["round"].radius_mm - h.radius_mm)
            turn += g["angle"]
    if len(thick) < 2:
        return "it has no outer face following the inner one round two axes"
    if max(thick) - min(thick) > BAND_THICKNESS_MM:
        return "its thickness differs from one axis to the next"
    if turn < BAND_TURN_RAD:
        return "it does not close a loop"
    return None


def _possible_belts(ctx: Ctx, report) -> tuple[list[dict], list[dict]]:
    """Parts not named as belts or chains that run as a closed band around round faces of two or more
    other parts on separate parallel axes, the way a belt runs over pulleys or rollers. Their length
    and tension cannot be checked without knowing what they are: each is an unknown. Returns those,
    and the parts that wrap round faces on several axes but are no band, with why."""
    wraps: dict[str, list] = {}
    for (a, b), info in sorted(ctx.pairs().items()):
        if info.unmeasured:
            continue
        for band, other in ((a, b), (b, a)):
            if band not in ctx.robot_set or ctx.kind.get(band) in ("belt", "chain") or ctx.is_fastener(band):
                continue
            arcs = _arcs(ctx, band)
            if not arcs:
                continue
            for s in ctx.rounds(other):
                if not s.convex:
                    continue
                for g in arcs:
                    h = g["round"]
                    if h.parallel(s) and h.axial_overlap(s) > 1e-6 and 0.0 <= h.radius_mm - s.radius_mm <= WRAP_GAP_MM and h.offset_to(s) <= WRAP_AXIS_MM:
                        wraps.setdefault(band, []).append((other, h))
    rows, others = [], []
    for band, ws in sorted(wraps.items()):
        axes: list[tuple] = []
        for other, h in ws:
            for ax in axes:
                if ax[1].offset_to(h) <= WRAP_AXIS_MM:
                    ax[2].add(other)
                    break
            else:
                axes.append((other, h, {other}))
        if len(axes) < 2:
            continue
        over = sorted({o for ax in axes for o in ax[2]})
        spread = max(axes[i][1].offset_to(axes[j][1]) for i in range(len(axes)) for j in range(i + 1, len(axes)))
        row = {"part": band, "wraps": over, "axes": len(axes), "axis_spread_mm": spread}
        no = _not_a_band(ctx, band, axes)
        if no:
            others.append({**row, "why_not": no})
            continue
        rows.append(row)
        parts = sorted({band, *over})
        if not ctx.in_focus(parts):
            continue
        names = ", ".join(ctx.label(o) for o in over[:4]) + (f" and {len(over) - 4} more" if len(over) > 4 else "")
        report.unknowns.append(
            unknown("drivetrain", "possible_belt",
                    f"{ctx.label(band)} wraps round {names} on {len(axes)} parallel axes up to {spread:.1f} mm apart, the way a belt runs "
                    f"over pulleys, but its name does not say belt: its length and tension were not checked.",
                    parts=parts, names=[ctx.name(p) for p in parts], numbers={"axes": float(len(axes)), "axis_spread_mm": spread},
                    reason="a band around round parts on separate axes, not named as a belt or chain")
        )
    return rows, others


def _link_members(ctx: Ctx, occ: str) -> list[str]:
    g = getattr(ctx.snap, "graph", None)
    if g is None:
        return [occ]
    k = g.link_of[g.index[occ]]
    return [o for o in g.link_members[k] if o in ctx.geom_set]


def _drivers(ctx: Ctx, pulley: str) -> list[str]:
    members = set(_link_members(ctx, pulley))
    out = set()
    for m in members:
        for c in ctx.contacts_of(m, measured=True):  # an unmeasured contact is no proof that it drives
            if c not in members and ctx.kind.get(c) in K.ROTARY_ACTUATORS:
                out.add(c)
    return sorted(out)


def _two_driven(ctx: Ctx, report, belt: str, pulleys: list[str], row: dict) -> None:
    driven = {p: _drivers(ctx, p) for p in pulleys}
    row["drivers"] = driven
    powered = [p for p, d in driven.items() if d]
    if len(powered) < 2:
        return
    motors = sorted({m for p in powered for m in driven[p]})
    parts = sorted({belt, *powered, *motors})
    if not ctx.in_focus(parts):
        return
    report.findings.append(
        finding(
            "drivetrain",
            "warning",
            "inferred",
            parts,
            [ctx.name(p) for p in parts],
            f"{ctx.label(belt)} joins {len(powered)} shafts that each have a motor ({', '.join(ctx.label(m) for m in motors)}): "
            "unless they are geared to turn at exactly the same speed they fight each other through the belt.",
            numbers={"driven_pulleys": float(len(powered)), "motors": float(len(motors))},
            limit={"driven_pulleys": 1.0},
            hidden_involved=any(ctx.hidden(p) for p in parts),
            size=float(len(powered)),
            draw={"focus": parts, "label": "two driven shafts"},
        )
    )


def _gears(ctx: Ctx, report) -> list[dict]:
    from jig.snapshot.bvh import box_distance

    gears = [o for o in ctx.robot_ids if ctx.kind.get(o) == "gear"]
    rows = []
    ids, lo, hi = ctx.boxes()
    idx = {o: i for i, o in enumerate(ids)}
    for i, a in enumerate(gears):
        for b in gears[i + 1 :]:
            if box_distance(lo[idx[a]], hi[idx[a]], lo[idx[b]], hi[idx[b]]) > 2.0:
                continue
            za, zb = K.tooth_count(ctx.comp_of[a]), K.tooth_count(ctx.comp_of[b])
            pa, pb = pulley_axis(ctx, a), pulley_axis(ctx, b)
            if pa is None or pb is None:
                rows.append({"gears": [a, b], "check": "not done"})
                report.unknowns.append(unknown("unknowns", "gear_mesh_not_checked", f"{ctx.label(a)} and {ctx.label(b)} are close enough to mesh, but one has no round face to read its axis from (a mesh, for example).", parts=[a, b], names=[ctx.name(a), ctx.name(b)], reason="no round face on a gear"))
                continue
            (ca, aa, ra), (cb, _ab, rb) = pa, pb
            if abs(abs(float(aa @ pb[1])) - 1) > 1e-4:
                continue
            rel = cb - ca
            centre = float(np.linalg.norm(rel - (rel @ aa) * aa))
            if centre > ra + rb + 1.0:
                continue
            if not za or not zb:
                rows.append({"gears": [a, b], "check": "not done"})
                report.unknowns.append(unknown("unknowns", "gear_mesh_not_checked", f"{ctx.label(a)} and {ctx.label(b)} look meshed but a tooth count cannot be read from their names.", parts=[a, b], names=[ctx.name(a), ctx.name(b)], reason="tooth counts come from part numbers or names"))
                continue
            m = (2 * ra / (za + 2) + 2 * rb / (zb + 2)) / 2  # module from tip diameters
            want = m * (za + zb) / 2
            err = centre - want
            rows.append({"gears": [a, b], "teeth": [za, zb], "module_mm": m, "centre_distance_mm": centre, "centre_for_mesh_mm": want})
            if abs(err) <= GEAR_TOL_MODULE * m:
                continue
            parts = sorted([a, b])
            if not ctx.in_focus(parts):
                continue
            report.findings.append(
                finding(
                    "drivetrain",
                    "warning",
                    "measured",
                    parts,
                    [ctx.name(p) for p in parts],
                    f"{ctx.label(a)} ({za}T) and {ctx.label(b)} ({zb}T) are {centre:.2f} mm apart; module {m:.2f} gears mesh at {want:.2f} mm "
                    f"({abs(err):.2f} mm {'too far: they will skip' if err > 0 else 'too close: they will bind'}).",
                    numbers={"centre_distance_mm": centre, "centre_for_mesh_mm": want, "centre_error_mm": err, "module_mm": m},
                    limit={"centre_error_mm": GEAR_TOL_MODULE * m},
                    hidden_involved=ctx.hidden(a) or ctx.hidden(b),
                    size=abs(err),
                    draw={"focus": parts, "centre": ((ca + cb) / 2).tolist(), "segment": [ca.tolist(), cb.tolist()], "label": f"centres {centre:.2f} mm"},
                )
            )
    return rows
