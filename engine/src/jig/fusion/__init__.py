"""Fusion script writer: the same part file as a real, editable Fusion timeline, with a self-check.

Public API:
    write_script(part, out, overrides=None, folder=None, local_config=None, team_config=None, doc_name=None)
        build natively, then write a Fusion script (the runtime plus a plan); returns a summary dict
    write_params_script(part, out, sets, doc_name=...)   script that changes user parameters in Fusion
    make_plan(build_result, ...) -> dict                 the plan the script runs (testable without Fusion)
    parse_output(text, tag="JIG_SELF_CHECK") -> dict     the JSON a script printed
    compare(build_result, report) -> dict                first feature where Fusion and native disagree
    compare_metrics(native, fusion) -> dict              one feature's volume, box and face comparison

Where scripts write (jig.fusion.target, jig.fusion.config; spec 6.6, 6.8, 7): jig-team.json's work
folder, subfolders, robot copy and never-edit list, pinned to the sandbox when jig-local.json names one.
Scripts carry only the two files' paths; target.py and guard_runtime.py are pasted into each script
and assert hub, project, folder and document in Fusion before any write.
    config.load(team_config=None, local_config=None, *starts) -> Target

Placing parts in a robot copy (jig.fusion.place, spec 6.6):
    write_copy_script(out, source_name=..., copy_name=...)        sandbox only: copies the robot (name must carry "Jig copy")
    write_place_script(brief, snapshot, out, copy_name=None)       placement script plus <out>.expect.json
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
