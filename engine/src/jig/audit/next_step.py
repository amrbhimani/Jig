"""What to do next, for every error `jig audit`, `jig brief` and `jig check` can end with.

Errors raised in jig.audit and jig.pipeline carry their own `fix`. Errors from the modules these
commands call (the snapshot loader, the overlay, kinematics, part files) are given one here, by
code, when they reach the command line without one. The table is the list of what can reach it;
tests/pipeline/test_errors.py provokes each path and fails on an error with no fix."""

from __future__ import annotations

import functools

from jig.core import JigError

NEXT: dict[str, str] = {
    # snapshot folder
    "snapshot_not_found": "check the path; a snapshot folder holds manifest.json (export one from the CAD, or make the test robot with `jig testrobot make`)",
    "not_a_snapshot": "point at the snapshot folder itself, the one holding manifest.json",
    "snapshot_newer": "update Jig: the snapshot was prepared by a newer version; or import the robot again with this one",
    "snapshot_invalid": "re-export the snapshot from the CAD; the file named in path does not match the snapshot format",
    "snapshot_version_unsupported": "re-export the snapshot with this engine's version, or update the engine",
    "snapshot_file_missing": "re-export or re-prepare the snapshot (`jig snapshot prepare`); a file it lists is missing",
    "snapshot_not_prepared": "run `jig snapshot prepare <snapshot-dir>` first",
    "no_geometry": "re-export that component with its geometry, or give the new part a solid",
    "unknown_component": "use a component id from the snapshot's components.json",
    "unknown_occurrence": "use an occurrence id from the snapshot (`jig snapshot measure <snapshot-dir> find <name>` gives the ids of the parts named so); ids look like 'Parent:1+Child:1'",
    # poses and joints
    "unknown_joint": "use a joint name from the snapshot; the error lists them",
    "unknown_dof": "use one of the joint's dof names the error lists",
    "joint_needs_named_values": "give the value as joint.dof=value for each degree of freedom",
    "joint_value_out_of_limits": "give a value inside the joint's limits, or fix the limits in the CAD if they are wrong",
    "closed_loop": "move the loop's driving joint instead, or leave this joint at its saved value",
    "joint_unknown_occurrence": "re-export the snapshot: a joint names an occurrence that is not in it",
    "rigid_group_unknown_occurrence": "re-export the snapshot: a rigid group names an occurrence that is not in it",
    # new parts placed on the robot
    "duplicate_new_part": "give each new part its own id, different from the snapshot's components",
    "bad_placement": "make the part's placement matrix a rotation and a translation only (no scale or shear)",
    # files
    "file_not_found": "check the path",
    "bad_file_type": "give a .yaml part file, or a .brep or .step file",
    "brep_read_failed": "rebuild the part (`jig build`) or re-export the file",
    "step_read_failed": "re-export the STEP file from the CAD",
    "unknown_geometry_file": "give a .step, .stp, .brep or .bbrep file",
}


def fix_for(err: JigError) -> str | None:
    return err.data.get("fix") or NEXT.get(err.code)


def with_next_step(func):
    """Give a JigError that leaves the command without a `fix` the one from the table."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except JigError as err:
            if not err.data.get("fix") and err.code in NEXT:
                err.data["fix"] = NEXT[err.code]
            raise

    return wrapper
