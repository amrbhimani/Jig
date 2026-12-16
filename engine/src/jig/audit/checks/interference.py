"""Static interference: parts that overlap in the saved pose.

Coarse: box tree pairs within the contact tolerance. Exact: OpenCascade distance, then the shared
solid for pairs at distance zero. Intended overlaps (press fits, threads) and contacts are counted
and listed in `checked`; overlaps that are modelling errors (a shaft off its bore's axis, a part
placed twice) go to the modelling check when it runs, and are reported here when it does not."""

from __future__ import annotations

import numpy as np

from jig.audit.context import INTENDED_OVERLAP, Ctx
from jig.audit.report import finding

MODELLING_KINDS = {"misaligned_fit", "duplicate"}


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    from jig.audit import geom

    pairs = ctx.pairs()
    contacts: dict[str, int] = {}
    excluded = []
    deferred = []
    clashes = 0
    for (a, b), info in sorted(pairs.items()):
        if not info.overlapping:
            contacts[info.kind] = contacts.get(info.kind, 0) + 1
            continue
        if info.kind in INTENDED_OVERLAP:
            excluded.append({"parts": [a, b], "kind": info.kind, "overlap_volume_mm3": info.overlap_mm3, **_fit_numbers(info)})
            continue
        if info.kind in MODELLING_KINDS and "modelling" in enabled:
            deferred.append({"parts": [a, b], "kind": info.kind, "overlap_volume_mm3": info.overlap_mm3, "reported_by": "modelling"})
            continue
        if not ctx.in_focus([a, b]):
            continue
        clashes += 1
        shp = ctx.overlap_shape(info)
        dep = geom.overlap_depth(ctx.shape(a), ctx.shape(b), shp) if shp is not None else None
        _, centre = geom.volume_centroid(shp) if shp is not None else (0.0, (info.point_a + info.point_b) / 2)
        numbers = {"overlap_volume_mm3": info.overlap_mm3}
        if dep is not None:
            numbers["overlap_depth_mm"] = dep.depth_mm
        flexible = ctx.is_flexible(a) or ctx.is_flexible(b)
        hidden = ctx.hidden(a) or ctx.hidden(b)
        what = {"misaligned_fit": "sits off the axis of", "duplicate": "is placed twice on top of"}.get(info.kind, "overlaps")
        depth_txt = f" {dep.depth_mm:.2f} mm deep" if dep is not None else ""
        summary = (
            f"{ctx.label(a)} {what} {ctx.label(b)} in the saved pose: {info.overlap_mm3:.1f} mm³{depth_txt}"
            + (" (a flexible part: check it is meant to deform)" if flexible else "")
            + "."
        )
        report.findings.append(
            finding(
                "interference",
                "warning" if flexible else "blocker",
                "measured",
                [a, b],
                [ctx.name(a), ctx.name(b)],
                summary,
                numbers=numbers,
                limit={"overlap_volume_mm3": 0.0},
                hidden_involved=hidden,
                size=dep.depth_mm if dep is not None else info.overlap_mm3,
                draw={
                    "centre": np.asarray(centre).tolist(),
                    "segment": [dep.point_from.tolist(), dep.point_to.tolist()] if dep is not None else None,
                    "label": f"overlap {dep.depth_mm:.2f} mm" if dep is not None else "overlap",
                    "focus": [a, b],
                    "overlap": True,
                },
            )
        )
    report.checked["interference"] = {
        "pairs_tested": ctx.checked_pair_candidates,
        "touching_pairs": sum(contacts.values()),
        "contacts_by_kind": dict(sorted(contacts.items())),
        "contacts": contact_list(ctx),
        "intended_overlaps_excluded": len(excluded),
        "intended_overlaps": excluded,
        "deferred_to_modelling": deferred,
        "clashes": clashes,
        "contact_tolerance_mm": ctx.opt.contact_tol_mm,
        "overlap_noise_mm3": ctx.opt.volume_tol_mm3,
        "pose": "saved",
        "hidden_parts_included": True,
        "field_included": True,
    }


def _fit_numbers(info) -> dict:
    d = info.detail or {}
    out = {}
    for k in ("offset_mm", "interference_mm", "shaft_diameter_mm", "bore_diameter_mm"):
        if k in d:
            out[k] = d[k]
    return out


def contact_list(ctx: Ctx) -> list[dict]:
    """Every touching pair with its kind and gap (listed in the report so each exclusion can be read)."""
    return [
        {"parts": [a, b], "kind": i.kind, "gap_mm": round(float(i.distance_mm), 4)}
        for (a, b), i in sorted(ctx.pairs().items())
        if not i.overlapping
    ]
