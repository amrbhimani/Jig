"""Every error a `jig` command or MCP tool ends with is coded JSON with a `fix`.

jig.cli.main and jig.mcp.engine call `as_error` on whatever a command raised:
- a JigError keeps its code and data; one without a `fix` gets the table's (FIXES here, then
  jig.audit.next_step.NEXT), or a general one;
- an OSError, a text file that is not UTF-8, JSON that does not parse, a geometry file that
  cannot be imported, a failure inside the geometry kernel (OpenCascade), a number too big for the
  arithmetic and running out of memory each have a code of their own with a fix;
- anything else is `internal_error`: a bug in jig, with the file and line it came from.
Set JIG_DEBUG=1 to see the original traceback (the command line raises it; the MCP engine adds it
to the error as `traceback`), so a real bug is never hidden behind a tidy message.

`finite` replaces NaN and Infinity with null before anything is printed, and lists where it did
so under `not_finite`: JSON has no such numbers, and a reader must not take them as measured.
tests/test_errors.py fails when a code is raised without a fix and is not in the tables.
"""

from __future__ import annotations

import errno
import json
import math
import os
import re
import traceback
from pathlib import Path
from typing import Any

from jig.core import JigError

DEBUG_ENV = "JIG_DEBUG"
DEBUG_HINT = f"run it again with {DEBUG_ENV}=1 to see where it failed"

_HELP = "check the value against `jig <command> --help` (docs/guide/commands.md) and try again"

