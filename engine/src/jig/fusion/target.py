# ruff: noqa: UP031
"""Where Jig may write in Fusion: the team's settings, pinned to the sandbox on a developer machine.

Standard library only, and no `from __future__`: the script writers paste this file into every
generated Fusion script, so Python and Fusion apply the same rules (spec 6.6, 6.8, 7).

Two files feed it:

- `jig-team.json` (the plugin's team config, version 1 or 2): `fusion.project`, `fusion.work_folder`,
  `fusion.work_subfolders`, `fusion.robot_copy`, `fusion.robot_originals`, `fusion.never_edit`.
  Paths are folder names joined with "/", below the project root, matched exactly.
- `jig-local.json` (this machine, git-ignored): when it names `fusion.sandbox_project`, every write
  goes to the sandbox instead. The sandbox's top-level folders `fusion.sandbox_folders` are the
  writable folders; `fusion.sandbox_robot_folder` (default "test-robot") holds robot copies, whose
  names must carry the copy mark; the rest take new documents. The team's never-edit list and robot
  originals still apply, and the sandbox hub and project must not be the read-only team names.

A target is a plain dict; paths in it are lists of folder names ([] is the project root).
"""

DEFAULT_SUBFOLDERS = ["parts", "reference", "tests"]
DEFAULT_ROBOT_FOLDER = "test-robot"
COPY_MARK = "Jig copy"


class TargetError(Exception):
    def __init__(self, code, message):
        Exception.__init__(self, message)
        self.code = code


def split_path(text, what="path"):
    """'a/b' -> ['a', 'b']. Refuses empty parts, '.', '..' and a leading project name or slash."""
    if not isinstance(text, str) or not text.strip():
        raise TargetError("bad_team_config", "%s is empty" % what)
    parts = text.strip().split("/")
    for p in parts:
        if not p.strip() or p in (".", ".."):
            raise TargetError("bad_team_config", "%s %r has an empty, '.' or '..' part" % (what, text))
    return parts


def is_under(path, prefix):
    """True when path is prefix or inside it."""
    return list(path[:len(prefix)]) == list(prefix)


def show(path):
    return "/".join(path) if path else "(project root)"


def resolve(team, local):
    """The write target from the parsed team config (or None) and local config (or None)."""
    tf = (team or {}).get("fusion") or {}
    lf = (local or {}).get("fusion") or {}
    protected = []
    for key in ("never_edit", "robot_originals"):
        for p in tf.get(key) or []:
            protected.append(split_path(p, "fusion.%s entry" % key))
    if lf.get("sandbox_project"):
        hub = lf.get("sandbox_hub")
        if not hub:
            raise TargetError("bad_local_config", "jig-local.json names a sandbox project but no sandbox_hub")
        if hub == lf.get("team_hub_read_only") or lf["sandbox_project"] == lf.get("team_project_read_only"):
            raise TargetError("bad_local_config", "the sandbox names in jig-local.json match the read-only team names")
        folders = list(lf.get("sandbox_folders") or [])
        if not folders:
            raise TargetError("bad_local_config", "jig-local.json lists no sandbox_folders")
        robot_folder = lf.get("sandbox_robot_folder") or DEFAULT_ROBOT_FOLDER
        return {
            "mode": "sandbox", "hub": hub, "project": lf["sandbox_project"],
            "project_id": lf.get("sandbox_project_id") or None,
            "read_only_hub": lf.get("team_hub_read_only"), "read_only_project": lf.get("team_project_read_only"),
            "work_folder": [], "subfolders": [f for f in folders if f != robot_folder],
            "writable_top": folders, "robot_folder": [robot_folder] if robot_folder in folders else None,
            "robot_copy": None, "copy_mark": COPY_MARK, "protected": protected,
        }
    if not tf:
        raise TargetError("no_team_config", "no jig-team.json with a fusion section, and no sandbox in jig-local.json")
    if not tf.get("project"):
        raise TargetError("bad_team_config", "jig-team.json has no fusion.project")
    work = split_path(tf.get("work_folder"), "fusion.work_folder")
    for p in protected:
        if is_under(work, p) or is_under(p, work):
            raise TargetError("bad_team_config", "the work folder %s overlaps the protected path %s"
                              % (show(work), show(p)))
    subs = tf.get("work_subfolders") or DEFAULT_SUBFOLDERS
    for s in subs:
        if "/" in s:
            raise TargetError("bad_team_config", "work subfolder %r must be one folder name" % s)
    copy = None
    if tf.get("robot_copy"):
        copy = split_path(tf["robot_copy"], "fusion.robot_copy")
        if len(copy) < 2 or not is_under(copy[:-1], work):
            raise TargetError("bad_team_config", "the robot copy %s is not inside the work folder %s"
                              % (show(copy), show(work)))
        for p in protected:
            if is_under(copy, p):
                raise TargetError("bad_team_config", "the robot copy %s is on the never-edit list (%s)"
                                  % (show(copy), show(p)))
    return {
        "mode": "team", "hub": None, "project": tf["project"], "project_id": None,
        "read_only_hub": None, "read_only_project": None,
        "work_folder": work, "subfolders": list(subs), "writable_top": None, "robot_folder": None,
        "robot_copy": copy, "copy_mark": None, "protected": protected,
    }


