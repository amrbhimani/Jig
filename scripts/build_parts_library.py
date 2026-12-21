"""Writes engine/src/jig/parts/data/library.json (run from the repository root; `--check` compares). Every value is copied from a row of
plugin/skills/ftc-parts/references/{gobilda,rev}.md, which names the vendor page or drawing it was
read from. Values marked "derived" are sums of two sourced values; the note says which."""
import json
import sys
from pathlib import Path

GB = "plugin/skills/ftc-parts/references/gobilda.md"
RV = "plugin/skills/ftc-parts/references/rev.md"

S = {
    "gb-pattern": ("The goBILDA Pattern page", "https://www.gobilda.com/pattern", GB + " section 1"),
    "gb-1120-48": ("1120 U-Channel 48mm, schematic", "https://www.gobilda.com/1120-series-u-channel-1-hole-48mm-length/", GB + " section 2"),
    "gb-1120-72": ("1120 U-Channel 72mm, schematic", "https://www.gobilda.com/1120-series-u-channel-2-hole-72mm-length/", GB + " section 2"),
    "gb-1120-bundle": ("1120 U-Channel Bundle (lengths sold)", "https://www.gobilda.com/1120-series-u-channel-bundle", GB + " section 2"),
    "gb-1121-48": ("1121 Low-Side U-Channel 48mm, schematic", "https://www.gobilda.com/1121-series-low-side-u-channel-1-hole-48mm-length/", GB + " section 2"),
    "gb-1121-lengths": ("1121 Low-Side U-Channel (lengths sold); 3 Hole, 96mm listing", "https://gobilda.com/1121-series-low-side-u-channel", GB + " section 2"),
    "gb-2106-120": ("2106 REX Shaft 120mm", "https://www.gobilda.com/2106-series-stainless-steel-rex-shaft-8mm-diameter-120mm-length/", GB + " section 4"),
    "gb-3614-96": ("3614 Rhino Wheel 96mm, page", "https://gobilda.com/3614-series-rhino-wheel-14mm-bore-96mm-diameter-30a-durometer", GB + " section 8"),
    "gb-model": ("goBILDA model in an FTC robot assembly, measured in Fusion 2026-12-10", None, GB + " section 9"),
    "gb-1109-48": ("1109 goRAIL 48mm, schematic", "https://www.gobilda.com/1109-series-gorail-48mm-length/", GB + " section 2"),
    "gb-1116-5x5": ("1116 Grid Plate 5x5, schematic", "https://www.gobilda.com/1116-series-grid-plate-5-x-5-hole-40-x-40mm/", GB + " section 2"),
    "gb-2800-8": ("2800 Socket Head Screw M4x8, schematic", "https://www.gobilda.com/m4-x-0-7mm-zinc-plated-socket-head-screw-8mm-length/?sku=2800-0004-0008", GB + " section 3"),
    "gb-2802-10": ("2802 Button Head Screw M4x10, schematic", "https://www.gobilda.com/2802-series-zinc-plated-steel-button-head-screw-m4-x-0-7mm-10mm-length-25-pack/", GB + " section 3"),
    "gb-2812": ("M4 Nylock Nut, schematic", "https://www.gobilda.com/m4-x-0-7mm-nylock-nut/", GB + " section 3"),
    "gb-1501-8": ("1501 Standoff 8mm, schematic", "https://www.gobilda.com/1501-series-m4-x-0-7mm-standoff-6mm-od-8mm-length-4-pack/", GB + " section 3"),
    "gb-1501-cat": ("M4 Standoffs category (lengths sold, SKU 1501-0006-LLL0)", "https://www.gobilda.com/m4-standoffs", GB + " section 3"),
    "gb-5203-19": ("5203 19.2:1, page and schematic", "https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-19-2-1-ratio-24mm-length-8mm-rex-shaft-312-rpm-3-3-5v-encoder/", GB + " section 6"),
    "gb-5203-5": ("5203 5.2:1, schematic", "https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-5-2-1-ratio-24mm-length-8mm-rex-shaft-1150-rpm-3-3-5v-encoder/", GB + " section 6"),
    "gb-5203-100": ("5203 99.5:1, schematic", "https://www.gobilda.com/5203-series-yellow-jacket-planetary-gear-motor-99-5-1-ratio-24mm-length-8mm-rex-shaft-60-rpm-3-3-5v-encoder/", GB + " section 6"),
    "gb-yj-cat": ("Yellow Jacket category page", "https://www.gobilda.com/yellow-jacket-planetary-gear-motors/", GB + " section 6"),
    "gb-2106-48": ("8mm REX Shaft 48mm, schematic", "https://www.gobilda.com/8mm-rex-shaft-with-e-clip-stainless-steel-48mm-length/", GB + " section 4"),
    "gb-2101-100": ("6mm D-Shaft 100mm, schematic", "https://www.gobilda.com/2101-series-stainless-steel-d-shaft-6mm-diameter-100mm-length/", GB + " section 4"),
    "gb-1611-rex": ("1611 Bearing 8mm REX ID, schematic", "https://www.gobilda.com/1611-series-flanged-ball-bearing-8mm-rex-id-x-14mm-od-5mm-thickness-2-pack/", GB + " section 5"),
    "gb-1611-8": ("1611 Bearing 8mm ID, schematic", "https://www.gobilda.com/1611-series-flanged-ball-bearing-8mm-id-x-14mm-od-5mm-thickness-2-pack/", GB + " section 5"),
    "gb-bearing-cat": ("Flanged Ball Bearings category", "https://www.gobilda.com/flanged-ball-bearings", GB + " section 5"),
    "gb-1309": ("1309 Sonic Hub, schematic", "https://www.gobilda.com/1309-series-sonic-hub-8mm-rex-bore/", GB + " section 5"),
    "gb-2000": ("2000 Servo 25-2, page and schematic", "https://www.gobilda.com/2000-series-dual-mode-servo-25-2/", GB + " section 7"),
    "gb-1908": ("1908 Servo Hub 25T, schematic", "https://www.gobilda.com/1908-series-servo-hub-25-tooth-spline-32mm-diameter/", GB + " section 7"),
    "gb-3411": ("3411 24T pulley, schematic", "https://www.gobilda.com/3411-series-5mm-htd-pitch-aluminum-hub-mount-timing-belt-pulley-14mm-bore-24-tooth/", GB + " section 8"),
    "gb-3415": ("3415 48T pulley, schematic", "https://www.gobilda.com/3415-series-5mm-htd-pitch-hub-mount-timing-belt-pulley-14mm-bore-48-tooth/", GB + " section 8"),
    "gb-3417": ("3417 16T REX pulley, schematic", "https://www.gobilda.com/3417-series-5mm-htd-pitch-set-screw-pinion-timing-belt-pulley-8mm-rex-bore-16-tooth/", GB + " section 8"),
    "gb-3422": ("3422 GT2 20T REX, schematic", "https://www.gobilda.com/2mm-pitch-gt2-pinion-timing-pulley-8mm-rex-bore-20-tooth/", GB + " section 8"),
    "gb-3421": ("3421 GT2 60T, schematic", "https://www.gobilda.com/2mm-pitch-gt2-hub-mount-timing-belt-pulley-14mm-bore-60-tooth/", GB + " section 8"),
    "gb-3310": ("3310 14T steel sprocket, schematic", "https://www.gobilda.com/8mm-pitch-steel-hub-mount-sprocket-14mm-bore-14-tooth/", GB + " section 8"),
    "gb-3412-360": ("3412 HTD belt 360mm, page and schematic", "https://www.gobilda.com/5mm-pitch-htd-timing-belt-9mm-width-360mm-pitch-length-72-tooth/", GB + " section 8"),
    "rev-ext": ("15mm Extrusion DR", "https://www.revrobotics.com/content/docs/15mm-Extrusion-DR.pdf", RV + " section 1"),
    "rev-ext30": ("15mm Extrusions product page", "https://www.revrobotics.com/15mm-extrusions/", RV + " section 1"),
    "rev-c": ("C Channel product page", "https://www.revrobotics.com/45mm-x-15mm-C-Channels/", RV + " section 2"),
    "rev-u": ("U Channel product page", "https://www.revrobotics.com/45mm-u-channels/", RV + " section 2"),
    "rev-hex": ("Hex shaft product page", "https://www.revrobotics.com/rev-41-1347/", RV + " section 4"),
    "rev-1326": ("REV-41-1326 DR", "https://www.revrobotics.com/content/docs/REV-41-1326-DR.pdf", RV + " section 5"),
    "rev-1326-page": ("Through Bore Bearing product page", "https://www.revrobotics.com/rev-41-1326/", RV + " section 5"),
    "rev-1329": ("REV-41-1329 DR", "https://www.revrobotics.com/content/docs/REV-41-1329-DR.pdf", RV + " section 5"),
    "rev-1559": ("REV-49-1559 DR", "https://www.revrobotics.com/content/docs/REV-49-1559-DR.pdf", RV + " section 5"),
    "rev-1147": ("REV-41-1147 DR", "https://revrobotics.com/content/docs/REV-41-1147-DR.pdf", RV + " section 5"),
    "rev-1327": ("REV-41-1327 DR", "https://revrobotics.com/content/docs/REV-41-1327-DR.pdf", RV + " section 5"),
    "rev-1629": ("REV-41-1629 DR", "https://revrobotics.com/content/docs/REV-41-1629-DR.pdf", RV + " section 5"),
    "rev-1291": ("REV-41-1291 DR", "https://www.revrobotics.com/content/docs/REV-41-1291-DR.PDF", RV + " section 6"),
    "rev-1291-doc": ("HD Hex Motor doc", "https://docs.revrobotics.com/duo-build/motion/motors/hd-hex-motor", RV + " section 6"),
    "rev-1300": ("REV-41-1300 DR", "https://www.revrobotics.com/content/docs/REV-41-1300-DR.pdf", RV + " section 6"),
    "rev-srs2": ("SRS V2 DR", "https://www.revrobotics.com/content/docs/REV-41-3334-3336-DR.PDF", RV + " section 7"),
    "rev-srs1": ("SRS doc", "https://docs.revrobotics.com/rev-crossover-products/servo/srs", RV + " section 7"),
    "rev-1828": ("REV-41-1828 DR", "https://revrobotics.com/content/docs/REV-41-1828-DR.pdf", RV + " section 7"),
    "rev-ctrl": ("Control System dimensions doc (image)", "https://docs.revrobotics.com/duo-control/control-system-overview/dimensions", RV + " section 8"),
    "rev-1153": ("Expansion Hub product page", "https://www.revrobotics.com/rev-31-1153/", RV + " section 8"),
    "rev-1153-basics": ("Expansion Hub basics", "https://docs.revrobotics.com/duo-control/control-system-overview/expansion-hub-basics", RV + " section 8"),
    "rev-1302": ("REV-31-1302 DR", "https://www.revrobotics.com/content/docs/REV-31-1302-DR.pdf", RV + " section 8"),
    "rev-1302-page": ("Slim Battery product page", "https://www.revrobotics.com/rev-31-1302/", RV + " section 8"),
}


