"""What kind of thing a part is (motor, shaft, belt, ...), from its vendor part number first and its
name second. Plain words, no geometry. Every guess from a name is marked so the report can say so."""

from __future__ import annotations

import re

# name patterns, checked in order; a part matches the first kind whose pattern matches and whose
# exclusions do not
_NAME_KINDS: list[tuple[str, str, str | None]] = [
    ("belt", r"\b(belt|timing belt)\b", r"\bbelt ?(guard|cover|tensioner|clamp|grip|mount|bracket|plate|guide|shield)\b"),
    ("chain", r"\bchain\b", r"\bchain ?(tensioner|guide|guard|cover)\b"),
    ("pulley", r"\bpulley\b", r"\bpulley ?(guard|cover|mount|bracket|plate)\b"),
    ("sprocket", r"\bsprocket\b", None),
    ("gear", r"\bgear\b", r"\bgear ?(box|motor|head)\b|\bgearbox\b"),
    ("servo", r"\bservo\b", r"\bservo ?(hub|horn|frame|bracket|mount|block|arm|spline|coupler|saver|plate|holder)\b"),
    ("motor", r"\bmotor\b", r"\bmotor ?(mount|bracket|plate|spacer|clamp|holder|coupler|cover|guard)\b"),
    ("bearing", r"\b(bearing|bushing|bush)\b", r"\bbearing ?(block|mount|plate|pillow|housing)\b"),
    ("shaft", r"\b(shaft|axle|d-shaft|hex shaft|rex shaft|spindle)\b", r"\bshaft ?(collar|coupler|clamp)\b"),
    ("screw", r"\b(screw|bolt|rivet|shcs|bhcs|fhcs)\b", None),
    ("nut", r"\b(nut|nylock|nyloc|locknut)\b", None),
    ("washer", r"\bwasher\b", None),
    ("standoff", r"\b(standoff|spacer)\b", None),
    ("collar", r"\bcollar\b", None),
    ("wheel", r"\b(wheel|tire|tyre)\b", None),
    ("hub", r"\bhub\b", None),
    ("channel", r"\b(channel|extrusion|tube)\b", None),
]

FASTENERS = {"screw", "nut", "washer", "standoff", "collar", "insert"}
ROTARY_ACTUATORS = {"motor", "servo"}
FLEXIBLE_MATERIAL_WORDS = ("rubber", "latex", "silicone", "tpu", "foam", "neoprene", "urethane", "nitrile", "elastomer", "eva")
_TOOTH_RE = re.compile(r"(\d+)\s*[- ]?\s*(?:t\b|tooth|teeth)", re.IGNORECASE)


def kind_of(component) -> tuple[str | None, str]:
    """(kind, source) with source 'part_number', 'name' or 'none'."""
    pn = component.part_number
    if pn is not None and pn.kind:
        return pn.kind, "part_number"
    name = component.name.lower()
    for kind, pat, excl in _NAME_KINDS:
        if re.search(pat, name) and not (excl and re.search(excl, name)):
            return kind, "name"
    return None, "none"


def tooth_count(component) -> int | None:
    pn = component.part_number
    if pn is not None:
        t = pn.attributes.get("tooth_count")
        if isinstance(t, (int, float)) and t > 0:
            return int(t)
    m = _TOOTH_RE.search(component.name)
    return int(m.group(1)) if m else None


def belt_pitch_mm(component) -> float | None:
    """Tooth pitch of a belt, pulley or chain from its name or part number."""
    pn = component.part_number
    if pn is not None and pn.description:
        m = re.search(r"(\d+(?:\.\d+)?)\s*mm\s*(?:htd|gt2|pitch)", pn.description, re.IGNORECASE)
        if m:
            return float(m.group(1))
        if "GT2" in pn.description:
            return 2.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*mm\s*(?:htd|gt2|gt3|pitch)", component.name, re.IGNORECASE)
    if m:
        return float(m.group(1))
    if re.search(r"\bgt2\b", component.name, re.IGNORECASE):
        return 2.0
    return None  # a bare "HTD" names a profile made in several pitches


def belt_pitch_length_mm(component) -> float | None:
    pn = component.part_number
    if pn is not None:
        v = pn.attributes.get("pitch_length_mm")
        if isinstance(v, (int, float)) and v > 0:
            return float(v)
    t = tooth_count(component)
    p = belt_pitch_mm(component)
    if t and p:
        return t * p
    return None


def is_flexible(component) -> bool:
    for b in component.bodies:
        m = (b.material or "").lower()
        if any(w in m for w in FLEXIBLE_MATERIAL_WORDS):
            return True
    return False
