"""Vendor part numbers parsed from Fusion component names (goBILDA and REV).

goBILDA SKUs are three groups of four digits, ``SSSS-AAAA-BBBB``: the series (``1120`` is
U-Channel, ``5203`` a Yellow Jacket motor) then two groups whose meaning depends on the series
(``1120-0015-0384`` is a 15-hole channel 384 mm long). REV part numbers are ``REV-CC-NNNN``,
sometimes with a suffix (``REV-41-1600-PK4``). Components imported from vendor STEP files keep
these in their names, often with extra words, a Fusion version (`` v3``), an occurrence number
(``:2``) or underscores in place of dashes.

``parse_part_number(name)`` returns a :class:`PartNumber` or None. ``kind`` is a plain word
(motor, channel, bearing ...) or None when the series is not in the tables below; an unknown
series is still a valid part number. Decoded sizes go in ``attributes`` with unit suffixes.
The tables only hold series named in ``plugin/skills/ftc-parts/references``.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict

_GOBILDA_RE = re.compile(r"(?<![0-9A-Za-z])(\d{4})[-_](\d{4})[-_](\d{4})(?![0-9])")
_REV_RE = re.compile(r"(?<![A-Za-z0-9])REV[-_ ]?(\d{2})[-_](\d{4})((?:-[A-Z0-9]{1,6})?)(?![0-9])", re.IGNORECASE)

# goBILDA series -> (kind, description)
GOBILDA_SERIES: dict[str, tuple[str, str]] = {
    "1109": ("rail", "goRAIL"),
    "1116": ("plate", "Grid Plate"),
    "1120": ("channel", "U-Channel"),
    "1121": ("channel", "Low-Side U-Channel"),
    "1309": ("hub", "Sonic Hub"),
    "1310": ("hub", "Hyper Hub"),
    "1400": ("bracket", "Clamping Mount"),
    "1501": ("standoff", "M4 Standoff"),
    "1601": ("bearing", "Flanged Ball Bearing"),
    "1611": ("bearing", "Flanged Ball Bearing"),
    "1802": ("bracket", "Servo Frame"),
    "1908": ("hub", "Servo Hub"),
    "2000": ("servo", "Dual Mode Servo"),
    "2101": ("shaft", "D-Shaft"),
    "2106": ("shaft", "REX Shaft"),
    "2800": ("screw", "Socket Head Screw"),
    "2802": ("screw", "Button Head Screw"),
    "2812": ("nut", "Nylock Nut"),
    "3308": ("chain", "8mm Pitch Chain"),
    "3310": ("sprocket", "8mm Pitch Sprocket"),
    "3406": ("belt", "3mm HTD Belt"),
    "3411": ("pulley", "5mm HTD Hub-Mount Pulley"),
    "3412": ("belt", "5mm HTD Belt"),
    "3415": ("pulley", "5mm HTD Hub-Mount Pulley"),
    "3417": ("pulley", "5mm HTD Pinion Pulley"),
    "3418": ("pulley", "5mm HTD Idler Pulley"),
    "3421": ("pulley", "2mm GT2 Hub-Mount Pulley"),
    "3422": ("pulley", "2mm GT2 Pinion Pulley"),
    "3424": ("pulley", "5mm HTD Dual-Belt Pulley"),
    "5202": ("motor", "Yellow Jacket Motor (6mm D-shaft)"),
    "5203": ("motor", "Yellow Jacket Motor (8mm REX)"),
}

# Yellow Jacket ratio code (last group) -> gear ratio (from goBILDA's ratio list)
YELLOW_JACKET_RATIOS: dict[str, float] = {
    "0001": 1.0, "0004": 3.7, "0005": 5.2, "0014": 13.7, "0019": 19.2, "0027": 26.9,
    "0051": 50.9, "0071": 71.2, "0100": 99.5, "0139": 139.0, "0188": 188.0,
}
YELLOW_JACKET_FREE_SPEED_RPM = 6000.0  # motor speed before the gearbox: 1150 rpm at 5.2:1

# REV part number "CC-NNNN" -> (kind, description)
REV_PARTS: dict[str, tuple[str, str]] = {
    "41-1291": ("motor", "HD Hex Motor"),
    "41-1300": ("motor", "Core Hex Motor"),
    "41-1600": ("gearbox", "UltraPlanetary Gearbox"),
    "41-1097": ("servo", "Smart Robot Servo"),
    "31-1595": ("controller", "Control Hub"),
    "31-1153": ("controller", "Expansion Hub"),
    "31-1302": ("battery", "Slim Battery"),
    "41-1326": ("bearing", "Through Bore Bearing Short"),
    "41-1329": ("bearing", "Through Bore Bearing Long"),
    "49-1559": ("bearing", "8 x 12 Flanged Bearing"),
    "41-1452": ("bearing", "15mm Metal Ball Bearing Mount"),
    "41-1147": ("hub", "Hex Hub"),
    "41-1719": ("hub", "Locking Motion Hub"),
    "41-1327": ("collar", "Shaft Collar"),
    "41-1629": ("collar", "Slim Shaft Collar"),
    "41-1126": ("nut", "M3 Nut"),
    "41-1361": ("nut", "M3 Nyloc Nut"),
    "41-1359": ("screw", "M3 Hex Cap Screw"),
    "41-1712": ("screw", "Set Screw"),
    "41-1303": ("bracket", "15mm Plastic Motion Bracket"),
    "41-1305": ("bracket", "15mm Plastic 90 Degree Bracket"),
    "41-1480": ("bracket", "15mm Metal 90 Degree Bracket V2"),
    "41-1683": ("bracket", "5mm Hex Bearing Block"),
    "41-1528": ("spacer", "5mm Hex to 8mm Bearing Insert"),
    "41-1365": ("chain", "#25 Chain"),
    "41-1093": ("extrusion", "15mm x 30mm Extrusion"),
}
_REV_RANGES: list[tuple[str, int, int, str, str]] = [
    ("41", 1017, 1017, "extrusion", "15mm Extrusion"),
    ("41", 1430, 1432, "extrusion", "15mm Extrusion"),
    ("41", 1568, 1569, "extrusion", "15mm Extrusion"),
    ("41", 1586, 1587, "extrusion", "15mm x 30mm Extrusion"),
    ("41", 1331, 1337, "gear", "Plastic Spur Gear"),
    ("41", 1338, 1343, "sprocket", "#25 Sprocket"),
    ("41", 1489, 1495, "standoff", "M3 Standoff"),
    ("41", 1740, 1752, "channel", "45mm U Channel"),
    ("41", 1760, 1772, "channel", "45mm x 15mm C Channel"),
    ("41", 1797, 1804, "belt", "GT2 Belt"),
    ("45", 1823, 1827, "pulley", "GT2 Pulley"),
]


class PartNumber(BaseModel):
    """A vendor part number found in a component name."""

    model_config = ConfigDict(extra="forbid")

    vendor: str  # "goBILDA" or "REV"
    sku: str  # normalised: "1120-0015-0384", "REV-41-1300"
    series: str  # goBILDA series ("1120") or REV category-number ("41-1300")
    kind: str | None = None  # plain word; None if the series is not known
    description: str | None = None
    attributes: dict[str, float | int | str] = {}
    matched_text: str  # the text in the name that was matched


def _gobilda_attributes(series: str, a: str, b: str) -> dict[str, float | int | str]:
    ia, ib = int(a), int(b)
    if series in ("1120", "1121"):
        return {"hole_count": ia, "length_mm": float(ib)}
    if series == "1109":
        return {"height_mm": float(ia), "length_mm": float(ib)}
    if series == "2106":
        return {"length_mm": ib / 10.0}
    if series == "2101":
        return {"diameter_mm": float(ia), "length_mm": float(ib)}
    if series in ("2800", "2802"):
        return {"thread": f"M{ia}", "length_mm": float(ib)}
    if series == "1501":
        return {"diameter_mm": float(ia), "length_mm": ib / 10.0}
    if series in ("5202", "5203"):
        out: dict[str, float | int | str] = {}
        ratio = YELLOW_JACKET_RATIOS.get(b)
        if ratio is not None:
            out["ratio"] = ratio
            out["free_speed_rpm"] = round(YELLOW_JACKET_FREE_SPEED_RPM / ratio, 1)
        return out
    if series in ("3411", "3415", "3417", "3418", "3421", "3422", "3424"):
        return {"tooth_count": ib}
    if series == "3412":
        return {"width_mm": float(ia), "pitch_length_mm": float(ib), "tooth_count": ib // 5}
    if series in ("1601", "1611"):
        return {"bore_code": b}
    return {}


def parse_part_number(name: str) -> PartNumber | None:
    """First goBILDA or REV part number in a component name, or None.

    REV wins if both appear (a REV name never contains three four-digit groups by accident,
    while some goBILDA-style digit runs appear in other text, such as dates).
    """
    if not name:
        return None
    m = _REV_RE.search(name)
    if m:
        cat, num, suffix = m.group(1), m.group(2), (m.group(3) or "").upper()
        key = f"{cat}-{num}"
        kind, desc = REV_PARTS.get(key, (None, None))
        if kind is None:
            for c, lo, hi, k, d in _REV_RANGES:
                if c == cat and lo <= int(num) <= hi:
                    kind, desc = k, d
                    break
        attrs: dict[str, float | int | str] = {}
        if suffix:
            attrs["variant"] = suffix.lstrip("-")
        return PartNumber(
            vendor="REV",
            sku=f"REV-{key}{suffix}",
            series=key,
            kind=kind,
            description=desc,
            attributes=attrs,
            matched_text=m.group(0),
        )
    m = _GOBILDA_RE.search(name)
    if m:
        series, a, b = m.group(1), m.group(2), m.group(3)
        kind, desc = GOBILDA_SERIES.get(series, (None, None))
        return PartNumber(
            vendor="goBILDA",
            sku=f"{series}-{a}-{b}",
            series=series,
            kind=kind,
            description=desc,
            attributes=_gobilda_attributes(series, a, b) if kind else {},
            matched_text=m.group(0),
        )
    return None
