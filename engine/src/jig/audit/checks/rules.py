"""Rules: starting size in the saved pose, the expansion envelope with every joint at its hard
stops (and every value between), and motor and servo counts and part numbers.

The limits are data (`rules/<league>-<season>.json`, from the ftc-rules skill's reference), passed
in through Options.rules, so another season or league is a different file."""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path

import numpy as np

from jig.audit.context import Ctx
from jig.audit.report import finding, unknown
from jig.audit.sweep import motion_matrix

DEFAULT_RULES = Path(__file__).resolve().parent.parent / "rules" / "ftc-2026-2027.json"
AXES = "xyz"


def load_rules(rules=None) -> dict:
    """A rules dict, a path to a rules JSON file, or None for the bundled FTC 2026-2027 file."""
    if isinstance(rules, dict):
        return rules
    path = Path(rules) if rules else DEFAULT_RULES
    return json.loads(path.read_text(encoding="utf-8"))


class Extremes:
    """Furthest reach of the robot in each of the six directions, with where and when."""

    def __init__(self) -> None:
        self.best = {}  # (axis, sign) -> (value, part, pose)

    def add(self, part: str, pts: np.ndarray, pose: dict) -> None:
        for k in range(3):
            for sgn in (1, -1):
                v = float((pts[:, k] * sgn).max())
                cur = self.best.get((k, sgn))
                if cur is None or v > cur[0] + 1e-9:
                    self.best[(k, sgn)] = (v, part, pose)


def _exact_extreme(ctx: Ctx, k: int, sgn: int, pose: dict, parts: list[str], coarse: float) -> tuple[float, list[str]]:
    from jig.audit import geom

    pl = ctx.placements_for(parts, pose)
    vals = []
    for p in parts:
        pts = ctx.mesh_world(p, pl[p])
        if float((pts[:, k] * sgn).max()) < coarse - 2 * ctx.mesh_pad - 0.01:
            continue
        lo, hi = geom.bbox(ctx.shape(p, placement=pl[p]))
        vals.append((float(hi[k] if sgn > 0 else -lo[k]), p))
    if not vals:
        return coarse, []
    top = max(v for v, _ in vals)
    return top, sorted(p for v, p in vals if v >= top - 1e-3)


def envelope(ctx: Ctx, pose: dict | None = None) -> dict:
    ex = Extremes()
    pl = ctx.placements_for(ctx.robot_ids, pose)
    for p in ctx.robot_ids:
        ex.add(p, ctx.mesh_world(p, pl[p]), pose or {})
    return _finish(ctx, ex)


def _finish(ctx: Ctx, ex: Extremes) -> dict:
    out = {}
    for (k, sgn), (v, part, pose) in ex.best.items():
        val, parts = _exact_extreme(ctx, k, sgn, pose, ctx.robot_ids, v)
        out[(k, sgn)] = (val * sgn, parts, pose)
    return out


def floor_z(ctx: Ctx) -> float:
    from jig.audit import geom

    if ctx.field_ids:
        return max(float(geom.bbox(ctx.shape(f))[1][2]) for f in ctx.field_ids)
    return None


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    rules = load_rules(ctx.opt.rules)
    checked = {"rules_source": rules.get("source"), "league": rules.get("league"), "season": rules.get("season"), "manual": rules.get("manual")}
    fz = floor_z(ctx)
    # ---- starting size: in the snapshot's starting pose, or the saved pose when it names none
    start = next((p for p in ctx.named_poses()[0] if p["kind"] == "starting"), None)
    start_bad = next((p for p in ctx.named_poses()[1] if p["kind"] == "starting"), None)
    start_pose = dict(start["values"]) if start else {}
    env = envelope(ctx, start_pose or None)
    lo = np.array([env[(k, -1)][0] for k in range(3)])
    hi = np.array([env[(k, 1)][0] for k in range(3)])
    base = fz if fz is not None else lo[2]
    size = hi - lo
    size[2] = hi[2] - base
    checked["starting"] = {
        "pose": f"the starting pose {start['name']!r}" if start else "saved pose (the snapshot names no starting pose)",
        "pose_values": start_pose,
        "size_mm": size.tolist(),
        "floor_z_mm": float(base),
        "floor_from": "field tiles" if fz is not None else "lowest robot point",
        "hidden_parts_included": True,
        "field_excluded": True,
        "not_in_cad": "wires, zip ties, signs and game pieces are not in the measurement",
    }
    st = rules.get("starting_size_mm")
    if st and start is None:
        why = (f"the starting pose {start_bad['name']!r} cannot be set in the CAD ({start_bad['message']})" if start_bad
               else "the snapshot names no starting pose")
        report.unknowns.append(unknown(
            "rules", "starting_pose_not_named",
            f"The starting size was measured in the saved pose because {why}: if the robot starts in another configuration, its size there is unknown. "
            "Name it with `jig snapshot poses <dir> set Starting J=v ... --kind starting`.",
            reason=why))
    if st:
        lim = np.array([st["x"], st["y"], st["z"]])
        for k in range(3):
            if size[k] > lim[k] + 1e-6:
                parts = env[(k, 1)][1] if k == 2 else sorted(set(env[(k, 1)][1]) | set(env[(k, -1)][1]))
                if not ctx.in_focus(parts):
                    continue
                over = float(size[k] - lim[k])
                what = "height" if k == 2 else f"size along {AXES[k]}"
                report.findings.append(
                    finding(
                        "rules",
                        "blocker",
                        "measured",
                        parts,
                        [ctx.name(p) for p in parts],
                        f"Starting {what} is {size[k]:.1f} mm against {lim[k]:.1f} mm ({st.get('rule', '')}): {over:.1f} mm over, at {', '.join(ctx.label(p) for p in parts)}.",
                        numbers={"size_x_mm": float(size[0]), "size_y_mm": float(size[1]), "size_z_mm": float(size[2]), "over_by_mm": over, "axis_index": float(k)},
                        limit={"size_mm": float(lim[k])},
                        hidden_involved=any(ctx.hidden(p) for p in parts),
                        size=over,
                        pose=start_pose,
                        draw={"focus": parts, "kind": "envelope", "axis": k, "value": float(hi[k] if k < 2 else hi[2]), "limit": float((lo[k] + lim[k]) if k < 2 else base + lim[k]), "label": f"{over:.1f} mm over"},
                    )
                )
    # ---- expansion with every joint through its range
    _expansion(ctx, report, rules, checked, base)
    # ---- motors and servos
    _actuators(ctx, report, rules, checked)
    report.checked["rules"] = checked


