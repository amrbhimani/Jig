"""Finding `jig-team.json` and `jig-local.json` and resolving the Fusion write target (see target.py).

`load(team_config=None, local_config=None, *starts)` returns a `Target`: the resolved dict plus the
two file paths the generated script reads again inside Fusion. Either file may be absent; a local
file with a sandbox pins every write to the sandbox, whatever the team file says.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from jig.core import JigError
from jig.fusion import target as tg

TEAM_FILE = "jig-team.json"
LOCAL_FILE = "jig-local.json"


def find_file(name: str, *starts: Path) -> Path | None:
    for start in starts:
        for d in [start.resolve(), *start.resolve().parents]:
            p = d / name
            if p.is_file():
                return p
    return None


def _read(p: Path, what: str) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise JigError(f"bad_{what}_config", f"{p.name} could not be read: {e}", path=str(p)) from None


@dataclass
class Target:
    data: dict
    team_config: Path | None
    local_config: Path | None

    @property
    def mode(self) -> str:
        return self.data["mode"]

    def plan_fields(self) -> dict:
        """What a script plan carries: the config paths only (names are read again in Fusion)."""
        return {"team_config": str(self.team_config) if self.team_config else None,
                "local_config": str(self.local_config) if self.local_config else None}

    def folder(self, sub: str | None) -> str:
        """A work subfolder for new documents (default: export-checks in the sandbox, else the first)."""
        sub = sub or tg.default_subfolder(self.data)
        call(tg.new_doc_folder, self.data, sub)
        return sub

    def source(self) -> dict:
        """Which file decided the write target, and why: a jig-local.json that names a sandbox pins
        every write there; otherwise jig-team.json's work folder."""
        if self.mode == "sandbox":
            return {"decided_by": str(self.local_config), "why": "jig-local.json names a sandbox project, so every "
                    "write goes to the sandbox", "team_config": str(self.team_config) if self.team_config else None}
        why = "jig-team.json's work folder" + (" (jig-local.json names no sandbox)" if self.local_config else "")
        return {"decided_by": str(self.team_config), "why": why,
                "local_config": str(self.local_config) if self.local_config else None}

    def robot_copy(self, copy_name: str | None) -> tuple[list[str], str]:
        return call(tg.robot_copy, self.data, copy_name)


def call(fn, *args):
    try:
        return fn(*args)
    except tg.TargetError as e:
        fix = {
            "no_team_config": "write jig-team.json (the ftc-cad skill's team setup) or, on a developer machine, "
                              "a jig-local.json that names the sandbox",
            "not_a_copy": f"give the robot copy a name containing {tg.COPY_MARK!r}",
            "never_edit": "Jig writes only new documents in the work folder and the robot copy",
            "outside_work_folder": "use a work subfolder from jig-team.json",
        }.get(e.code)
        raise JigError(e.code, str(e), **({"fix": fix} if fix else {})) from None


def load(team_config=None, local_config=None, *starts: Path) -> Target:
    starts = starts or (Path.cwd(),)
    tp = Path(team_config).resolve() if team_config else find_file(TEAM_FILE, *starts)
    lp = Path(local_config).resolve() if local_config else find_file(LOCAL_FILE, *starts)
    if team_config and not tp.is_file():
        raise JigError("file_not_found", f"no team config at {str(tp)!r}", path=str(tp))
    if local_config and not lp.is_file():
        raise JigError("file_not_found", f"no local config at {str(lp)!r}", path=str(lp))
    team = _read(tp, "team") if tp else None
    local = _read(lp, "local") if lp else None
    data = call(tg.resolve, team, local)
    return Target(data, tp, lp)