def d(value, source, note=None):
    out = {"value": value, "source": source}
    if note:
        out["note"] = note
    return out


def env(*items):
    """Envelope: dims that are overall sizes of the part. (key, axes): axes 2 for a diameter."""
    return [{"dim": k, "axes": a} for k, a in items]


families = {
    "gobilda-1120": {
        "vendor": "goBILDA", "name": "1120 Series U-Channel", "kind": "channel",
        "match": r"^1120-\d{4}-\d{4}$",
        "dims": {
            "width_mm": d(48, "gb-1120-48"), "height_mm": d(48, "gb-1120-48"),
            "wall_mm": d(2.5, "gb-1120-48"), "inner_width_mm": d(43, "gb-1120-48"),
            "bore_diameter_mm": d(14, "gb-1120-48"), "grid_hole_diameter_mm": d(4, "gb-1120-48"),
            "grid_pitch_mm": d(8, "gb-pattern"), "bore_pitch_mm": d(24, "gb-1120-72"),
        },
        "envelope": env(("length_mm", 1), ("width_mm", 1), ("height_mm", 1)),
        "holes": {"diameter": "bore_diameter_mm", "pitch": "bore_pitch_mm", "count": "bore_count"},
    },
    "gobilda-1121": {
        "vendor": "goBILDA", "name": "1121 Series Low-Side U-Channel", "kind": "channel",
        "match": r"^1121-\d{4}-\d{4}$",
        "dims": {
            "width_mm": d(48, "gb-1121-48"), "height_mm": d(12, "gb-1121-48"),
            "wall_mm": d(2.5, "gb-1121-48"), "inner_width_mm": d(43, "gb-1121-48"),
            "bore_diameter_mm": d(14, "gb-1121-48"), "grid_pitch_mm": d(8, "gb-1121-48"),
        },
        "envelope": env(("length_mm", 1), ("width_mm", 1), ("height_mm", 1)),
        "holes": {"diameter": "bore_diameter_mm", "pitch": "bore_pitch_mm", "count": "bore_count"},
    },
    "gobilda-1109": {
        "vendor": "goBILDA", "name": "1109 Series goRAIL", "kind": "rail",
        "match": r"^1109-0024-\d{4}$",
        "dims": {"height_mm": d(24, "gb-1109-48"), "slot_opening_mm": d(8, "gb-1109-48")},
        "envelope": env(("length_mm", 1), ("height_mm", 1)),
    },
    "gobilda-1501": {
        "vendor": "goBILDA", "name": "1501 Series M4 Standoff, 6mm OD", "kind": "standoff",
        "match": r"^1501-0006-\d{4}$",
        "dims": {"od_mm": d(6, "gb-1501-8"), "thread": d("M4 x 0.7", "gb-1501-8")},
        "envelope": env(("od_mm", 2), ("length_mm", 1)),
    },
    "gobilda-2800-m4": {
        "vendor": "goBILDA", "name": "2800 Series M4 Socket Head Screw", "kind": "screw",
        "match": r"^2800-0004-\d{4}$",
        "dims": {"thread": d("M4 x 0.7", "gb-2800-8"), "head_diameter_mm": d(7, "gb-2800-8"),
                 "head_height_mm": d(4, "gb-2800-8")},
        "envelope": env(("head_diameter_mm", 2), ("overall_length_mm", 1)),
    },
    "gobilda-5203": {
        "vendor": "goBILDA", "name": "5203 Series Yellow Jacket Motor (8mm REX)", "kind": "motor",
        "match": r"^5203-2402-\d{4}$",
        "dims": {"gearbox_diameter_mm": d(36, "gb-yj-cat"), "can_diameter_mm": d(37.5, "gb-5203-19"),
                 "shaft_from_face_mm": d(23.5, "gb-5203-19", "drawing; the spec table says 24mm length"),
                 "face_hole_square_mm": d(16, "gb-5203-19")},
        "envelope": env(("can_diameter_mm", 2), ("overall_length_mm", 1)),
    },
    "gobilda-2106": {
        "vendor": "goBILDA", "name": "2106 Series 8mm REX Shaft", "kind": "shaft",
        "match": r"^2106-4008-\d{4}$",
        "dims": {"across_flats_mm": d(7, "gb-2106-48"), "across_corners_mm": d(8, "gb-2106-48", "corners turned round to 8")},
        "envelope": env(("length_mm", 1), ("across_corners_mm", 1)),
    },
    "gobilda-3412": {
        "vendor": "goBILDA", "name": "3412 Series 5mm HTD Belt, 9mm wide", "kind": "belt",
        "match": r"^3412-0009-\d{4}$",
        "dims": {"width_mm": d(9, "gb-3412-360"), "pitch_mm": d(5, "gb-3412-360"),
                 "thickness_mm": d(3.8, "gb-3412-360")},
        "envelope": env(("width_mm", 1)),
    },
    "rev-15mm-extrusion": {
        "vendor": "REV", "name": "15mm Extrusion", "kind": "extrusion",
        "match": r"^REV-41-(1017|1430|1431|1432|1568|1569)$",
        "dims": {"profile_mm": d(15, "rev-ext")},
        "envelope": env(("profile_mm", 2), ("length_mm", 1)),
    },
    "rev-15x30-extrusion": {
        "vendor": "REV", "name": "15mm x 30mm Extrusion", "kind": "extrusion",
        "match": r"^REV-41-(1093|1586|1587)$",
        "dims": {"height_mm": d(15, "rev-ext30"), "width_mm": d(30, "rev-ext30")},
        "envelope": env(("height_mm", 1), ("width_mm", 1), ("length_mm", 1)),
    },
    "rev-c-channel": {
        "vendor": "REV", "name": "45mm x 15mm C Channel", "kind": "channel",
        "match": r"^REV-41-17(6\d|7[0-2])$",
        "dims": {"height_mm": d(45, "rev-c"), "width_mm": d(15, "rev-c")},
        "envelope": env(("height_mm", 1), ("width_mm", 1), ("length_mm", 1)),
    },
    "rev-u-channel": {
        "vendor": "REV", "name": "45mm U Channel", "kind": "channel",
        "match": r"^REV-41-17(4\d|5[0-5])$",
        "dims": {"height_mm": d(45, "rev-u"), "width_mm": d(45, "rev-u")},
        "envelope": env(("height_mm", 1), ("width_mm", 1), ("length_mm", 1)),
    },
    "rev-hex-shaft": {
        "vendor": "REV", "name": "5mm Hex Shaft", "kind": "shaft",
        "match": r"^REV-41-(1347|1348|1349|1362)$",
        "dims": {"size": d("5mm Hex (REV does not say across flats or corners)", "rev-hex")},
        "envelope": env(("length_mm", 1)),
    },
}

