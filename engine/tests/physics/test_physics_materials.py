"""Printed-part allowables: across layers by default, infill knock-down, warnings."""

import json
from importlib import resources

import pytest


def test_across_is_default_and_lower(run):
    across = run("printed_allowable", material="bambu_petg_basic")["values"]["allowable_MPa"]
    along = run("printed_allowable", material="bambu_petg_basic", direction="along")
    # across = min(datasheet Z 35, 0.46 x XY 51 = 23.46); along = XY 51
    assert across == pytest.approx(23.46)
    assert along["values"]["allowable_MPa"] == pytest.approx(51)


@pytest.mark.parametrize(
    "material, expected",
    [
        ("bambu_pla_basic", min(31, 0.55 * 35)),  # 19.25
        ("prusament_pla", 0.55 * 51),  # no Z on the sheet: 28.05
        ("bambu_asa", min(31, 0.29 * 37)),  # 10.73
        ("bambu_pa6_cf", min(48, 0.5 * 102)),  # 48
        ("bambu_pc", min(56, 0.5 * 62)),  # 31
    ],
)
def test_across_values(run, material, expected):
    v = run("printed_allowable", material=material)["values"]["allowable_MPa"]
    assert v == pytest.approx(expected)


def test_infill_knockdown(run):
    # 20%: 15.6 / 36.4 = 0.42857; 35% interpolates to 0.42857 + (0.53846 - 0.42857) / 2
    v20 = run("printed_allowable", material="bambu_petg_basic", infill_percent=20)["values"]
    assert v20["allowable_MPa"] == pytest.approx(23.46 * 0.4286, rel=1e-3)
    v35 = run("printed_allowable", material="bambu_petg_basic", infill_percent=35)["values"]
    assert v35["allowable_MPa"] == pytest.approx(23.46 * (0.4286 + 0.5385) / 2, rel=1e-3)
    low = run("printed_allowable", material="bambu_petg_basic", infill_percent=10)
    assert low["values"]["allowable_MPa"] is None
    assert any("below 20%" in u for u in low["unknowns"])


def test_no_infill_given_is_said(run):
    out = run("printed_allowable", material="bambu_pla_basic")
    assert any("infill not given" in a for a in out["assumptions"])


def test_creep_and_heat(run):
    out = run(
        "printed_stress_check",
        stress_MPa=5,
        safety_factor=2,
        material="bambu_pla_basic",
        sustained_load=True,
    )
    # 19.25 / 5 = 3.85 would pass, but the PLA creep warning sends it to review
    assert out["safety_factor"] == pytest.approx(3.85)
    assert out["status"] == "borderline"
    assert any("creep" in w for w in out["warnings"])
    hot = run(
        "printed_stress_check",
        stress_MPa=5,
        safety_factor=2,
        material="bambu_pla_basic",
        temperature_C=50,
    )
    assert hot["status"] == "borderline"
    over = run(
        "printed_stress_check",
        stress_MPa=5,
        safety_factor=2,
        material="bambu_pla_basic",
        temperature_C=60,
    )
    assert over["status"] == "unknown"


def test_unknown_material(fails):
    err = fails("unknown_material", "printed_allowable", material="mystery_pla")
    assert "bambu_pla_basic" in err.data["options"]


def test_every_data_entry_has_a_source():
    root = resources.files("jig.physics").joinpath("data")
    for f in root.iterdir():
        if not f.name.endswith(".json"):
            continue
        d = json.loads(f.read_text(encoding="utf-8"))

        def walk(node, path, fname=f.name):
            if isinstance(node, dict):
                numeric = [
                    k
                    for k, v in node.items()
                    if isinstance(v, (int, float)) and not isinstance(v, bool)
                ]
                if numeric and "source" not in node and not any("source" in str(k) for k in node):
                    parent_has = any("source" in p for p in path)
                    assert parent_has, f"{fname}:{'/'.join(path)} has numbers but no source"
                for k, v in node.items():
                    walk(v, path + [k] + (["source"] if "source" in node else []), fname)
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    walk(v, path + [str(i)], fname)

        walk(d, [])


def test_tpu_grades_have_strength_with_a_warning(run):
    r = run("printed_allowable", material="bambu_tpu_95a_hf")
    # across the layers: min(sheet Z 22.3, default ratio 0.5 x XY 27.3 = 13.65)
    assert r["values"]["allowable_MPa"] == pytest.approx(13.65)
    assert any("stretches a long way" in w for w in r["warnings"])
    assert r["status"] != "pass"  # a warning never lets it pass outright


def test_tpu_without_a_tensile_value_is_unknown(run):
    r = run("printed_allowable", material="polymaker_polyflex_tpu95")
    assert r["values"]["allowable_MPa"] is None
    assert any("no tensile strength" in u for u in r["unknowns"])


def test_densities_come_from_the_sheets():
    from jig.physics.materials import density

    d = density("bambu_petg_basic")
    assert d["density_g_cm3"] == 1.25 and d["method"] == "ISO 1183" and d["source"].startswith("Bambu PETG Basic TDS V3.0, https://")
    assert density("bambu_tpu_95a")["density_g_cm3"] == 1.20
    assert "V3.0" in density("bambu_tpu_95a")["source"]
    # a range on the sheet, or a table that could not be read: unknown, never a typical value
    assert density("polymaker_polyflex_tpu95")["density_g_cm3"] is None
    assert "range" in density("polymaker_polyflex_tpu95")["reason"]
    assert density("polymaker_fiberon_pa6_cf20")["density_g_cm3"] is None
    assert density("al_6061_t6")["density_g_cm3"] is None
