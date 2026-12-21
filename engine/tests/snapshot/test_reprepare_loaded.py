"""A snapshot loaded in this process does not block rewriting its folder (Windows cannot replace a
memory-mapped file): prepare closes every loaded copy first, writes each mesh file under a
temporary name and replaces it, and a replace that is refused is a JigError with a fix."""

from __future__ import annotations

import gc
import shutil

import numpy as np
import pytest

from jig.core import JigError


def _maps_into(root) -> list[str]:
    """Live memory maps of files in this folder (what would block a rewrite on Windows)."""
    gc.collect()
    root = str(root.resolve())
    out = []
    for o in gc.get_objects():
        try:
            if isinstance(o, np.memmap) and o.filename and str(o.filename).startswith(root):
                out.append(str(o.filename))
        except ReferenceError:
            continue
    return out


@pytest.fixture
def folder(clean_dir, tmp_path):
    root = tmp_path / "snapshot"
    shutil.copytree(clean_dir / "snapshot", root)
    return root


def test_reprepare_while_a_loaded_snapshot_is_kept_alive(folder):
    from jig.render import lod
    from jig.snapshot.loader import load
    from jig.snapshot.prepare import prepare

    old = load(folder)
    cid = next(c for c, comp in old.components.items() if comp.geometry is not None and comp.geometry.mesh is not None)
    v, _t = old.local_mesh(cid)  # a caller keeps a mesh: it must not keep the file mapped
    pm = lod.for_snapshot(old)
    assert pm.available and pm.mesh(cid, 0) is not None  # picture meshes mapped too
    assert _maps_into(folder)

    prepare(folder)  # on Windows this raised OSError [Errno 22] on meshes/vertices.npy

    assert old.closed
    with pytest.raises(JigError) as e:
        old.local_mesh(cid)
    assert e.value.code == "snapshot_closed"
    assert len(v) > 0  # the copy the caller kept is still good
    new = load(folder)
    assert np.array_equal(new.local_mesh(cid)[0], v)
    assert lod.for_snapshot(new).mesh(cid, 0) is not None
    assert not list((folder / "meshes").glob("*.tmp"))

    lod.write(folder)  # the picture meshes alone, with the new snapshot and its picture meshes open
    assert new.closed  # lod.write released it before replacing the files
    from jig.snapshot.loader import release

    release(folder)  # whatever lod.write loaded (or a server cached) lets go too
    assert _maps_into(folder) == []


def test_the_mcp_server_drops_its_cached_copy_before_prepare(folder):
    from jig.mcp.engine import Engine
    from jig.snapshot import loader

    eng = Engine()
    eng._install()
    try:
        first = loader.load(folder)
        assert loader.load(folder) is first  # cached
        from jig.snapshot.prepare import prepare

        prepare(folder)
        assert first.closed and all(s is not first for s in eng.snapshots.values())
        second = loader.load(folder)
        assert second is not first and not second.closed
    finally:
        loader.load = loader.load.__wrapped__
        loader._RELEASE_HOOKS.clear()


def test_a_refused_replace_is_a_jig_error_with_a_fix(folder, monkeypatch):
    import os

    from jig.snapshot import store

    def refuse(src, dst):
        raise PermissionError(13, "The process cannot access the file because it is being used by another process")

    monkeypatch.setattr(os, "replace", refuse)
    with pytest.raises(JigError) as e:
        store.save_npy(folder / "meshes" / "vertices.npy", np.zeros((3, 3), np.float32))
    assert e.value.code == "snapshot_in_use" and "close the viewer" in e.value.data["fix"]
    assert not list((folder / "meshes").glob("*.tmp"))