parts = []


def part(pn, family=None, name=None, kind=None, vendor=None, envelope=None, **dims):
    p = {"part_number": pn}
    if family:
        p["family"] = family
    if vendor:
        p["vendor"] = vendor
    if name:
        p["name"] = name
    if kind:
        p["kind"] = kind
    p["dims"] = dims
    if envelope is not None:
        p["envelope"] = envelope
    parts.append(p)


# goBILDA 1120 U-Channel: the lengths sold, from the bundle page (N holes, L mm).
for n in range(1, 18):
    length = 48 + 24 * (n - 1)
    src = {1: "gb-1120-48", 2: "gb-1120-72"}.get(n, "gb-1120-bundle")
    extra = {"mass_g": d(35, "gb-1120-48")} if n == 1 else {}
    part(f"1120-{n:04d}-{length:04d}", "gobilda-1120", f"1120 U-Channel, {n} hole, {length}mm",
         length_mm=d(length, src), bore_count=d(n, src), **extra)

part("1121-0001-0048", "gobilda-1121", "1121 Low-Side U-Channel, 1 hole, 48mm",
     length_mm=d(48, "gb-1121-48"), bore_count=d(1, "gb-1121-48"))
part("1121-0003-0096", "gobilda-1121", "1121 Low-Side U-Channel, 3 hole, 96mm",
     length_mm=d(96, "gb-1121-lengths"), bore_count=d(3, "gb-1121-lengths"))