def default_subfolder(target):
    if target["mode"] == "sandbox":
        return "export-checks" if "export-checks" in target["subfolders"] else target["subfolders"][0]
    return target["subfolders"][0]


def new_doc_folder(target, sub):
    """The folder path new documents go in: <work folder>/<sub>, sub one of the allowed subfolders."""
    if sub not in target["subfolders"]:
        raise TargetError("bad_folder", "folder %r is not one of the work subfolders (%s)"
                          % (sub, ", ".join(target["subfolders"])))
    path = list(target["work_folder"]) + [sub]
    check_folder(target, path)
    return path


def check_folder(target, path):
    """Refuse a folder outside the work folder (sandbox: outside its folders) or on the never-edit list."""
    if target["mode"] == "sandbox":
        if not path or path[0] not in target["writable_top"]:
            raise TargetError("outside_work_folder", "%s is not a sandbox folder in jig-local.json" % show(path))
    elif not is_under(path, target["work_folder"]):
        raise TargetError("outside_work_folder", "%s is outside the work folder %s"
                          % (show(path), show(target["work_folder"])))
    for p in target["protected"]:
        if is_under(path, p):
            raise TargetError("never_edit", "%s is on the never-edit list (%s)" % (show(path), show(p)))


def check_document(target, folder, name):
    """Refuse a document outside the work folder or on the never-edit list (a protected path may
    name the document itself)."""
    check_folder(target, folder)
    full = list(folder) + [name]
    for p in target["protected"]:
        if is_under(full, p):
            raise TargetError("never_edit", "%s is on the never-edit list (%s)" % (show(full), show(p)))


def robot_copy(target, copy_name=None):
    """(folder, name) of the robot copy. Sandbox: copy_name in the robot folder, carrying the copy
    mark. Team: the copy named in jig-team.json (copy_name, when given, must be that name)."""
    if target["mode"] == "sandbox":
        if target["robot_folder"] is None:
            raise TargetError("bad_local_config", "the sandbox robot folder is not one of the sandbox folders")
        if not copy_name:
            raise TargetError("no_robot_copy", "name the robot copy (its name must contain %r)" % target["copy_mark"])
        if target["copy_mark"] not in copy_name:
            raise TargetError("not_a_copy", "%r is not a named robot copy: its name must contain %r"
                              % (copy_name, target["copy_mark"]))
        folder = list(target["robot_folder"])
    else:
        if target["robot_copy"] is None:
            raise TargetError("no_robot_copy", "jig-team.json names no fusion.robot_copy; the team makes the copy "
                              "in Fusion and records it there")
        folder, name = list(target["robot_copy"][:-1]), target["robot_copy"][-1]
        if copy_name and copy_name != name:
            raise TargetError("not_a_copy", "%r is not the robot copy named in jig-team.json (%r)" % (copy_name, name))
        copy_name = name
    check_document(target, folder, copy_name)
    return folder, copy_name