FIXES: dict[str, str] = {
    # arguments and values given on the command line
    "bad_arguments": "check the command's arguments against `jig <command> --help`",
    "bad_option": _HELP,
    "bad_value": _HELP,
    "bad_set": "give each --set as name=value with a number or an expression of the part's parameters",
    "bad_units": "give a unit the part format knows; docs/part-format.md lists them",
    "bad_count": "give a whole number of 1 or more",
    "bad_radius": "give a radius greater than 0",
    "bad_color": "give a colour as a name or #rrggbb",
    "bad_label": "give a short label of plain text",
    "bad_item": "give each item as the render reference describes (docs/guide/commands.md, render)",
    "bad_pose": "give the pose as joint=value pairs with joint names from the snapshot",
    "bad_orientation": "give the orientation as one of the names the error lists",
    "bad_bed": "give the bed size in mm, or a printer name `jig plate --help` lists",
    "bad_shape": "rebuild the part (`jig build`); the shape given is not a valid solid",
    "bad_report": "point at an audit report.json written by `jig audit`",
    "invalid_json": "give the inputs as one JSON object, e.g. '{\"name\": value}'",
    "same_file": "give an output path that is not the input file",
    # part files (docs/part-format.md)
    "bad_yaml": "fix the YAML syntax at the line the message names",
    "bad_part": "a part file is a YAML mapping with version, params and features; see docs/part-format.md",
    "bad_version": "set `version` to the part-format version docs/part-format.md gives",
    "bad_field": "fix or remove the field the error names; docs/part-format.md lists each feature's fields",
    "bad_feature": "fix the feature the error names; docs/part-format.md lists the feature kinds and their fields",
    "bad_feature_name": "give each feature a name of letters, digits and underscores",
    "bad_entity": "fix the sketch entity the error names (docs/part-format.md, sketches)",
    "bad_param": "give the parameter a number, or an expression of parameters defined before it",
    "bad_param_name": "use a parameter name of letters, digits and underscores, defined in params",
    "bad_selector": "fix the selector; docs/part-format.md lists the selector forms",
    "bad_loft": "give a loft two or more closed profiles on different planes",
    "duplicate_body": "give each body its own name",
    "duplicate_feature": "give each feature its own name",
    "duplicate_param": "define each parameter once",
    "unknown_body": "use a body name made by an earlier feature",
    "unknown_feature": "use the name of an earlier feature",
    "unknown_param": "use a parameter defined in params (the error lists them)",
    "wrong_feature_kind": "point at a feature of the kind the error names",
    "which_body": "name the body with `body:`; the part has more than one",
    "no_body": "add a feature that makes a solid (extrude, revolve, box) before this one",
    "no_profile": "close the sketch's outline so it encloses an area",
    "no_points": "give the holes' positions as points in the sketch",
    "empty_result": "the feature removed everything: check its size and position against the body",
    "split_body": "the feature cut the body in two: change its size or position, or make two bodies",
    "face_not_flat": "point the feature at a flat face",
    "face_not_square": "pick a face whose edges meet at right angles, or sketch on a plane instead",
    "hole_needs_face": "give the hole a flat face with `on:`, or a plane",
    "hole_sketch_curves": "hole positions are points; draw the curves in another sketch",
    "not_patternable": "pattern a feature that adds or removes material (extrude, hole, cut)",
    "outlines_touch": "move the sketch's outlines apart or join them into one",
    "sketch_not_closed": "close the outline: its last point must meet its first",
    "selector_count": "make the selector match exactly as many items as the feature needs (the error says how many it matched)",
    "selector_no_match": "the selector matched nothing: check its direction and position against the body",
    "kernel_failed": "the geometry kernel could not make this feature: change its size or position a little, or split it in two",
    # files
    "no_solid": "give a file holding a solid body (a .brep or .step from `jig build`, or a part .yaml)",
    "empty_shape": "rebuild the part: the file holds no solid",
    "distance_failed": "the kernel could not measure the distance: check that both shapes are solids (`jig measure FILE`)",
    "unsupported_file": "give a .brep, .step or .stl file",
    "unsupported_format": "use one of the formats the error lists",
    "nothing_to_export": "give at least one part to export",
    "export_failed": "check that the output folder exists and can be written, and that the part is a valid solid",
    "brep_write_failed": "check that the folder exists and can be written, and that there is free disk space",
    "step_write_failed": "check that the folder exists and can be written, and that there is free disk space",
    "stl_read_failed": "re-export the STL from the CAD",
    "stl_not_closed": "re-export the mesh as a closed solid, or give the STEP instead",
    "output_not_empty": "give an empty or new output folder",
    "recipe_not_one_solid": "this is a bug in the test robot's recipe: report it with the part's name",
    # render, plate, view
    "nothing_to_draw": "give a part or a snapshot with geometry to draw",
    "nothing_near": "pick a part that has others near it, or widen the view",
    "no_match": "use an occurrence or component name from the snapshot (`jig snapshot measure DIR find TEXT`)",
    "unknown_view": "use a view name the error lists",
    "section_empty": "move the section plane so it cuts the part",
    "needs_exact_geometry": "give the part's .brep or .step, not a mesh",
    "joint_no_limits": "give the joint value explicitly, or add limits to the joint in the CAD",
    "unknown_part": "use a part id the error lists",
    "part_too_tall": "lay the part on another face or use a taller printer",
    "plate_too_small": "use fewer copies or a larger bed, or split the parts over two plates",
    "bench_failed": "re-prepare the snapshot (`jig snapshot prepare DIR`) and run it again",
    # physics (docs/modules/physics.md)
    "invalid_input": "give the input as the calculation describes (`jig physics list` gives each input's unit)",
    "missing_input": "give every input the calculation needs (`jig physics list` names them)",
    "unknown_input": "use an input name the calculation knows (`jig physics list`)",
    "unknown_calc": "use a calculation name from `jig physics list`",
    "unknown_material": "use a material name the error lists",
    "unknown_name": "use a name from the list the error gives",
    "unknown_value": "use one of the values the error lists",
    "negative_load": "give the load as a positive number",
    "zero_load": "give a load greater than 0",
    "will_not_move": "the motor cannot move this load: use a lower ratio, a stronger motor or a lighter load",
    # Fusion and the test robot
    "copy_by_team": "Jig changes only its own copies; ask the team to change this one, or make a new copy",
    "not_a_copy": "point at a copy Jig made in the work folder",
    "mount_removed": "put the mount back in the robot copy, or place the part again",
    "not_placed": "place the part first",
    "no_report": "run the step that writes the report first",
    "no_self_check": "run the writer's self-check, or rebuild with this engine",
    "no_local_config": "make jig-local.json from jig-local.example.json",
    "no_parameter_change": "give at least one parameter with a new value",
    "no_parts": "give at least one part",
    "unknown_set": "use a set name the error lists",
    "duplicate_component_ids": "re-export from Fusion: two components have the same id",
    "not_a_fusion_import": "point at a folder made by the Fusion import",
    "previous_not_an_import": "point at an earlier Fusion import folder",
    "up_axis_unclear": "say which axis is up",
    "joint_type_not_supported": "use a revolute, slider or rigid joint in the test robot",
    "joint_value_not_supported": "give the joint a value inside its limits",
    "linked_document_twice": "link each document once",
    "not_realisable": "this test robot cannot be written to Fusion as it is: report it with the error",
    "unknown_fault": "use a fault name the error lists",
    # operating system and the like (from as_error)
    "file_not_found": "check the path: the file or folder does not exist",
    "is_a_folder": "give a file path, not a folder",
    "not_a_folder": "a part of the path is a file: give a folder there",
    "permission_denied": "use a path you can read and write, or change the file's permissions",
    "disk_full": "free some disk space and run it again",
    "file_exists": "give a path that does not exist yet, or remove the file first",
    "os_error": "check the path and the disk; the message gives the system's reason",
    "not_utf8": "save the file as UTF-8 text",
    "file_unreadable": "the file is not a valid file of its type: rebuild or re-export it (a .brep from `jig build`, a .step from the CAD)",
    "bad_json": "fix the JSON where the message says (if Jig wrote the file, delete it: it is made again)",
    "number_out_of_range": ("give values of a sensible size: one of them makes the arithmetic overflow or divide by zero "
                            f"(if they are sensible, this is a bug in jig: {DEBUG_HINT})"),
    "out_of_memory": "close other programs, use fewer workers (JIG_WORKERS), or check a smaller part of the robot",
    "internal_error": f"this is a bug in jig: {DEBUG_HINT}, and report it with the command",
}

