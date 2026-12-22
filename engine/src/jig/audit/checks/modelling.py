"""Modelling errors: shafts not concentric with their bores, parts floating free of everything,
duplicated bodies and parts, and bodies left at the design's default material."""

from __future__ import annotations

import math

import numpy as np

from jig.audit.context import CONCENTRIC_TOL_MM, Ctx
from jig.audit.report import finding, unknown


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    checked: dict = {}
    _concentric(ctx, report, checked)
    _floating(ctx, report, checked)
    _duplicates(ctx, report, checked)
    _default_material(ctx, report, checked)
    report.checked["modelling"] = checked


# ---------------------------------------------------------------- concentricity


def _concentric(ctx: Ctx, report, checked: dict) -> None:
    from jig.audit import geom

    groups: dict[str, list] = {}
    for (a, b), p in sorted(ctx.pairs().items()):
        if p.kind == "misaligned_fit":
            groups.setdefault(p.detail["shaft"], []).append(p)
    rows = []
    for shaft, ps in sorted(groups.items()):
        bores = sorted(p.detail["bore"] for p in ps)
        offset = max(p.detail["offset_mm"] for p in ps)
        total = sum(p.overlap_mm3 for p in ps)
        per = {p.detail["bore"]: p.overlap_mm3 for p in ps}
        # clearance from the shaft to what holds the bores (the plates the bearings sit in)
        holders = set()
        for bo in bores:
            holders |= set(ctx.contacts_of(bo))
        holders -= {shaft, *bores}
        holders = {h for h in holders if (ctx.pair(shaft, h) is None)}
        mount_gap = None
        nearest_mount = None
        for h in sorted(holders):
            d = geom.distance(ctx.shape(shaft), ctx.shape(h)).distance_mm
            if mount_gap is None or d < mount_gap:
                mount_gap, nearest_mount = d, h
        joint_note = _joint_axis_offset(ctx, shaft)
        rows.append({"shaft": shaft, "bores": bores, "offset_mm": offset, "overlap_volume_mm3_by_part": per})
        parts = sorted({shaft, *bores})
        if not ctx.in_focus(parts):
            continue
        numbers = {"axis_offset_mm": offset, "overlap_volume_mm3": total, "bores_off_axis_count": len(bores)}
        if mount_gap is not None:
            numbers["min_clearance_to_mounts_mm"] = mount_gap
        if joint_note is not None:
            numbers["offset_from_joint_axis_mm"] = joint_note[1]
        names = ", ".join(ctx.label(b) for b in bores)
        summary = (
            f"{ctx.label(shaft)} is not concentric with its bores: {offset:.2f} mm off, overlapping {names} "
            f"({total:.1f} mm³ in all)"
            + (f"; it passes {mount_gap:.2f} mm from {ctx.label(nearest_mount)}" if mount_gap is not None else "")
            + "."
        )
        # picture: down the shaft axis at the fit with the largest overlap, where the offset shows as
        # a crescent between shaft and bore
        big = max(ps, key=lambda p: p.overlap_mm3)
        over = ctx.overlap_of(big)
        centre = (over.centre() if over.overlapping else np.asarray(big.point_a)).tolist()
        view = big.detail.get("axis")
        report.findings.append(
            finding(
                "modelling",
                "warning",
                "measured",
                parts,
                [ctx.name(p) for p in parts],
                summary,
                numbers=numbers,
                limit={"axis_offset_mm": CONCENTRIC_TOL_MM},
                hidden_involved=any(ctx.hidden(p) for p in parts),
                size=offset,
                draw={"centre": centre, "label": f"{offset:.2f} mm off axis", "focus": [shaft, big.detail["bore"]], "kind": "concentric",
                      "overlap": True, "view": view, "radius": 1.5 * big.detail["bore_diameter_mm"] + 6.0},
            )
        )
    checked["shafts_off_axis"] = rows
    checked["fits_examined"] = sum(1 for p in ctx.pairs().values() if p.detail.get("shaft"))


def _joint_axis_offset(ctx: Ctx, shaft: str):
    for d in ctx.dofs():
        if d.kind != "rotate" or shaft not in ctx.moved_by(d.joint):
            continue
        rs = [r for r in ctx.rounds(shaft) if r.convex and abs(abs(float(r.axis @ d.axis)) - 1) < 1e-6]
        if not rs:
            continue
        r = max(rs, key=lambda r: r.area_mm2)
        mid = r.origin + r.axis * (r.t0 + r.t1) / 2
        rel = mid - d.origin
        e = float(np.linalg.norm(rel - (rel @ d.axis) * d.axis))
        return d.label, e
    return None


