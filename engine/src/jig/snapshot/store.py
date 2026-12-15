"""Snapshot folder layout and JSON read/write (standard library + pydantic only)."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ValidationError

from jig.core import JigError
from jig.snapshot.models import FORMAT_NAME, FORMAT_VERSION, Manifest, Motion, Notes, Structure

MANIFEST = "manifest.json"
STRUCTURE = "structure.json"
MOTION = "motion.json"
NOTES = "notes.json"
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
        raise JigError("snapshot_file_missing", f"{path.name} is missing from the snapshot", path=str(path))
    try:
        return cls.model_validate_json(path.read_bytes())
    except ValidationError as err:
        first = err.errors()[0]
        raise JigError(
            "snapshot_invalid",
            f"{path.name} does not match the snapshot format: {first['msg']}",
            path=str(path),
            where=".".join(str(x) for x in first["loc"]),
            error_count=err.error_count(),
        ) from None


def read_manifest(root: Path) -> Manifest:
    root = Path(root)
    if not root.is_dir():
        raise JigError("snapshot_not_found", "snapshot folder does not exist", path=str(root))
    path = root / MANIFEST
    if path.is_file():
        try:
            head = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as err:
            raise JigError("snapshot_invalid", f"manifest.json is not JSON: {err.msg}", path=str(path)) from None
        if head.get("format") != FORMAT_NAME:
            raise JigError("not_a_snapshot", "manifest.json is not a Jig robot snapshot", path=str(path))
        major = str(head.get("format_version", "")).split(".")[0]
        if major != FORMAT_VERSION.split(".")[0]:
            raise JigError(
                "snapshot_version_unsupported",
                "snapshot format version is not supported by this engine",
                found=head.get("format_version"),
                supported=FORMAT_VERSION,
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
