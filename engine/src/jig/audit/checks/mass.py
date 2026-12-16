"""Mass: total, centre of mass and mass by subsystem, from each body's recorded mass (or its
density times its volume). Parts whose mass cannot be known are listed as unknowns. This check
reports numbers in `checked`; it raises no findings (wrong materials are modelling findings)."""

from __future__ import annotations

import numpy as np

from jig.audit.context import Ctx, base_name
from jig.audit.report import unknown


def part_mass(comp) -> tuple[float, bool]:
    """(grams, known) for one occurrence of a component."""
    total, known = 0.0, True
    for b in comp.bodies:
        if b.mass_g is not None:
            total += b.mass_g
        elif b.density_g_per_cm3 is not None and b.volume_mm3 is not None:
            total += b.density_g_per_cm3 * b.volume_mm3 / 1000.0
        else:
            known = False
    return total, known


def subsystem(ctx: Ctx, occ_id: str) -> str:
    o = ctx.occ[occ_id]
    while o.parent is not None:
        o = ctx.occ[o.parent]
    return base_name(o.name)


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    total = 0.0
    moment = np.zeros(3)
    by_sub: dict[str, float] = {}
    missing = []
    com_inferred = []
    for o in ctx.robot_ids:
        comp = ctx.comp_of[o]
        m, known = part_mass(comp)
        if not known:
            missing.append(o)
        if m <= 0:
            continue
        pl = ctx.placement(o)
        if comp.source is not None:
            c_local = np.asarray(comp.source.com_mm, dtype=float)
        else:
            ref = comp.geometry.mesh
            c_local = (np.asarray(ref.bbox_min_mm) + np.asarray(ref.bbox_max_mm)) / 2
            com_inferred.append(o)
        c = pl[:3, :3] @ c_local + pl[:3, 3]
        total += m
        moment += m * c
        s = subsystem(ctx, o)
        by_sub[s] = by_sub.get(s, 0.0) + m
    com = (moment / total).tolist() if total > 0 else None
    report.checked["mass"] = {
        "total_mass_g": total,
        "centre_of_mass_mm": com,
        "mass_by_subsystem_g": dict(sorted(by_sub.items(), key=lambda kv: -kv[1])),
        "parts_with_unknown_mass": missing,
        "parts_with_estimated_centre": com_inferred,
        "pose": "saved",
        "hidden_parts_included": True,
        "not_in_cad": "wires, fasteners not modelled, electronics not modelled are not counted",
    }
    if missing:
        comps = sorted({ctx.comp_of[o].name for o in missing})
        report.unknowns.append(
            unknown(
                "unknowns",
                "mass_unknown",
                f"{len(missing)} part(s) have no material or mass ({', '.join(comps[:5])}{'...' if len(comps) > 5 else ''}): the total mass and centre of mass leave them out.",
                parts=missing,
                names=[ctx.name(o) for o in missing],
                numbers={"parts": float(len(missing))},
                reason="no material, density or mass recorded on the body",
            )
        )
