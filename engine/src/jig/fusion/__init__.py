"""Fusion script writer: the same part file as a real, editable Fusion timeline, with a self-check.

Public API:
    write_script(part, out, overrides=None, folder="export-checks", local_config=None, doc_name=None)
        build natively, then write a Fusion script (the runtime plus a plan); returns a summary dict
    write_params_script(part, out, sets, doc_name=...)   script that changes user parameters in Fusion
    make_plan(build_result, ...) -> dict                 the plan the script runs (testable without Fusion)
    parse_output(text, tag="JIG_SELF_CHECK") -> dict     the JSON a script printed
    compare(build_result, report) -> dict                first feature where Fusion and native disagree
    compare_metrics(native, fusion) -> dict              one feature's volume, box and face comparison

Placing parts in a robot copy (jig.fusion.place, spec 6.6):
    write_copy_script(out, source_name=..., copy_name=...)        script that copies the robot (name must carry "Jig copy")
    write_place_script(brief, snapshot, out, copy_name=...)        placement script plus <out>.expect.json
    make_place_plan(brief, snapshot, copy_name=...) -> (plan, expect)
    compare(expect, report) / verify_import(expect, snapshot)     the self-check table; the re-import check
"""

from jig.fusion.writer import (
    compare,
    compare_metrics,
    make_plan,
    parse_output,
    write_params_script,
    write_script,
)

__all__ = ["compare", "compare_metrics", "make_plan", "parse_output", "write_params_script", "write_script"]