# ---------------------------------------------------------------- floating parts


def _floating(ctx: Ctx, report, checked: dict) -> None:
    from jig.audit import geom

    nodes = list(ctx.robot_ids) + sorted(ctx.field_ids)
    parent = {n: n for n in nodes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in ctx.pairs():
        if a in parent and b in parent:
            parent[find(a)] = find(b)
    groups: dict[str, list[str]] = {}
    for n in ctx.robot_ids:
        groups.setdefault(find(n), []).append(n)
    if not groups:
        checked["floating"] = {"groups": 0}
        return
    main = max(groups.values(), key=lambda g: (len(g), sorted(g)))
    loose = [sorted(g) for g in groups.values() if g is not main]
    loose = sorted(loose)
    # with a focus, only the loose groups that hold a focus part are measured (the others report nothing)
    measured = [g for g in loose if ctx.in_focus(g)]
    found = _nearest(ctx, measured)
    rows = []
    for g in loose:
        if not ctx.in_focus(g):
            rows.append({"parts": g, "nearest": None, "gap_mm": None, "outside_focus": True})
            continue
        nb = found[tuple(g)]
        cut_off = bool(nb) and "cut_off" in nb  # not even the meshes' distance was found in time
        why = nb["why"] if cut_off else None
        nb = None if cut_off else nb
        about = bool(nb) and not nb["exact"]
        best = (geom.Dist(nb["distance_mm"], np.asarray(nb["point_a"]), np.asarray(nb["point_b"]), False), nb["part"], nb["nearest"]) if nb else None
        rows.append({"parts": g, "nearest": best[2] if best else None, "gap_mm": best[0].distance_mm if best else None,
                     **({"within_mm": nb["within_mm"]} if about else {}), **({"not_measured": True} if cut_off else {})})
        d, _m, o = best if best else (None, g[0], None)
        what = ctx.label(g[0]) if len(g) == 1 else f"{len(g)} parts ({ctx.label(g[0])} and others)"
        verb = "touches nothing" if len(g) == 1 else "touch only each other"
        gap = (f"about {d.distance_mm:.1f} mm" if about else f"{d.distance_mm:.2f} mm") if d else ""
        if d:
            summary = f"{what} {verb}: {'it floats' if len(g) == 1 else 'they float'} {gap} from {ctx.label(o)}, the nearest part."
        else:
            summary = f"{what} {verb}."
        if about:
            summary += f" The gap is from the meshes, within {nb['within_mm']:.1f} mm: its exact measurement {nb['why']}."
        elif cut_off:
            summary += f" How far the nearest part is was not measured: the search {why}."
        parts = sorted(g + ([o] if o else []))
        report.findings.append(
            finding(
                "modelling",
                "warning",
                "measured",
                parts,
                [ctx.name(p) for p in parts],
                summary,
                numbers={"gap_mm": d.distance_mm, **({"gap_within_mm": nb["within_mm"]} if about else {})} if d else {},
                limit={"gap_mm": ctx.opt.contact_tol_mm},
                hidden_involved=any(ctx.hidden(p) for p in parts),
                size=d.distance_mm if d else 0.0,
                draw={"segment": [d.point_a.tolist(), d.point_b.tolist()] if d else None, "centre": ((d.point_a + d.point_b) / 2).tolist() if d else None, "label": f"gap {gap}" if d else "", "focus": g},
            )
        )
    checked["floating"] = {"connected_groups": len(groups), "main_group_parts": len(main), "loose_groups": rows, "touch_tolerance_mm": ctx.opt.contact_tol_mm}


GAP_BUDGET_S = 60.0  # CPU per worker for the exact gaps of all loose groups; past it, the meshes' distance


def _nearest(ctx: Ctx, groups: list[list[str]]) -> dict[tuple, dict | None]:
    """The part nearest each loose group and the gap. The coarse meshes give each group's few
    candidates (shortlist_task); those are measured exactly, each within Options.exact_cap_s, as an
    exact distance between two detailed parts can take minutes. A group none of whose candidates
    settles in time keeps the meshes' distance, marked not exact, with how far off it can be."""
    from jig.audit import parallel

    cap = ctx.opt.exact_cap_s
    keys = [tuple(g) for g in groups]
    short = dict(zip(keys, parallel.run_capped(ctx, "jig.audit.checks.modelling.shortlist_task", groups, cap)))
    pairs = [(r[2], r[3]) for k in keys if isinstance(short[k], list) for r in short[k]]
    budget = None if cap is None else GAP_BUDGET_S * max(1, ctx.opt.workers)
    exact = dict(zip(pairs, parallel.run_capped(ctx, "jig.audit.checks.modelling.gap_task", pairs, cap, budget_cpu_s=budget,
                                               min_tasks=1)))  # even one is stopped at its limit
    late = sum(1 for r in [*short.values(), *exact.values()] if getattr(r, "deadline", False))
    if late:
        ctx.note_cut("gaps of floating parts", late)
    out: dict[tuple, dict | None] = {}
    for k in keys:
        rows = short[k]
        if not isinstance(rows, list) or not rows:
            out[k] = None if isinstance(rows, list) else {"cut_off": True, "why": parallel.why_not(rows)}
            continue
        cands = []
        for low, dm, m, o, pa, pb, dev in rows:
            r = exact[(m, o)]
            if isinstance(r, dict):
                cands.append((r["distance_mm"], {**r, "part": m, "nearest": o, "exact": True}))
            else:
                cands.append((dm, {"distance_mm": dm, "point_a": pa, "point_b": pb, "part": m, "nearest": o, "exact": False, "within_mm": dev, "why": parallel.why_not(r)}))
        best = min(cands, key=lambda c: c[0])
        # exact only if no unmeasured candidate could be nearer
        unsure = [(low, c[1]["why"]) for (low, *_), c in zip(rows, cands) if not c[1]["exact"] and low < best[0]]
        nearer = [low for low, _ in unsure]
        if best[1]["exact"] and nearer:
            best = (best[0], {**best[1], "exact": False, "within_mm": best[0] - min(nearer), "why": f"of a part that may be nearer {min(unsure)[1]}"})
        out[k] = best[1]
    return out


def shortlist_task(ctx: Ctx, group: list[str]) -> list[tuple]:
    """The parts that may be nearest a loose group: (lower bound, mesh distance, group part, other
    part, points, how far the mesh distance can be off), nearest first. Candidates are taken in
    order of their (padded, so conservative) box distance, until the next box is further than the
    nearest mesh distance can really be."""
    from jig.audit import contact
    from jig.snapshot.bvh import box_distance

    ids, lo, hi = ctx.boxes()
    idx = {o: i for i, o in enumerate(ids)}
    gs = set(group)
    glo = np.min([lo[idx[o]] for o in group], axis=0)
    ghi = np.max([hi[idx[o]] for o in group], axis=0)
    radius = 5.0
    seen: dict[tuple[str, str], tuple] = {}
    upper = np.inf
    while radius < 1e5:
        near = [o for o in ctx.snap.near_box(glo, ghi, radius) if o in idx and o not in gs]
        for bd, m, o in sorted((box_distance(lo[idx[m]], hi[idx[m]], lo[idx[o]], hi[idx[o]]), m, o) for o in near for m in group):
            if bd >= upper:
                break
            if (m, o) not in seen:
                dm, pa, pb, dev = contact.mesh_gap(ctx, m, o)
                seen[(m, o)] = (max(0.0, dm - dev), dm, m, o, np.asarray(pa).tolist(), np.asarray(pb).tolist(), dev)
                upper = min(upper, dm + dev)
        # every part whose box is within `radius` of the group's box was examined; the snapshot's
        # boxes contain their parts, so a nearer one cannot lie outside
        if upper <= radius:
            break
        radius *= 4
    return sorted(r for r in seen.values() if r[0] <= upper)


def gap_task(ctx: Ctx, pair) -> dict:
    """Exact distance between two parts in the saved pose, with its closest points."""
    from jig.audit import geom

    d = geom.distance(ctx.shape(pair[0]), ctx.shape(pair[1]))
    return {"distance_mm": d.distance_mm, "point_a": d.point_a.tolist(), "point_b": d.point_b.tolist()}


# ---------------------------------------------------------------- duplicates


def bodies_task(ctx: Ctx, cid: str) -> list[tuple[int, int, float, bool]] | None:
    """Pairs of a component's bodies that share volume: (i, j, shared mm3, the same solid twice).
    None when its solids cannot be matched to its bodies (a body of two lumps, a mesh), so nothing was
    compared."""
    from jig.audit import geom, shared

    out = []
    sols = geom.solids(ctx.local_shape(cid))
    if len(sols) != len(ctx.snap.components[cid].bodies):
        return None
    boxes = [geom.bbox(s) for s in sols]
    vols = [geom.volume(s) for s in sols]
    for i in range(len(sols)):
        for j in range(i + 1, len(sols)):
            if not _boxes_touch(boxes[i], boxes[j]):
                continue
            v = shared.between(sols[i], sols[j], volume_tol_mm3=ctx.opt.volume_tol_mm3).volume_mm3
            if math.isnan(v) or v > ctx.opt.volume_tol_mm3:
                same = abs(vols[i] - vols[j]) <= 1e-6 * max(vols[i], vols[j], 1.0) and v >= 0.999 * min(vols[i], vols[j])
                out.append((i, j, v, bool(same)))
    return out


def _duplicates(ctx: Ctx, report, checked: dict) -> None:
    from jig.audit import parallel

    rows = []
    seen_comp = set()
    many = sorted({ctx.occ[o].component for o in ctx.robot_ids if len(ctx.comp_of[o].bodies) > 1})
    shared = dict(zip(many, parallel.run_capped(ctx, "jig.audit.checks.modelling.bodies_task", many, ctx.opt.exact_cap_s)))
    if any(getattr(r, "deadline", False) for r in shared.values()):
        ctx.note_cut("parts with several bodies", sum(1 for r in shared.values() if getattr(r, "deadline", False)))
    unsure = [c for c in many if not isinstance(shared[c], list) or any(math.isnan(v) for _i, _j, v, _s in shared[c])]
    occs = sorted(o for o in ctx.robot_ids if ctx.occ[o].component in set(unsure))
    if occs and ctx.in_focus(occs):
        names = sorted({ctx.snap.components[c].name for c in unsure})
        whys = "; ".join(sorted({f"the check {w}" if (w := parallel.why_not(shared[c])) else "its bodies do not match the solids imported" if shared[c] is None else "the geometry kernel could not compute it" for c in unsure}))
        report.unknowns.append(unknown(
            "modelling", "bodies_not_compared",
            f"Whether the bodies inside {len(unsure)} part(s) overlap one another was not measured ({whys}): "
            f"{', '.join(names[:6])}{' ...' if len(names) > 6 else ''}. Overlapping bodies count their volume and mass twice.",
            parts=occs[:40], names=[ctx.name(o) for o in occs[:40]], numbers={"parts": len(unsure)}, reason="body overlap not measured"))
    for o in ctx.robot_ids:
        cid = ctx.occ[o].component
        if cid in seen_comp:
            continue
        seen_comp.add(cid)
        comp = ctx.comp_of[o]
        if len(comp.bodies) < 2:
            continue
        if isinstance(shared[cid], list):
            for i, j, v, same in shared[cid]:
                if math.isnan(v):
                    continue
                occs = sorted(x for x in ctx.robot_ids if ctx.occ[x].component == cid)
                rows.append({"component": cid, "bodies": [comp.bodies[i].name, comp.bodies[j].name], "overlap_volume_mm3": v, "identical": same})
                if not ctx.in_focus(occs):
                    continue
                mass = sum(b.mass_g or 0.0 for b in comp.bodies)
                if same:
                    summary = (
                        f"{comp.name} has two identical bodies ({comp.bodies[i].name}, {comp.bodies[j].name}) in the same place: "
                        f"one is a duplicate and counts its {comp.bodies[j].mass_g or 0:.0f} g twice."
                    )
                else:
                    summary = f"Bodies {comp.bodies[i].name} and {comp.bodies[j].name} of {comp.name} overlap by {v:.1f} mm³; the part's volume and mass count that twice."
                report.findings.append(
                    finding(
                        "modelling",
                        "warning",
                        "measured",
                        occs,
                        [ctx.name(x) for x in occs],
                        summary,
                        numbers={"overlap_volume_mm3": v, "body_count": len(comp.bodies), "mass_g": mass},
                        limit={"overlap_volume_mm3": 0.0},
                        hidden_involved=any(ctx.hidden(x) for x in occs),
                        size=v / 1000.0,
                        draw={"focus": occs[:1], "label": "duplicate body", "kind": "part"},
                    )
                )
    for (a, b), p in sorted(ctx.pairs().items()):
        if p.kind != "duplicate" or not ctx.in_focus([a, b]):
            continue
        rows.append({"parts": [a, b], "overlap_volume_mm3": p.overlap_mm3})
        report.findings.append(
            finding(
                "modelling",
                "warning",
                "measured",
                [a, b],
                [ctx.name(a), ctx.name(b)],
                f"{ctx.label(a)} and {ctx.label(b)} are the same part in the same place ({p.overlap_mm3:.1f} mm³ shared): one is a duplicate.",
                numbers={"overlap_volume_mm3": p.overlap_mm3},
                limit={"overlap_volume_mm3": 0.0},
                hidden_involved=ctx.hidden(a) or ctx.hidden(b),
                size=p.overlap_mm3 / 1000.0,
                draw={"focus": [a, b], "label": "duplicate", "kind": "part"},
            )
        )
    checked["duplicates"] = rows


def _boxes_touch(b1, b2) -> bool:
    return bool(np.all(b1[0] <= b2[1] + 1e-6) and np.all(b2[0] <= b1[1] + 1e-6))


# ---------------------------------------------------------------- default material


def _default_material(ctx: Ctx, report, checked: dict) -> None:
    """Bodies left at the design's default material. One component: one finding. More: one finding
    for them all, heaviest first, with the mass they carry (a real robot can have hundreds). Always
    over the whole robot, focus or not: the finding is about the robot's mass (an incremental
    audit replaces it rather than carrying it over; a caller with a focus keeps it when it names a
    focus part)."""
    dm = ctx.snap.manifest.default_material
    checked["default_material"] = dm
    if not dm:
        checked["default_material_note"] = "the snapshot does not name the design's default material"
        return
    seen = set()
    rows = []
    for o in ctx.robot_ids:
        cid = ctx.occ[o].component
        if cid in seen:
            continue
        seen.add(cid)
        comp = ctx.comp_of[o]
        bodies = [b for b in comp.bodies if b.material == dm]
        if not bodies:
            continue
        occs = sorted(x for x in ctx.robot_ids if ctx.occ[x].component == cid)
        mass = sum(b.mass_g or 0.0 for b in bodies)
        rows.append({"component": cid, "name": comp.name, "bodies": [b.name for b in bodies], "occurrences": len(occs),
                     "mass_g": mass, "mass_all_g": mass * len(occs), "_occs": occs, "_bodies": len(bodies)})
    shown = rows
    if len(shown) == 1:
        r = shown[0]
        occs = r["_occs"]
        report.findings.append(
            finding(
                "modelling",
                "warning",
                "inferred",
                occs,
                [ctx.name(x) for x in occs],
                f"{r['name']} is still at the design's default material ({dm}); if that is not what it is made of, "
                f"its {r['mass_g']:.0f} g mass and the robot's centre of mass are wrong.",
                numbers={"mass_g": r["mass_g"], "bodies_at_default": float(r["_bodies"])},
                hidden_involved=any(ctx.hidden(x) for x in occs),
                size=r["mass_g"] / 1000.0,
                draw={"focus": occs, "label": f"material: {dm}", "kind": "part"},
            )
        )
    elif shown:
        shown.sort(key=lambda r: (-r["mass_all_g"], r["name"]))
        at = sum(r["mass_all_g"] for r in shown)
        total = sum(sum(b.mass_g or 0.0 for b in ctx.comp_of[o].bodies) for o in ctx.robot_ids)
        occs = sorted({o for r in shown for o in r["_occs"]})
        def label(r):
            times = f" x{r['occurrences']}" if r["occurrences"] > 1 else ""
            return f"{r['name']}{times} {r['mass_all_g'] / 1000:.2f} kg"

        top = ", ".join(label(r) for r in shown[:5])
        more = f" and {len(shown) - 5} more" if len(shown) > 5 else ""
        share = f" of the robot's {total / 1000:.1f} kg" if total > 0 else ""
        report.findings.append(
            finding(
                "modelling",
                "warning",
                "inferred",
                occs,
                [ctx.name(x) for x in occs],
                f"{len(shown)} parts are still at the design's default material ({dm}), {at / 1000:.1f} kg{share}: "
                f"{top}{more}. If that is not what they are made of, the robot's mass and centre of mass are wrong.",
                numbers={"components_at_default": float(len(shown)), "mass_at_default_g": at, "robot_mass_g": total,
                         "share_at_default": at / total if total > 0 else 0.0},
                hidden_involved=any(ctx.hidden(x) for x in occs),
                size=at / 1000.0,
                draw={"focus": shown[0]["_occs"], "label": f"material: {dm}", "kind": "part"},
            )
        )
    for r in rows:
        del r["_occs"], r["_bodies"]
    checked["at_default_material"] = rows
