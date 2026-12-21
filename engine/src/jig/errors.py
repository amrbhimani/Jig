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
    "bad_units": "fix the arithmetic: add lengths to lengths, angles are in deg, and counts use parameters with no unit",
    "bad_count": "give a whole number of 1 or more",
    "bad_radius": "give a radius greater than 0",
    "bad_color": "give a colour name, or RGB values from 0 to 1 or 0 to 255",
    "bad_label": "give each label a point or a face",
    "bad_item": "give each item one of geom, shape, mesh or path",
    "bad_pose": "give the pose as Joint=value pairs, with joint names from the snapshot and numbers for values",
    "bad_orientation": "give direction vectors that are not zero, with bed_x at right angles to bed_normal",
    "bad_bed": "give the bed size as x y or x y z in mm (--bed-mm 256 256 256)",
    "bad_shape": "give a shape as a .brep or .step path, or a part .yaml",
    "bad_report": "point at an audit report.json written by `jig audit`",
    "invalid_json": "give the inputs as one JSON object, e.g. '{\"name\": value}'",
    "same_file": "give an output path that is not the input file",
    # part files (plugin/skills/jig-part-format/references: features.md, selectors.md, errors.md)
    "bad_yaml": "fix the YAML at the line the message names: check the indentation, and quote text that holds ':' or '#'",
    "bad_part": "a part file is a YAML mapping with name, params and features, and jig_part: 0; see plugin/skills/jig-part-format/references/features.md",
    "bad_version": "set jig_part to 0, the part-format version this engine reads (or leave it out)",
    "bad_field": "use the field names exactly as plugin/skills/jig-part-format/references/features.md gives them; the message names the field",
    "bad_feature": "start each feature with its kind and its name, e.g. `- extrude: Plate`; plugin/skills/jig-part-format/references/features.md lists the kinds",
    "bad_feature_name": "remove the characters the message names from the feature name (selector rules use them)",
    "bad_entity": "one entity kind per list item; a circle needs d or r, a rect needs center or corner",
    "bad_param": "give the parameter a number, or an expression of parameters defined before it",
    "bad_param_name": "start the name with a letter, use only letters, digits and _, and avoid the reserved words",
    "bad_selector": "fix the rule; plugin/skills/jig-part-format/references/selectors.md lists the groups and filters",
    "bad_loft": "give each lofted sketch exactly one closed outline, with no holes inside it",
    "duplicate_body": "give each body its own name",
    "duplicate_feature": "give each feature its own name",
    "duplicate_param": "define each parameter once",
    "unknown_body": "use a body name made by an earlier feature",
    "unknown_feature": "use the name of an earlier feature",
    "unknown_param": "use a parameter the part defines in params, above where it is used",
    "wrong_feature_kind": "point at a feature of the kind the error names",
    "which_body": "the part has several bodies: add `body: Name` to the feature",
    "no_body": "add a feature that makes a solid (an extrude or revolve) before this one",
    "no_profile": "add a closed outline to the sketch; points alone only work for holes",
    "no_points": "a hole sketch is `on:` a face and holds only points: add the hole positions as points",
    "empty_result": "the feature removed everything: check its direction and position against the body",
    "split_body": "make the pieces touch, or use `op: new` to keep a separate body",
    "face_not_flat": "point the feature at a flat face",
    "face_not_square": "sketch on a base plane or a `plane` feature: the face does not face along X, Y or Z",
    "hole_needs_face": "put the hole sketch `on:` a face; a hole sketch holds only points",
    "hole_sketch_curves": "a hole sketch holds only points: draw the curves in another sketch",
    "not_patternable": "pattern a feature that made or removed material (an extrude, revolve, hole or cut)",
    "outlines_touch": "separate the outlines, or draw one combined outline with lines and arcs",
    "sketch_not_closed": "make the ends meet, with identical coordinates",
    "selector_count": "check the rule still picks the edges or faces you meant, then set `count:` to the number it matched",
    "selector_no_match": "the selector matched nothing: check its direction and position against the body",
    "kernel_failed": "the geometry kernel could not make this: use a smaller size or fewer edges, or fillet before cutting nearby features",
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
    "nothing_near": "use a larger radius or another point",
    "no_match": "use an occurrence or component name from the snapshot (`jig snapshot measure DIR find TEXT`)",
    "unknown_view": "use a view name the error lists",
    "section_empty": "move the section plane so it cuts the part",
    "needs_exact_geometry": "give the part's .brep or .step, not a mesh",
    "joint_no_limits": "give the joint value explicitly, or add limits to the joint in the CAD",
    "unknown_part": "use a part id from the brief",
    "part_too_tall": "lay the part on another face, or use a printer that takes its height",
    "plate_too_small": "use fewer copies or a larger bed, or split the parts over two plates",
    "bench_failed": "read stderr in the error; re-prepare the snapshot (`jig snapshot prepare DIR`) and run it again",
    # physics (docs/modules/physics.md)
    "invalid_input": "give the input as the calculation describes it (`jig physics describe <calc>` gives each input's unit)",
    "missing_input": "give every input the calculation needs (`jig physics describe <calc>` names them)",
    "unknown_input": "use an input name the calculation knows (`jig physics describe <calc>` names them)",
    "unknown_calc": "use a calculation name from `jig physics list`",
    "unknown_material": "use a material that `jig physics describe <calc>` lists for the calculation you ran",
    "unknown_name": "use a name from the list the error gives",
    "unknown_value": "give the value the message asks for",
    "negative_load": "give the load as a positive number",
    "zero_load": "give a load greater than 0",
    "will_not_move": "the motor cannot move this load: use a lower ratio, a stronger motor or a lighter load",
    # Fusion and the test robot
    "copy_by_team": "make the copy in Fusion and name it in jig-team.json (fusion.robot_copy)",
    "not_a_copy": "give the team's original design as the source, not a copy Jig made",
    "mount_removed": "mount the part on something the brief keeps, or stop removing that occurrence",
    "not_placed": "give the part a placement in the brief",
    "no_report": "give the whole output the Fusion script printed; if it stopped early, run the script again",
    "no_self_check": "give the whole output the Fusion script printed; if it stopped early, run the script again",
    "no_local_config": "make jig-local.json from jig-local.example.json",
    "no_parameter_change": "give a parameter change that builds and changes the body",
    "no_parts": "no part matched the filter: check the names given",
    "unknown_set": "use a set name the error lists",
    "duplicate_component_ids": "scan again with the current import script",
    "not_a_fusion_import": "point at a folder made by the Fusion import",
    "previous_not_an_import": "point at an earlier Fusion import folder",
    "up_axis_unclear": "check the design's orientation in Fusion: its top view should look along X, Y or Z",
    "joint_type_not_supported": "use a revolute, slider or rigid joint in the test robot",
    "joint_value_not_supported": "set the joint's value to 0 in the test robot",
    "linked_document_twice": "link each document once",
    "not_realisable": "this test robot cannot be written to Fusion as it is: report it with the error",
    "unknown_fault": "use a fault name from the list in the error (known)",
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