def _expansion(ctx: Ctx, report, rules: dict, checked: dict, base: float) -> None:
    exp = rules.get("expansion_mm")
    ex = Extremes()
    pl = ctx.placements_for(ctx.robot_ids, None)
    for p in ctx.robot_ids:
        ex.add(p, ctx.mesh_world(p, pl[p]), {})
    dofs = [d for d in ctx.dofs() if d.sweep_range() is not None and not ctx.moved_error(d.joint)]
    not_covered = [d.label for d in ctx.dofs() if d not in dofs]
    samples = {}
    for d in dofs:
        lo, hi = d.sweep_range()
        n = 181 if d.kind == "rotate" else 61
        samples[d.label] = np.linspace(lo, hi, n)
    moved = {d.label: set(ctx.moved_by(d.joint)) for d in dofs}
    for d in dofs:
        parts = sorted(o for o in moved[d.label] if o in ctx.robot_set)
        for x in samples[d.label]:
            pose = motion_matrix(ctx, d, x)
            pl = ctx.placements_for(parts, pose)
            for p in parts:
                ex.add(p, ctx.mesh_world(p, pl[p]), pose)
    # nested joints: parts moved by two joints at once, on a grid of both
    for d1, d2 in itertools.combinations(dofs, 2):
        both = sorted(o for o in moved[d1.label] & moved[d2.label] if o in ctx.robot_set)
        if not both:
            continue
        for x in samples[d1.label][::4]:
            for y in samples[d2.label][::4]:
                pose = motion_matrix(ctx, d2, y, motion_matrix(ctx, d1, x))
                pl = ctx.placements_for(both, pose)
                for p in both:
                    ex.add(p, ctx.mesh_world(p, pl[p]), pose)
    env = _finish(ctx, ex)
    lo = np.array([env[(k, -1)][0] for k in range(3)])
    hi = np.array([env[(k, 1)][0] for k in range(3)])
    size = hi - lo
    size[2] = hi[2] - base
    poses = {f"{'+' if s > 0 else '-'}{AXES[k]}": {"reach_mm": env[(k, s)][0], "parts": env[(k, s)][1], "pose": env[(k, s)][2]} for (k, s) in sorted(env)}
    checked["expansion"] = {"size_mm": size.tolist(), "reach": poses, "joints_not_covered": not_covered, "sampling": "2 deg / 5 mm per joint, nested joints on a grid, exact box at the furthest pose"}
    if not exp:
        return
    h = sorted(exp["horizontal"])
    sx, sy = float(size[0]), float(size[1])
    small, large = sorted((sx, sy))
    axis_for_long = "x" if sx >= sy else "y"
    checked["expansion"]["horizontal_fit"] = f"{AXES[0]} {sx:.1f} mm and y {sy:.1f} mm against {h[0]:.1f} x {h[1]:.1f} mm, with the {h[1]:.1f} mm along {axis_for_long}"
    over = []
    if small > h[0] + 1e-6:
        over.append(("horizontal (short side)", small - h[0], h[0], "y" if axis_for_long == "x" else "x"))
    if large > h[1] + 1e-6:
        over.append(("horizontal (long side)", large - h[1], h[1], axis_for_long))
    if size[2] > exp["height"] + 1e-6:
        over.append(("height", float(size[2] - exp["height"]), exp["height"], "z"))
    for what, by, lim, ax in over:
        k = AXES.index(ax)
        parts = sorted(set(env[(k, 1)][1]) | (set(env[(k, -1)][1]) if k < 2 else set()))
        if not ctx.in_focus(parts):
            continue
        pose = env[(k, 1)][2] or (env[(k, -1)][2] if k < 2 else {})
        report.findings.append(
            finding(
                "rules",
                "blocker",
                "sampled",
                parts,
                [ctx.name(p) for p in parts],
                f"Fully expanded, the robot's {what} is {lim + by:.1f} mm against {lim:.1f} mm ({exp.get('rule', '')}): {by:.1f} mm over along {ax}.",
                pose=pose,
                numbers={"size_x_mm": sx, "size_y_mm": sy, "size_z_mm": float(size[2]), "over_by_mm": by},
                limit={"size_mm": lim},
                hidden_involved=any(ctx.hidden(p) for p in parts),
                size=by,
                draw={"focus": parts, "kind": "envelope", "pose": pose, "label": f"{by:.1f} mm over"},
            )
        )