part("1121-0012-0312", "gobilda-1121", "1121 Low-Side U-Channel, 12 hole, 312mm",
     length_mm=d(312, "gb-model"), bore_count=d(12, "gb-model"), bore_pitch_mm=d(24, "gb-model"))
part("1109-0024-0048", "gobilda-1109", "1109 goRAIL, 48mm", length_mm=d(48, "gb-1109-48"))
part("1116-0040-0040", None, "1116 Grid Plate, 5 x 5 hole, 40 x 40mm", "plate", "goBILDA",
     env(("width_mm", 1), ("length_mm", 1), ("thickness_mm", 1)),
     width_mm=d(40, "gb-1116-5x5"), length_mm=d(40, "gb-1116-5x5"), thickness_mm=d(2.5, "gb-1116-5x5"),
     hole_diameter_mm=d(4, "gb-1116-5x5"), hole_pitch_mm=d(8, "gb-1116-5x5"))

for length in (3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 19, 20, 22, 24, 26, 27, 28, 30, 32, 34, 36,
               38, 40, 42, 43, 44, 46, 48, 50, 52, 54, 56, 58, 60):
    part(f"1501-0006-{length * 10:04d}", "gobilda-1501", f"1501 M4 Standoff, 6mm OD, {length}mm",
         length_mm=d(length, "gb-1501-8" if length == 8 else "gb-1501-cat"))

