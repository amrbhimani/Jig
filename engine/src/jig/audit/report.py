"""Findings, unknowns and the report, in the shape the audit-pipeline contract fixes
(docs/ARCHITECTURE.md, "Contract between the audit and the pipeline")."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

SEVERITY_RANK = {"blocker": 0, "warning": 1, "note": 2}
CHECK_NAMES = ("interference", "motion", "combined", "clearance", "modelling", "drivetrain", "rules", "mass", "parts", "unknowns")


def finding(
    check: str,
    severity: str,
    confidence: str,
    parts: list[str],
    names: list[str],
    summary: str,
    *,
    pose: dict | None = None,
    numbers: dict | None = None,
    limit: dict | None = None,
    hidden_involved: bool = False,
    size: float = 0.0,
    draw: dict | None = None,
) -> dict:
    """A finding dict. `size` ranks findings of one severity (bigger first); `draw` holds what the
    picture needs (points, centre); both are removed before the report is returned."""
    assert severity in SEVERITY_RANK, severity
    assert confidence in ("measured", "sampled", "inferred"), confidence
    return {
        "id": None,
        "check": check,
        "severity": severity,
        "confidence": confidence,
        "parts": list(parts),
        "names": list(names),
        "pose": dict(pose or {}),
        "numbers": dict(numbers or {}),
        "limit": dict(limit or {}),
        "hidden_involved": bool(hidden_involved),
        "picture": None,
        "summary": summary,
        "_size": float(size),
        "_draw": draw or {},
    }


def unknown(check: str, kind: str, summary: str, *, parts=(), names=(), joints=(), numbers=None, reason: str = "") -> dict:
    """Something the CAD cannot show. Never a pass, never mixed into findings."""
    return {
        "id": None,
        "check": check,
        "kind": kind,
        "parts": list(parts),
        "names": list(names),
        "joints": list(joints),
        "numbers": dict(numbers or {}),
        "reason": reason,
        "summary": summary,
    }


def rank(findings: list[dict]) -> list[dict]:
    """Most serious first: severity, then size, then a stable order; then give ids. Sizes are
    compared as the report stores them (4 decimals), so an incremental audit that carries findings
    over from a written report ranks ties the same way."""
    findings.sort(key=lambda f: (SEVERITY_RANK[f["severity"]], -round(f["_size"], 4), f["check"], f["parts"], json.dumps(f["pose"], sort_keys=True)))
    counts: dict[str, int] = {}
    for f in findings:
        counts[f["check"]] = counts.get(f["check"], 0) + 1
        f["id"] = f"{f['check']}-{counts[f['check']]:04d}"
    return findings


def number_unknowns(unknowns: list[dict]) -> list[dict]:
    unknowns.sort(key=lambda u: (u["check"], u["kind"], u["joints"], u["parts"]))
    counts: dict[str, int] = {}
    for u in unknowns:
        counts[u["kind"]] = counts.get(u["kind"], 0) + 1
        u["id"] = f"unknown-{u['kind']}-{counts[u['kind']]:04d}"
    return unknowns


@dataclass
class Report:
    findings: list[dict] = field(default_factory=list)
    unknowns: list[dict] = field(default_factory=list)
    checked: dict = field(default_factory=dict)
    lines: dict | None = None  # the same findings and unknowns as a person reads them (jig.audit.groups)

    def counts(self) -> dict:
        out = {"blocker": 0, "warning": 0, "note": 0}
        for f in self.findings:
            out[f["severity"]] += 1
        return out

    def to_dict(self) -> dict:
        return {**({"lines": self.lines} if self.lines is not None else {}), "findings": self.findings, "unknowns": self.unknowns, "checked": self.checked}

    def write(self, path: str | Path) -> str:
        from jig.core import round_floats

        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(round_floats(_plain(self.to_dict())), indent=1, sort_keys=False) + "\n", encoding="utf-8")
        return str(p)


def _plain(obj):
    import numpy as np

    if isinstance(obj, dict):
        return {str(k): _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [_plain(v) for v in obj.tolist()]
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    return obj
