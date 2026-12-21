"""Parts: each bought goBILDA or REV part on the robot against its published size, mass and (for
channels) bore spacing, from the parts library (jig.parts). A part modelled at a size that differs
from the vendor's is a finding; part numbers the library does not list are one grouped unknown.
Field parts are left out; with a focus, only the focus's parts are checked."""

from __future__ import annotations

from jig.audit.context import Ctx


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    from jig.parts.check import audit_findings

    occs = [o for o in ctx.robot_ids if ctx.focus is None or o in ctx.focus]
    findings, unknowns, checked = audit_findings(ctx.snap, holes=True, occurrences=occs)
    report.findings.extend(findings)
    report.unknowns.extend(unknowns)
    report.checked["parts"] = checked
