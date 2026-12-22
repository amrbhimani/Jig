"""Which checks a brief asks for, what each depends on, and what an edit reaches.

Every check (one per requirement, plus one per shared interface and one style check per placed
part) gets a dependency record built only from the brief pieces it reads. Its fingerprint is
the hash of that record plus the content of the part files and the snapshot it reads. An edit
reruns exactly the checks whose fingerprint changed; everything else is reused.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

from jig.pipeline.brief import Brief, canonical, stage_of, validate_data


@dataclass
class CheckPlan:
    id: str
    stage: str
    kind: str
    parts: list[str]
    deps: dict = field(default_factory=dict)
    geometry_of: list[str] = field(default_factory=list)  # part files it reads
    uses_snapshot: bool = False


def _geometry(p) -> dict:
    return {"file": p.filename, "params": dict(sorted(p.params.items()))}


def _dump(m) -> Any:
    return None if m is None else m.model_dump(mode="json")


def plan_checks(brief: Brief) -> list[CheckPlan]:
    placed = [p for p in brief.parts if p.placement is not None]
    plans: list[CheckPlan] = []

    def all_placed() -> dict:
        return {p.id: {"geometry": _geometry(p), "placement": _dump(p.placement)} for p in placed}

    for r in brief.requirements:
        st = stage_of(r)
        deps: dict = {"requirement": _dump(r)}
        parts: list[str] = []
        geom: list[str] = []
        snap = False
        pid = getattr(r, "part", None)
        if st == "part":
            p = brief.part(pid)
            parts = [pid]
            geom = [pid]
            deps["geometry"] = _geometry(p)
            if r.kind in ("material", "mass_limit"):
                deps["material"] = {"material": p.material, "density_g_cm3": p.density()[0]}
            if r.kind in ("bed_fit", "print_orientation"):
                deps["orientation"] = _dump(p.print_orientation)
            if r.kind == "bed_fit" and r.bed_mm is None:
                deps["printer"] = _dump(brief.team.printer)
        elif st == "fit":
            snap = True
            if brief.removed():
                deps["removed"] = dict(sorted(brief.removed().items()))
            if r.kind in ("interface", "keep_out"):
                p = brief.part(pid)
                parts = geom = [pid]
                deps["part"] = {"geometry": _geometry(p), "placement": _dump(p.placement)}
            else:
                # clashes, clearances and driver paths can involve any placed new part
                if r.kind == "clearance":
                    parts = list(r.parts) if r.parts else [p.id for p in placed]
                else:
                    parts = sorted({s.part for s in r.screws if s.part} | {p.id for p in placed})
                geom = [p.id for p in placed]
                deps["placed"] = all_placed()
            if r.kind == "clearance":  # what the brief joins on purpose: contacts that are not asked about
                joined = [[q.id, q.part, q.occurrence] for q in brief.requirements if q.kind == "interface"] + [[i.id, *i.parts] for i in brief.interfaces]
                if joined:
                    deps["joined"] = joined
            acc = [_dump(a) for a in brief.accepted if a.requirement == r.id]
            if acc:
                deps["accepted"] = acc
            names = list(getattr(r, "motions", []))
            if names:
                deps["motions"] = {n: _dump(brief.motion(n)) for n in names}
        else:  # physics
            p = brief.part(pid)
            parts = geom = [pid]
            deps["geometry"] = _geometry(p)
            deps["material"] = {"material": p.material, "density_g_cm3": p.density()[0]}
            deps["orientation"] = _dump(p.print_orientation)
            deps["print_settings"] = _dump(brief.team.print_settings)
        plans.append(CheckPlan(r.id, st, r.kind, parts, deps, geom, snap))
    for itf in brief.interfaces:
        deps = {
            "interface": _dump(itf),
            "parts": {pid: {"geometry": _geometry(brief.part(pid)), "placement": _dump(brief.part(pid).placement)} for pid in itf.parts},
            "placed": all_placed(),  # keep-out zones may be filled by any new part
        }
        if brief.removed():
            deps["removed"] = dict(sorted(brief.removed().items()))
        plans.append(CheckPlan(itf.id, "fit", "shared_interface", list(itf.parts), deps, [p.id for p in placed], True))
    for p in brief.parts:
        deps = {
            "part": {"geometry": _geometry(p), "placement": _dump(p.placement), "material": p.material},
            "style": _dump(brief.style),
        }
        plans.append(CheckPlan(f"style:{p.id}", "fit", "style", [p.id], deps, [p.id], True))
    return plans


CHECKS_VERSION = 13  # bump when a check's code changes what it reports, so cached results are redone


def fingerprint(plan: CheckPlan, file_hashes: dict[str, str] | None = None, snapshot_id: str | None = None) -> str:
    rec = {"deps": plan.deps, "checks_version": CHECKS_VERSION}
    if file_hashes is not None:
        rec["files"] = {pid: file_hashes.get(pid) for pid in sorted(plan.geometry_of)}
    if plan.uses_snapshot:
        rec["snapshot"] = snapshot_id
    return hashlib.sha256(canonical(rec).encode("utf-8")).hexdigest()


def _leaves(old, new, where: str, out: list[dict]) -> None:
    """Every value that differs between two JSON trees, with where it is."""
    if isinstance(old, dict) and isinstance(new, dict):
        for k in sorted(set(old) | set(new)):
            _leaves(old.get(k), new.get(k), f"{where}.{k}" if where else k, out)
    elif isinstance(old, list) and isinstance(new, list) and len(old) == len(new) and any(isinstance(x, (dict, list)) for x in old + new):
        for i, (a, b) in enumerate(zip(old, new)):
            _leaves(a, b, f"{where}[{i}]", out)
    elif canonical(old) != canonical(new):
        out.append({"where": where, "old": old, "new": new})


def restate(old_raw: dict, new_raw: dict) -> list[dict]:
    """An edit in plain terms: each changed value with its old and new value, keyed by part id,
    requirement id, motion name or interface id (so a reordering is not a change)."""
    out: list[dict] = []
    for key, ident in (("parts", "id"), ("requirements", "id"), ("motions", "name"), ("interfaces", "id")):
        o = {x.get(ident): x for x in old_raw.get(key, [])}
        n = {x.get(ident): x for x in new_raw.get(key, [])}
        for k in sorted(set(o) | set(n), key=str):
            if k not in o:
                out.append({"where": f"{key}[{k}]", "old": None, "new": "added"})
            elif k not in n:
                out.append({"where": f"{key}[{k}]", "old": "present", "new": "removed"})
            else:
                _leaves(o[k], n[k], f"{key}[{k}]", out)
    for key in ("team", "style"):
        _leaves(old_raw.get(key), new_raw.get(key), key, out)
    return [r for r in out if not r["where"].endswith((".text", ".source", ".note"))]


def _changed_keys(a: dict, b: dict) -> list[str]:
    keys = sorted(set(a) | set(b))
    return [k for k in keys if canonical(a.get(k)) != canonical(b.get(k))]


def diff_briefs(old_raw: dict, new_raw: dict) -> dict:
    """What an edit changes and which checks and stages it reaches (from the briefs alone;
    the runner also compares part files and the snapshot)."""
    old_b, new_b = validate_data(old_raw), validate_data(new_raw)
    changes: dict[str, Any] = {}
    old_r = {r.id: _dump(r) for r in old_b.requirements}
    new_r = {r.id: _dump(r) for r in new_b.requirements}
    req = {
        "added": sorted(set(new_r) - set(old_r)),
        "removed": sorted(set(old_r) - set(new_r)),
        "changed": sorted(k for k in set(old_r) & set(new_r) if canonical(old_r[k]) != canonical(new_r[k])),
    }
    if any(req.values()):
        changes["requirements"] = req
    old_p = {p.id: _dump(p) for p in old_b.parts}
    new_p = {p.id: _dump(p) for p in new_b.parts}
    parts = {}
    for pid in sorted(set(old_p) | set(new_p)):
        if pid not in old_p:
            parts[pid] = ["added"]
        elif pid not in new_p:
            parts[pid] = ["removed"]
        else:
            ks = _changed_keys(old_p[pid], new_p[pid])
            if ks:
                parts[pid] = ks
    if parts:
        changes["parts"] = parts
    for key in ("motions", "interfaces"):
        o = {x.get("name") if key == "motions" else x.get("id"): x for x in old_raw.get(key, [])}
        n = {x.get("name") if key == "motions" else x.get("id"): x for x in new_raw.get(key, [])}
        ch = sorted(k for k in set(o) | set(n) if canonical(o.get(k)) != canonical(n.get(k)))
        if ch:
            changes[key] = ch
    for key in ("team", "style", "sources", "name", "purpose", "frame", "snapshot"):
        if canonical(old_raw.get(key)) != canonical(new_raw.get(key)):
            changes.setdefault("other", []).append(key)
    old_plans = {c.id: c for c in plan_checks(old_b)}
    new_plans = {c.id: c for c in plan_checks(new_b)}
    rerun = sorted(cid for cid, c in new_plans.items() if cid not in old_plans or fingerprint(c) != fingerprint(old_plans[cid]))
    reuse = sorted(cid for cid in new_plans if cid not in rerun)
    stages = sorted({new_plans[c].stage for c in rerun}, key=["part", "fit", "physics"].index)
    return {
        "changes": changes,
        "restated": restate(old_raw, new_raw),
        "rerun": rerun,
        "reuse": reuse,
        "dropped": sorted(set(old_plans) - set(new_plans)),
        "stages": stages,
        "rebuild_parts": sorted(pid for pid in new_p if pid not in old_p or canonical(_geometry(old_b.part(pid))) != canonical(_geometry(new_b.part(pid)))),
    }
