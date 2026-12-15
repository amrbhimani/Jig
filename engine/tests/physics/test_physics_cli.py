"""The CLI: list, describe, run, one compact JSON document each."""

import json

from jig.cli import main


def _out(capsys):
    text = capsys.readouterr().out
    assert text.count("\n") == 1
    return json.loads(text)


def test_list(capsys):
    assert main(["physics", "list"]) == 0
    names = {c["name"] for c in _out(capsys)["calcs"]}
    assert {
        "beam",
        "bolt_group",
        "belt_pretension_vs_motor",
        "motor_operating_point",
        "slide_force",
        "fin_bending",
        "printed_allowable",
    } <= names


def test_describe(capsys):
    assert main(["physics", "describe", "beam"]) == 0
    d = _out(capsys)
    inputs = {i["name"]: i for i in d["inputs"]}
    assert inputs["length_mm"]["unit"] == "mm" and inputs["length_mm"]["required"]
    assert inputs["direction"]["default"] == "across"
    assert "bambu_petg_basic" in d["options"]["material"]


def test_run(capsys):
    args = json.dumps(
        {
            "support": "cantilever",
            "load_type": "point",
            "length_mm": 100,
            "load_N": 100,
            "section": {"shape": "rectangle", "width_mm": 10, "height_mm": 20},
            "allowable_MPa": 45,
            "safety_factor": 2,
        }
    )
    assert main(["physics", "run", "beam", "--json", args]) == 0
    d = _out(capsys)
    assert d["status"] == "pass" and d["value"] == 15.0
    assert d["inputs"]["length_mm"] == 100


def test_run_errors(capsys):
    assert main(["physics", "run", "beam", "--json", '{"length_mm": 1}']) == 1
    err = _out(capsys)["error"]
    assert err["code"] == "missing_input" and "load_N" in err["missing"]
    assert main(["physics", "run", "nope"]) == 1
    assert _out(capsys)["error"]["code"] == "unknown_calc"
    assert main(["physics", "run", "beam", "--json", "{bad"]) == 1
    assert _out(capsys)["error"]["code"] == "invalid_json"
    assert (
        main(
            [
                "physics",
                "run",
                "motion_profile",
                "--json",
                '{"distance_mm": 1, "time_s": 1, "x": 2}',
            ]
        )
        == 1
    )
    assert _out(capsys)["error"]["code"] == "unknown_input"


def test_every_calc_describes(capsys):
    from jig.physics.catalog import describe, list_calcs

    for c in list_calcs():
        d = describe(c["name"])
        for i in d["inputs"]:
            assert "help" in i, f"{c['name']}.{i['name']} has no help text"