for length, src in ((8, "gb-2800-8"), (12, "gb-5203-19"), (14, "gb-5203-19"), (16, "gb-5203-19")):
    part(f"2800-0004-{length:04d}", "gobilda-2800-m4", f"2800 M4 x {length}mm Socket Head Screw",
         length_mm=d(length, src, "under the head"),
         overall_length_mm=d(4 + length, src, f"derived: 4mm head height + {length}mm length under the head (gb-2800-8)"))
part("2802-0004-0010", None, "2802 M4 x 10mm Button Head Screw", "screw", "goBILDA", env(("head_diameter_mm", 2)),
     thread=d("M4 x 0.7", "gb-2802-10"), head_diameter_mm=d(7.6, "gb-2802-10"), head_height_mm=d(2.2, "gb-2802-10"))
part("2812-0004-0007", None, "M4 Nylock Nut", "nut", "goBILDA",
     env(("across_corners_mm", 1), ("across_flats_mm", 1), ("thickness_mm", 1)),
     thread=d("M4 x 0.7", "gb-2812"), across_flats_mm=d(7, "gb-2812"), across_corners_mm=d(8, "gb-2812"),
     thickness_mm=d(4.85, "gb-2812"))

part("5203-2402-0005", "gobilda-5203", "5203 Yellow Jacket Motor, 5.2:1, 1150 RPM",
     body_length_mm=d(107.5, "gb-5203-5", "face to rear, excluding the shaft"), gearbox_length_mm=d(32.7, "gb-5203-5"),
     overall_length_mm=d(131.0, "gb-5203-5", "derived: 107.5 body + 23.5 shaft from face (gb-5203-19); model measured 131.17"),
     ratio=d(5.2, "gb-yj-cat"))
part("5203-2402-0019", "gobilda-5203", "5203 Yellow Jacket Motor, 19.2:1, 312 RPM",
     body_length_mm=d(116.4, "gb-5203-19", "face to rear, excluding the shaft"), gearbox_length_mm=d(41.6, "gb-5203-19"),
     overall_length_mm=d(139.9, "gb-5203-19", "derived: 116.4 body + 23.5 shaft from face"),
     ratio=d(19.2, "gb-yj-cat"), mass_g=d(437, "gb-5203-19"))
part("5203-2402-0100", "gobilda-5203", "5203 Yellow Jacket Motor, 99.5:1, 60 RPM",
     body_length_mm=d(125.1, "gb-5203-100", "face to rear, excluding the shaft"), gearbox_length_mm=d(50.3, "gb-5203-100"),
     overall_length_mm=d(148.6, "gb-5203-100", "derived: 125.1 body + 23.5 shaft from face (gb-5203-19)"),
     ratio=d(99.5, "gb-yj-cat"))

part("2106-4008-0480", "gobilda-2106", "8mm REX Shaft, 48mm", length_mm=d(48, "gb-2106-48"))
part("2106-4008-1200", "gobilda-2106", "8mm REX Shaft, 120mm", length_mm=d(120, "gb-2106-120"))
part("2101-0006-0100", None, "2101 6mm D-Shaft, 100mm", "shaft", "goBILDA",
     env(("length_mm", 1), ("diameter_mm", 1)),
     diameter_mm=d(6, "gb-2101-100"), flat_to_round_mm=d(5.5, "gb-2101-100"), length_mm=d(100, "gb-2101-100"))

