"""Snapshot folder layout and JSON read/write (standard library + pydantic only)."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ValidationError

from jig.core import JigError
from jig.snapshot.models import (
    FORMAT_NAME,
    FORMAT_VERSION,
    Manifest,
    Motion,
    Notes,
    Structure,
    Team,
)

MANIFEST = "manifest.json"
STRUCTURE = "structure.json"
MOTION = "motion.json"
NOTES = "notes.json"
TEAM = "team.json"
NOTES_DIR = "notes"
PARTS_DIR = "parts"
CACHE_DIR = "cache"
MESH_DIR = "meshes"
MESH_VERTICES = "meshes/vertices.npy"
MESH_TRIANGLES = "meshes/triangles.npy"


def write_json(path: Path, model: BaseModel) -> None:
    """Pretty, sorted-key-free JSON (field order follows the model), newline at end."""
    data = model.model_dump(mode="json", exclude_none=False)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _read(path: Path, cls: type[BaseModel]) -> BaseModel:
    if not path.is_file():
        raise JigError("snapshot_file_missing", f"{path.name} is missing from the snapshot", path=str(path),
                       fix="re-export or re-prepare the snapshot (`jig snapshot prepare <dir>`); a file it needs is missing")
    try:
        return cls.model_validate_json(path.read_bytes())
    except ValidationError as err:
        unknown = [".".join(str(x) for x in e["loc"]) for e in err.errors() if e["type"] == "extra_forbidden"]
        if unknown and path.name != TEAM:  # team.json is written by hand: there it is more likely a slip
            field = unknown[0].rsplit(".", 1)[-1]
            raise JigError(
                "snapshot_newer",
                f"{path.name} has a field this version of Jig does not know ({field}): the snapshot was prepared by a newer Jig",
                path=str(path),
                where=unknown[0],
                fields=sorted({u.rsplit(".", 1)[-1] for u in unknown}),
                fix="update Jig, or import the robot again with this version (`jig snapshot prepare` with this version cannot read it either)",
            ) from None
        first = err.errors()[0]
        raise JigError(
            "snapshot_invalid",
            f"{path.name} does not match the snapshot format: {first['msg']}",
            path=str(path),
            where=".".join(str(x) for x in first["loc"]),
            error_count=err.error_count(),
            fix=f"correct {path.name} at `where` (FORMAT.md describes every field), or re-export the snapshot",
        ) from None


def read_manifest(root: Path) -> Manifest:
    root = Path(root)
    if not root.is_dir():
        raise JigError("snapshot_not_found", "snapshot folder does not exist", path=str(root),
                       fix="check the path; a snapshot folder holds manifest.json (import one from Fusion, or make the test robot with `jig testrobot make`)")
    path = root / MANIFEST
    if not path.is_file():
        inside = sorted(p.name for p in root.iterdir())[:8]
        hint = ""
        if (root / "snapshot" / MANIFEST).is_file():
            hint = f" The snapshot is in {root / 'snapshot'}."
        elif (root / "fusion").is_dir():
            hint = " This looks like a raw Fusion import: run `jig snapshot prepare` on it."
        raise JigError("not_a_snapshot", f"{root} is not a Jig robot snapshot: it has no manifest.json.{hint}", path=str(root), holds=inside,
                       fix="point at the snapshot folder itself, the one holding manifest.json, structure.json and motion.json"
                       + (f" ({root / 'snapshot'})" if (root / "snapshot" / MANIFEST).is_file() else ""))
    try:
        head = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise JigError("snapshot_invalid", f"manifest.json is not JSON: {err.msg}", path=str(path),
                       fix="re-export the snapshot; manifest.json is damaged") from None
    if head.get("format") != FORMAT_NAME:
        raise JigError("not_a_snapshot", "manifest.json is not a Jig robot snapshot", path=str(path), found=head.get("format"),
                       fix="point at a folder written by a Jig import or `jig testrobot make`")
    major = str(head.get("format_version", "")).split(".")[0]
    if major != FORMAT_VERSION.split(".")[0]:
        raise JigError(
            "snapshot_version_unsupported",
            "snapshot format version is not supported by this engine",
            found=head.get("format_version"),
            supported=FORMAT_VERSION,
            fix="re-import the robot with this engine, or use an engine that reads that version",
        )
    return _read(path, Manifest)  # type: ignore[return-value]


def read_structure(root: Path) -> Structure:
    return _read(Path(root) / STRUCTURE, Structure)  # type: ignore[return-value]


def read_motion(root: Path) -> Motion:
    return _read(Path(root) / MOTION, Motion)  # type: ignore[return-value]


def read_notes(root: Path) -> Notes:
    path = Path(root) / NOTES
    if not path.is_file():
        return Notes()
    return _read(path, Notes)  # type: ignore[return-value]


def read_team(root: Path) -> Team:
    """team.json (format 1.1): what the team says about the robot. Missing: nothing said."""
    path = Path(root) / TEAM
    if not path.is_file():
        return Team()
    return _read(path, Team)  # type: ignore[return-value]


def folder_sizes(root: Path) -> dict[str, int]:
    """Bytes on disk by top-level entry (json files summed as 'json')."""
    root = Path(root)
    out: dict[str, int] = {"json": 0}
    for p in sorted(root.iterdir()):
        if p.is_file():
            if p.suffix == ".json":
                out["json"] += p.stat().st_size
            else:
                out[p.name] = p.stat().st_size
        elif p.is_dir():
            out[p.name] = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    out["total"] = sum(v for k, v in out.items())
    return out


def save_npy(path, array) -> None:
    """Write an .npy file under a temporary name, then put it in place. A file another process
    (or a snapshot still loaded here) has memory-mapped cannot be replaced on Windows: that is a
    JigError with a fix, never a bare OSError."""
    import os

    import numpy as np

    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as fh:
        np.save(fh, array, allow_pickle=False)
    try:
        os.replace(tmp, path)
    except OSError as err:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise JigError("snapshot_in_use", f"cannot replace {path.name}: another program has it open ({err.strerror or err})",
                       path=str(path),
                       fix="close the viewer or other Jig process using this snapshot (an MCP server that has it loaded: "
                           "restart it, or run this through that server), then run it again") from err
