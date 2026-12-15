import pytest

from jig.snapshot.partnumbers import parse_part_number


@pytest.mark.parametrize(
    ("name", "sku", "kind", "attrs"),
    [
        ("1120-0005-0152 U-Channel (5 hole)", "1120-0005-0152", "channel", {"hole_count": 5, "length_mm": 152.0}),
        ("5203-2402-0019 Yellow Jacket", "5203-2402-0019", "motor", {"ratio": 19.2, "free_speed_rpm": 312.5}),
        ("5202-0002-0005", "5202-0002-0005", "motor", {"ratio": 5.2, "free_speed_rpm": 1153.8}),
        ("2106-4008-0480 REX shaft", "2106-4008-0480", "shaft", {"length_mm": 48.0}),
        ("2101-0008-0300", "2101-0008-0300", "shaft", {"diameter_mm": 8.0, "length_mm": 300.0}),
        ("2800-0004-0016 screw", "2800-0004-0016", "screw", {"thread": "M4", "length_mm": 16.0}),
        ("1501-0006-0350", "1501-0006-0350", "standoff", {"diameter_mm": 6.0, "length_mm": 35.0}),
        ("3417-4008-0016 pulley", "3417-4008-0016", "pulley", {"tooth_count": 16}),
        ("3412-0009-0280 belt", "3412-0009-0280", "belt", {"width_mm": 9.0, "pitch_length_mm": 280.0, "tooth_count": 56}),
        ("Mount_1611-0514-4008_v2", "1611-0514-4008", "bearing", None),
    ],
)
def test_gobilda(name, sku, kind, attrs):
    p = parse_part_number(name)
    assert p is not None and p.vendor == "goBILDA"
    assert (p.sku, p.kind) == (sku, kind)
    if attrs is not None:
        for k, v in attrs.items():
            assert p.attributes[k] == pytest.approx(v, abs=0.05) if isinstance(v, float) else p.attributes[k] == v


@pytest.mark.parametrize(
    ("name", "sku", "kind", "variant"),
    [
        ("REV-41-1300 Core Hex", "REV-41-1300", "motor", None),
        ("rev_45-1234 bracket", "REV-45-1234", None, None),
        ("REV-41-1600-PK8", "REV-41-1600-PK8", "gearbox", "PK8"),
        ("Core Hex (REV 41-1300):1", "REV-41-1300", "motor", None),
    ],
)
def test_rev(name, sku, kind, variant):
    p = parse_part_number(name)
    assert p is not None and p.vendor == "REV"
    assert (p.sku, p.kind) == (sku, kind)
    assert p.attributes.get("variant") == variant


def test_unknown_series_still_parses_without_kind():
    p = parse_part_number("9999-0000-0001 mystery")
    assert p is not None and p.kind is None and p.sku == "9999-0000-0001"


@pytest.mark.parametrize("name", ["", "plain part", "12345-6789-0123", "REV-41-13000", "1120-0005"])
def test_no_match(name):
    assert parse_part_number(name) is None


def test_rev_wins_over_digit_runs():
    p = parse_part_number("REV-41-1300 2024-0101-0001")
    assert p.vendor == "REV"