for pn, bore, src in (("1611-0514-4008", "8mm REX, 7mm flat to flat", "gb-1611-rex"), ("1611-0514-0008", "8mm round", "gb-1611-8")):
    extra = {}  # the published mass (3.5 g) conflicts with resellers' 2.9-3 g: left out
    part(pn, None, f"1611 Flanged Ball Bearing, {bore} ID, 14mm OD", "bearing", "goBILDA",
         env(("flange_od_mm", 2), ("width_mm", 1)),
         bore=d(bore, src), od_mm=d(14, src), flange_od_mm=d(15, src), flange_thickness_mm=d(1, src),
         width_mm=d(5, src, "including the flange"), **extra)
for pn, bore in (("1601-0014-0004", "4mm"), ("1601-0014-0005", "5mm"), ("1611-0514-0006", "6mm")):
    part(pn, None, f"Flanged Ball Bearing, {bore} ID, 14mm OD", "bearing", "goBILDA", env(("width_mm", 1)),
         bore=d(bore, "gb-bearing-cat"), od_mm=d(14, "gb-bearing-cat"), width_mm=d(5, "gb-bearing-cat"))

part("1309-0016-4008", None, "1309 Sonic Hub, 8mm REX bore", "hub", "goBILDA", env(("diameter_mm", 2)),
     diameter_mm=d(32, "gb-1309"), thickness_mm=d(8, "gb-1309"), pilot_boss_diameter_mm=d(14, "gb-1309"),
     pilot_boss_protrusion_mm=d(2, "gb-1309"), bolt_square_mm=d(16, "gb-1309"))
part("2000-0025-0002", None, "2000 Series Dual Mode Servo (25-2, Torque)", "servo", "goBILDA",
     env(("flange_length_mm", 1), ("body_width_mm", 1), ("overall_height_mm", 1)),
     body_length_mm=d(40.3, "gb-2000", "side view; 39.7 on the top view"), body_width_mm=d(20, "gb-2000"),
     case_height_mm=d(39.9, "gb-2000"), spline_protrusion_mm=d(4, "gb-2000"),
     overall_height_mm=d(43.9, "gb-2000", "derived: 39.9 case + 4 spline"),
     flange_length_mm=d(54.3, "gb-2000"), hole_spacing_length_mm=d(48, "gb-2000"),
     hole_spacing_across_mm=d(9.9, "gb-2000"), hole_diameter_mm=d(4.5, "gb-2000"),
     spline_teeth=d(25, "gb-2000"), mass_g=d(60, "gb-2000"))
part("1908-0025-0032", None, "1908 Servo Hub, 25 tooth spline, 32mm", "hub", "goBILDA",
     env(("diameter_mm", 2), ("thickness_mm", 1)),
     diameter_mm=d(32, "gb-1908"), thickness_mm=d(8, "gb-1908", "overall"), bolt_square_mm=d(16, "gb-1908"),
     spline_teeth=d(25, "gb-1908"))

pulley_env = env(("flange_od_mm", 2), ("width_mm", 1))
part("3411-0014-0024", None, "3411 5mm HTD Hub-Mount Pulley, 14mm bore, 24 tooth", "pulley", "goBILDA", pulley_env,
     tooth_count=d(24, "gb-3411"), pitch_diameter_mm=d(38.2, "gb-3411"), flange_od_mm=d(38.9, "gb-3411"),
     width_mm=d(12, "gb-3411"), bore_mm=d(14, "gb-3411"))
part("3415-0014-0048", None, "3415 5mm HTD Hub-Mount Pulley, 14mm bore, 48 tooth", "pulley", "goBILDA", pulley_env,
     tooth_count=d(48, "gb-3415"), pitch_diameter_mm=d(76.4, "gb-3415"), flange_od_mm=d(78.7, "gb-3415"),
     width_mm=d(12, "gb-3415"), bore_mm=d(14, "gb-3415"))
part("3417-4008-0016", None, "3417 5mm HTD Pinion Pulley, 8mm REX bore, 16 tooth", "pulley", "goBILDA", pulley_env,
     tooth_count=d(16, "gb-3417", "the page description says 24; title, spec table and drawing say 16"),
     pitch_diameter_mm=d(25.46, "gb-3417"), flange_od_mm=d(28, "gb-3417"), width_mm=d(12, "gb-3417"))
part("3614-0014-0096", None, "3614 Rhino Wheel, 14mm bore, 96mm diameter, 30A", "wheel", "goBILDA",
     env(("diameter_mm", 2), ("width_mm", 1)),
     diameter_mm=d(96, "gb-3614-96"), width_mm=d(32, "gb-3614-96"), mass_g=d(142, "gb-3614-96"), bore_mm=d(14, "gb-3614-96"))
part("3422-4008-0020", None, "3422 GT2 Pinion Pulley, 8mm REX bore, 20 tooth", "pulley", "goBILDA",
     env(("flange_od_mm", 2), ("width_mm", 1)),
     tooth_count=d(20, "gb-3422"), pitch_diameter_mm=d(12.7, "gb-3422"), flange_od_mm=d(15, "gb-3422"),
     width_mm=d(18, "gb-3422", "overall"))