_PATTERNS = [(re.compile(r"^bad_\w+_config$"), "fix the JSON in the config file the error names (jig-team.json, jig-local.json)")]
_GENERAL = "read the message: it says what was wrong; `jig <command> --help` gives the options"


def fix_for(code: str) -> str | None:
    """The table's fix for a code (ours, then the audit's), or None."""
    if code in FIXES:
        return FIXES[code]
    from jig.audit.next_step import NEXT

    if code in NEXT:
        return NEXT[code]
    for pat, fix in _PATTERNS:
        if pat.match(code):
            return fix
    return None


def debug() -> bool:
    """JIG_DEBUG is set: show the original traceback of an unexpected error."""
    return os.environ.get(DEBUG_ENV, "").strip().lower() not in ("", "0", "false", "no")


def _where(err: BaseException) -> str | None:
    tb = traceback.extract_tb(err.__traceback__)
    return f"{Path(tb[-1].filename).name}:{tb[-1].lineno}" if tb else None


_OS_CODES = {
    errno.ENOENT: "file_not_found", errno.EISDIR: "is_a_folder", errno.ENOTDIR: "not_a_folder",
    errno.EACCES: "permission_denied", errno.EPERM: "permission_denied", errno.EROFS: "permission_denied",
    errno.ENOSPC: "disk_full", errno.EEXIST: "file_exists",
}


def as_error(err: BaseException, *, command: str | None = None) -> JigError:
    """The coded error, with a fix, that a command ending with `err` reports."""
    if isinstance(err, JigError):
        if not err.data.get("fix"):
            err.data["fix"] = fix_for(err.code) or _GENERAL
        return err
    extra: dict[str, Any] = {"command": command} if command else {}
    if isinstance(err, OSError):
        code = _OS_CODES.get(err.errno if err.errno is not None else -1, "os_error")
        path = err.filename
        msg = (err.strerror or f"{type(err).__name__}: {err}") + (f": {path}" if path is not None else "")
        if path is not None:
            extra["path"] = str(path)
        if err.filename2 is not None:
            extra["path2"] = str(err.filename2)
        return JigError(code, msg, **extra, where=_where(err), fix=FIXES[code])
    if isinstance(err, UnicodeError):
        return JigError("not_utf8", f"a file is not UTF-8 text ({err})", **extra, where=_where(err), fix=FIXES["not_utf8"])
    if isinstance(err, json.JSONDecodeError):
        return JigError("bad_json", f"a JSON file could not be read: {err}", **extra, where=_where(err), fix=FIXES["bad_json"])
    if isinstance(err, ValueError) and str(err).startswith("Could not import"):  # build123d's importers
        return JigError("file_unreadable", str(err), **extra, where=_where(err), fix=FIXES["file_unreadable"])
    if type(err).__module__.startswith("OCP"):  # an OpenCascade exception (Standard_Failure and the like)
        return JigError("kernel_failed", f"the geometry kernel failed: {type(err).__name__}: {err}".strip(), **extra,
                        where=_where(err), fix=FIXES["kernel_failed"])
    if isinstance(err, (OverflowError, ZeroDivisionError)):
        return JigError("number_out_of_range", f"{type(err).__name__}: {err}", **extra, where=_where(err),
                        fix=FIXES["number_out_of_range"])
    if isinstance(err, MemoryError):
        return JigError("out_of_memory", "ran out of memory", **extra, where=_where(err), fix=FIXES["out_of_memory"])
    return JigError("internal_error", f"{type(err).__name__}: {err}".strip(), **extra, where=_where(err),
                    fix=FIXES["internal_error"])


def finite(obj: Any) -> Any:
    """`obj` with NaN and ±Infinity replaced by None; where any were, a top-level dict gets a
    `not_finite` list of their paths (e.g. "measured.min_mm[2]")."""
    found: list[str] = []

    def walk(x: Any, path: str) -> Any:
        if isinstance(x, float):
            if math.isfinite(x):
                return x
            found.append(path or "(result)")
            return None
        if isinstance(x, dict):
            return {k: walk(v, f"{path}.{k}" if path else str(k)) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [walk(v, f"{path}[{i}]") for i, v in enumerate(x)]
        return x

    out = walk(obj, "")
    if found and isinstance(out, dict):
        out["not_finite"] = found[:50]
    return out