# a part of an actuator rather than a whole one: "motor shaft", "motor shield", "servo case"
_ACTUATOR_PART_RE = re.compile(r"\b(motor|servo) ?(shaft|shield|pinion|can|body|housing|encoder|cap|end ?cap|case|output|spline|gearbox|gear ?box)\b")


def actuator_units(occs: list[str], name_of, parent_of) -> dict[str, list[str]]:
    """Group actuator parts into actuators: a part named as a piece of a motor or servo ("motor
    shaft", "motor shield") stands for its parent occurrence, and a unit inside another unit joins
    it. Returns {unit occurrence: its parts}; the count of actuators is its length."""
    units: dict[str, list[str]] = {}
    for o in occs:
        parent = parent_of(o)
        u = parent if parent and _ACTUATOR_PART_RE.search(name_of(o).lower()) else o
        units.setdefault(u, []).append(o)

    def outer(u: str) -> str:
        best, a = u, parent_of(u)
        while a:
            if a in units:
                best = a
            a = parent_of(a)
        return best

    out: dict[str, list[str]] = {}
    for u, parts in units.items():
        out.setdefault(outer(u), []).extend(parts)
    return out


def _actuators(ctx: Ctx, report, rules: dict, checked: dict) -> None:
    legal = rules.get("legal_motors") or {}
    for kind, key in (("motor", "motors_max"), ("servo", "servos_max")):
        occs = sorted(o for o in ctx.robot_ids if ctx.kind.get(o) == kind)
        by_name = [o for o in occs if ctx.kind_source.get(o) == "name"]
        units = actuator_units(occs, ctx.name, lambda o: ctx.occ[o].parent if o in ctx.occ else None)
        n = len(units)
        checked[f"{kind}s"] = {"count": n, "parts": occs, "units": sorted(units), "identified_by_name_only": by_name}
        lim = (rules.get(key) or {}).get("value")
        if lim is None or n <= lim or not ctx.in_focus(occs):
            continue
        report.findings.append(
            finding(
                "rules",
                "blocker",
                "inferred" if by_name else "measured",
                occs,
                [ctx.name(o) for o in occs],
                f"{n} {kind}s against a limit of {lim} ({rules[key].get('rule', '')}): {n - lim} too many.",
                numbers={f"{kind}_count": n, f"{kind}s_max": lim, "over_by_count": n - lim},
                limit={f"{kind}_count": lim},
                hidden_involved=any(ctx.hidden(o) for o in occs),
                size=float(n - lim),
                draw={"focus": occs, "kind": "parts", "label": f"{n} {kind}s"},
            )
        )
    motors = checked["motors"]["parts"]
    bad, unknown_pn = [], []
    for o in motors:
        pn = ctx.comp_of[o].part_number
        if pn is None:
            unknown_pn.append(o)
            continue
        ok = (pn.vendor == "goBILDA" and pn.series in legal.get("gobilda_series", [])) or (
            pn.vendor == "REV" and pn.series in legal.get("rev_part_numbers", [])
        ) or pn.sku in legal.get("other_part_numbers", [])
        if not ok:
            bad.append(o)
    if legal and bad and ctx.in_focus(bad):
        report.findings.append(
            finding(
                "rules",
                "warning",
                "inferred",
                bad,
                [ctx.name(o) for o in bad],
                f"{len(bad)} motor(s) with part numbers not on the legal motor list ({legal.get('rule', '')}): {', '.join(sorted({ctx.label(o) for o in bad}))}.",
                numbers={"motors_not_on_list": float(len(bad))},
                hidden_involved=any(ctx.hidden(o) for o in bad),
                size=float(len(bad)),
                draw={"focus": bad, "kind": "parts", "label": "motor not on the list"},
            )
        )
    if unknown_pn:
        comps = sorted({ctx.occ[o].component for o in unknown_pn})
        report.unknowns.append(
            unknown("unknowns", "motor_not_identified", f"{len(unknown_pn)} motor(s) without a part number ({', '.join(ctx.comp_of[unknown_pn[0]].name for _ in comps[:1])}...): whether they are legal motors is unknown.",
                    parts=unknown_pn, names=[ctx.name(o) for o in unknown_pn], reason="no goBILDA or REV part number in the name")
        )
    checked["motors"]["not_on_legal_list"] = bad
