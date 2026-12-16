"""The one place the pipeline calls jig.audit (contract in docs/ARCHITECTURE.md).

The fit stage never reimplements the audit's clash and clearance checks; it calls
``jig.audit.run(overlay, focus=<new parts>, poses=<poses>, floor_mm=...)`` through here.
Until jig.audit is merged, tests pass a stand-in with the same signature as ``audit=``.

What the fit stage reads from the report:
- ``findings``: dicts as in the contract; those whose ``parts`` include a focus part count.
- ``unknowns``: passed through.
- ``checked``: passed through; if it has ``closest`` (a list of
  ``{"parts": [a, b], "clearance_mm": x, "pose": {...}}`` for moving pairs that involve a focus
  part), the smallest one is the measured clearance. If ``closest`` is empty and ``checked`` has
  ``closest_search_mm``, no moving pair came within that distance, so the clearance is at least
  that much. Without either, a clean report has no measured number and the requirement is
  reported as unknown, never as a pass.
"""

from __future__ import annotations

from typing import Any

from jig.core import JigError


def get_audit(audit=None):
    if audit is not None:
        return audit
    try:
        from jig.audit import run  # type: ignore[import-not-found]
    except ImportError:
        raise JigError("audit_not_available", "jig.audit is not in this build; the fit stage needs it for clashes and clearances") from None
    return run


def _get(obj: Any, name: str, default):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def run_audit(audit, overlay, *, focus: list[str], poses: list[dict], floor_mm: float, pictures_dir=None) -> dict:
    run = get_audit(audit)
    rep = run(overlay, checks=None, focus=focus, poses=poses, floor_mm=floor_mm, pictures_dir=pictures_dir)
    findings = [dict(f) for f in _get(rep, "findings", []) or []]
    focus_set = set(focus)
    findings = [f for f in findings if focus_set & set(f.get("parts", []))]
    checked = dict(_get(rep, "checked", {}) or {})
    has_closest = "closest" in checked
    closest = [c for c in checked.get("closest", []) or [] if focus_set & set(c.get("parts", []))]
    search = checked.get("closest_search_mm") if has_closest else None
    return {
        "search_mm": search,
        "findings": findings,
        "unknowns": list(_get(rep, "unknowns", []) or []),
        "checked": {k: v for k, v in checked.items() if k not in ("closest", "closest_search_mm")},
        "closest": min(closest, key=lambda c: c["clearance_mm"]) if closest else None,
    }