part("3421-0014-0060", None, "3421 GT2 Hub-Mount Pulley, 14mm bore, 60 tooth", "pulley", "goBILDA", pulley_env,
     tooth_count=d(60, "gb-3421"), pitch_diameter_mm=d(38.2, "gb-3421"), flange_od_mm=d(40, "gb-3421"),
     width_mm=d(10, "gb-3421", "overall"), bore_mm=d(14, "gb-3421"))
part("3310-0014-0014", None, "3310 8mm Pitch Steel Hub-Mount Sprocket, 14mm bore, 14 tooth", "sprocket", "goBILDA",
     env(("od_mm", 2), ("width_mm", 1)),
     tooth_count=d(14, "gb-3310"), pitch_diameter_mm=d(35.95, "gb-3310"), od_mm=d(39.2, "gb-3310"),
     width_mm=d(10.8, "gb-3310", "overall"), pitch_mm=d(8, "gb-3310"))

# REV
for pn, length in (("REV-41-1568", 120), ("REV-41-1431", 225), ("REV-41-1432", 420), ("REV-41-1017", 1000), ("REV-41-1569", 1000)):
    part(pn, "rev-15mm-extrusion", f"15mm Extrusion, {length}mm", length_mm=d(length, "rev-ext"))
part("REV-41-1430", "rev-15mm-extrusion", "15mm Extrusion, 150mm, 45 degree ends",
     envelope=env(("profile_mm", 2)), nominal_length_mm=d(150, "rev-ext", "45 degree ends: not compared with the box"))
for pn, length in (("REV-41-1093", 1000), ("REV-41-1586", 1000), ("REV-41-1587", 420)):
    part(pn, "rev-15x30-extrusion", f"15mm x 30mm Extrusion, {length}mm", length_mm=d(length, "rev-ext30"))
for num, length in ((1772, 88), (1770, 152), (1767, 248), (1765, 312), (1763, 376), (1762, 408), (1761, 440), (1760, 1000)):
    part(f"REV-41-{num}", "rev-c-channel", f"45mm x 15mm C Channel, {length}mm", length_mm=d(length, "rev-c"))
for num, length in ((1755, 24), (1753, 56), (1752, 88), (1750, 152), (1747, 248), (1745, 312), (1743, 376), (1742, 408), (1741, 440), (1740, 1000)):
    part(f"REV-41-{num}", "rev-u-channel", f"45mm U Channel, {length}mm", length_mm=d(length, "rev-u"))
for num, length in ((1347, 75), (1348, 90), (1349, 135), (1362, 400)):
    part(f"REV-41-{num}", "rev-hex-shaft", f"5mm Hex Shaft, {length}mm", length_mm=d(length, "rev-hex"))

part("REV-41-1326", None, "Through Bore Bearing Short", "bearing", "REV", env(("flange_od_mm", 2), ("width_mm", 1)),
     hex_bore_mm=d(5.0, "rev-1326"), od_mm=d(9.0, "rev-1326"), flange_od_mm=d(13.0, "rev-1326"),
     flange_thickness_mm=d(2.0, "rev-1326"), barrel_length_mm=d(3.0, "rev-1326"),
     width_mm=d(5, "rev-1326-page", "overall width; matches 2.0 flange + 3.0 barrel on the drawing"))
part("REV-41-1329", None, "Through Bore Bearing Long", "bearing", "REV", env(("flange_od_mm", 2)),
     hex_bore_mm=d(5.0, "rev-1329"), od_mm=d(9.0, "rev-1329"), flange_od_mm=d(13.0, "rev-1329"),
     flange_thickness_mm=d(2.0, "rev-1329"),
     barrel_length_mm=d(9.0, "rev-1329", "the product page lists 3mm for both bearings; length not compared"))
part("REV-49-1559", None, "8 x 12 Flanged Ball Bearing", "bearing", "REV", env(("flange_od_mm", 2), ("width_mm", 1)),
     id_mm=d(8.0, "rev-1559"), od_mm=d(12.0, "rev-1559"), flange_od_mm=d(13.6, "rev-1559"),
     flange_thickness_mm=d(0.8, "rev-1559"), width_mm=d(3.5, "rev-1559"))
part("REV-41-1147", None, "High Strength Hex Hub", "hub", "REV", env(("flange_od_mm", 2)),
     hex_bore_mm=d(5.05, "rev-1147"), flange_od_mm=d(21, "rev-1147"), flange_thickness_mm=d(3.20, "rev-1147"),
     boss_length_mm=d(7, "rev-1147"), bolt_circle_mm=d(16, "rev-1147"))
part("REV-41-1327", None, "Shaft Collar", "collar", "REV", env(("od_mm", 2), ("width_mm", 1)),
     bore_mm=d(6.0, "rev-1327"), od_mm=d(13.0, "rev-1327"), width_mm=d(8.0, "rev-1327"))
