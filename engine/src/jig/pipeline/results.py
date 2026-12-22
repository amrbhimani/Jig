"""Short stage results for agents (spec 11: engine tools return short JSON).

Each stage writes two files:

- ``stage-<stage>.json``: what an agent reads. Status, counts, every failure and unknown with its
  message (the message carries the numbers), the tightest margins among the checks that passed,
  the unknowns the CAD cannot show (in the audit's words), contacts with moving parts and joint
  positions that were not checked (jig.pipeline.moving), and a status per check.
- ``stage-<stage>.detail.json``: every check's full result (measured values, limits, audit
  findings, assumptions), for when the summary is not enough.

``headline(result)`` reduces one check to {value, limit, unit, margin_ratio} where the check has
one number that decides it; margin_ratio is how far the value is from its limit as a fraction of
the limit (0 at the limit, negative past it).
"""

from __future__ import annotations

from jig.pipeline import moving

TIGHTEST = 3  # margins listed in a stage summary


def _ratio(value: float, limit: float, at_least: bool) -> float | None:
    if limit is None or value is None:
        return None
    scale = abs(limit) if abs(limit) > 1e-12 else 1.0
    return (value - limit) / scale if at_least else (limit - value) / scale


def headline(r: dict) -> dict | None:
    """The deciding number of a check, its limit and how much room is left, or None."""
    m, lim, kind = r.get("measured") or {}, r.get("limit") or {}, r.get("kind")
    if kind == "clearance":
        c = m.get("closest")
        v = c["clearance_mm"] if c else m.get("clearance_at_least_mm")
        if v is None:
            return None
        out = {"value": v, "limit": lim.get("min_mm"), "unit": "mm", "what": "closest clearance to a part that moves against it"}
        if c:
            out["parts"] = c["parts"]
            out["pose"] = c.get("pose", {})
        else:
            out["at_least"] = True
        out["margin_ratio"] = _ratio(v, lim.get("min_mm"), True)
        return out
    if "margin" in r and isinstance(r["margin"], dict) and r["margin"].get("safety_factor") is not None:
        mg = r["margin"]
        return {"value": mg["safety_factor"], "limit": mg.get("required_safety_factor"), "unit": "safety factor",
                "what": mg.get("governing"), "margin_ratio": _ratio(mg["safety_factor"], mg.get("required_safety_factor"), True)}
    if kind == "volume_range" and "volume_mm3" in m:
        v, lo, hi = m["volume_mm3"], lim.get("min_mm3"), lim.get("max_mm3")
        room = min(v - lo, hi - v)
        return {"value": v, "limit": [lo, hi], "unit": "mm3", "what": "volume", "margin_ratio": room / max(hi - lo, 1e-9)}
    if kind == "bounding_box" and "size_mm" in m and "size_mm" in lim:
        dev = max(abs(a - b) for a, b in zip(m["size_mm"], lim["size_mm"]))
        tol = lim.get("tolerance_mm") or 0.0
        return {"value": dev, "limit": tol, "unit": "mm", "what": "largest size difference",
                "margin_ratio": _ratio(dev, tol, False) if tol else None}
    if kind == "keep_out" and isinstance(m.get("distance_mm"), (int, float)):
        out = {"value": m["distance_mm"], "limit": lim.get("min_mm", 0.0), "unit": "mm", "what": "distance from the keep-out box"}
        if lim.get("min_mm"):
            out["margin_ratio"] = _ratio(m["distance_mm"], lim["min_mm"], True)
        else:
            out["margin_ratio"] = None
        if "closest_pose" in m:
            out["pose"] = m["closest_pose"]
        return out
    if kind == "print_orientation" and "bed_contact_area_mm2" in m:
        return {"value": m["bed_contact_area_mm2"], "limit": lim.get("min_contact_area_mm2"), "unit": "mm2", "what": "bed contact area",
                "margin_ratio": _ratio(m["bed_contact_area_mm2"], lim.get("min_contact_area_mm2"), True)}
    if kind in ("interface", "shared_interface"):
        rows = m.get("holes") or m.get("points") or []
        offs = [x["offset_mm"] for x in rows if isinstance(x.get("offset_mm"), (int, float))]
        if offs:
            tol = lim.get("position_tolerance_mm")
            return {"value": max(offs), "limit": tol, "unit": "mm", "what": "largest hole offset",
                    "margin_ratio": _ratio(max(offs), tol, False)}
    if kind == "tool_access":
        rows = m.get("screws") or []
        need = lim.get("driver_length_mm") or {}
        rows = [x for x in rows if need.get(x["screw"])]
        if rows:
            x = min(rows, key=lambda x: x["clear_length_mm"] / need[x["screw"]])
            v, n = x["clear_length_mm"], need[x["screw"]]
            if not x.get("blocked_by") and v >= n:
                # the clear length is measured up to the driver's length: nothing in the way, no margin to rank
                return {"value": v, "limit": n, "unit": "mm", "what": "clear driver length (nothing in the way)", "margin_ratio": None}
            return {"value": v, "limit": n, "unit": "mm", "what": "clear driver length", "margin_ratio": _ratio(v, n, True)}
    return None


def stage_summary(stage: str, results: list[dict], *, status: str, counts: dict, rerun: list[str], time_s: float,
                  to_reviewer: list[str] | None = None) -> dict:
    """The short stage file: failures and unknowns with their messages, the tightest margins."""
    out: dict = {"stage": stage, "status": status, "counts": counts, "rerun": rerun, "time_s": time_s,
                 "detail": f"stage-{stage}.detail.json", "checks": {r["id"]: r["status"] for r in results}}
    bad = [{"id": r["id"], "message": r.get("message")} for r in results if r["status"] in ("fail", "unknown", "borderline", "accepted")]
    if bad:
        out["not_passed"] = bad
    tight = []
    for r in results:
        if r["status"] != "pass":
            continue
        h = headline(r)
        if h and h.get("margin_ratio") is not None:
            tight.append({"id": r["id"], **{k: v for k, v in h.items() if k in ("what", "value", "limit", "unit", "margin_ratio", "at_least")}})
    tight.sort(key=lambda t: t["margin_ratio"])
    if tight:
        out["tightest"] = tight[:TIGHTEST]
    seen, unknowns = set(), []
    for r in results:
        for u in r.get("unknowns") or []:
            text = u.get("summary") or u.get("reason") if isinstance(u, dict) else str(u)
            if text and text not in seen:
                seen.add(text)
                unknowns.append(text)
    if unknowns:
        out["unknowns"] = unknowns
    for key in moving.KEYS:  # not failures, and not to be passed over: the planner puts them to the user
        rows = moving.texts(results, key)
        if rows:
            out[key] = rows
    if to_reviewer:
        out["to_reviewer"] = to_reviewer
    return out