part("REV-41-1629", None, "Slim Shaft Collar", "collar", "REV", env(("od_mm", 2), ("width_mm", 1)),
     bore_mm=d(6.0, "rev-1629"), od_mm=d(11.3, "rev-1629"), width_mm=d(4.5, "rev-1629"))
part("REV-41-1291", None, "HD Hex Motor", "motor", "REV", [],
     body_diameter_mm=d(38.8, "rev-1291", "the docs page says 37mm; not compared"),
     motor_length_mm=d(74.0, "rev-1291", "face to back, excluding the connector"),
     face_hole_spacing_mm=d(25.0, "rev-1291"), pilot_diameter_mm=d(13.0, "rev-1291"))
part("REV-41-1300", None, "Core Hex Motor", "motor", "REV",
     env(("body_length_mm", 1), ("body_height_mm", 1), ("body_thickness_mm", 1)),
     body_length_mm=d(95.72, "rev-1300"), body_height_mm=d(36.47, "rev-1300"), body_thickness_mm=d(34.50, "rev-1300"),
     axis_to_bottom_mm=d(16.48, "rev-1300"), bolt_circle_mm=d(16, "rev-1300"), hex_bore_mm=d(5, "rev-1300"))
for pn in ("REV-41-3334", "REV-41-3336"):
    part(pn, None, "Smart Robot Servo V2", "servo", "REV",
         env(("tab_length_mm", 1), ("body_width_mm", 1), ("overall_height_mm", 1)),
         body_width_mm=d(20.2, "rev-srs2"), tab_length_mm=d(54.0, "rev-srs2"),
         overall_height_mm=d(43.6, "rev-srs2", "spline top to case bottom"), hole_spacing_across_mm=d(10.0, "rev-srs2"),
         hole_diameter_mm=d(4.5, "rev-srs2"), spline=d("H25T", "rev-srs2"))
part("REV-41-1097", None, "Smart Robot Servo (V1)", "servo", "REV", [],
     body_size=d("40.2 x 20.0 x 38.0mm, axes not labelled", "rev-srs1"), spline_teeth=d(25, "rev-srs1"))
part("REV-41-1828", None, "Aluminum Servo Horn V2", "horn", "REV", env(("od_mm", 2), ("thickness_mm", 1)),
     od_mm=d(40.0, "rev-1828"), thickness_mm=d(7.0, "rev-1828", "overall"), outer_hole_circle_mm=d(32.0, "rev-1828"),
     inner_hole_circle_mm=d(16.0, "rev-1828"))
part("REV-31-1595", None, "Control Hub", "controller", "REV",
     env(("length_mm", 1), ("width_mm", 1), ("height_mm", 1)),
     length_mm=d(143, "rev-ctrl"), width_mm=d(103, "rev-ctrl"), height_mm=d(29.5, "rev-ctrl"),
     hole_spacing_mm=d("128 x 88", "rev-ctrl"), hole_diameter_mm=d(3.4, "rev-ctrl"))
part("REV-31-1153", None, "Expansion Hub", "controller", "REV",
     env(("length_mm", 1), ("width_mm", 1), ("height_mm", 1)),
     length_mm=d(143, "rev-1153"), width_mm=d(103, "rev-1153"), height_mm=d(29.5, "rev-1153"),
     mass_g=d(209, "rev-1153-basics"))
part("REV-31-1302", None, "Slim Battery", "battery", "REV", [],
     max_length_mm=d(113.5, "rev-1302"), max_width_mm=d(90.5, "rev-1302"), max_thickness_mm=d(23, "rev-1302"),
     mass_g=d(567, "rev-1302-page"))

lib = {
    "format": 1,
    "about": ("Published dimensions of off-the-shelf FTC parts, by part number. Every value names its "
              "source: a vendor page or drawing, copied from the row of the ftc-parts skill reference "
              "file given in the source's 'ref'. Values marked 'derived' add two sourced values; the "
              "note says which. A dimension with no source is left out, never guessed."),
    "retrieved": "2026-12-10",
    "sources": {k: {"title": t, **({"url": u} if u else {}), "ref": r} for k, (t, u, r) in S.items()},
    "families": families,
    "parts": parts,
}
used = {v["source"] for e in [*families.values(), *parts] for v in e["dims"].values()}
missing = used - set(S)
assert not missing, missing
OUT = Path(__file__).resolve().parents[1] / "engine" / "src" / "jig" / "parts" / "data" / "library.json"
text = json.dumps(lib, indent=1)
if "--check" in sys.argv:
    same = OUT.read_text(encoding="utf-8") == text
    print("library.json is up to date" if same else "library.json is out of date: run scripts/build_parts_library.py")
    sys.exit(0 if same else 1)
OUT.write_text(text, encoding="utf-8")
print(len(parts), "parts,", len(families), "families,", len(used), "sources used")
