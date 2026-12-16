"""A small fake of the Fusion data API (hub, projects, folders, files, the active document), enough
to run the generated scripts' guards offline, and a loader that executes a runtime as Fusion would:
the runtime's text plus target.py and guard_runtime.py."""

from __future__ import annotations

import sys
import types
from types import SimpleNamespace as NS

from jig.fusion.writer import guard_text


class Coll:
    def __init__(self, items=()):
        self.items = list(items)

    @property
    def count(self):
        return len(self.items)

    def item(self, i):
        return self.items[i]

    def itemByName(self, n):
        return next((x for x in self.items if x.name == n), None)

    def __iter__(self):
        return iter(self.items)


class Folder:
    def __init__(self, name, parent=None):
        self.name, self.parentFolder = name, parent
        self.isRoot = parent is None
        self.dataFolders, self.dataFiles = Coll(), Coll()


class File:
    _n = 0

    def __init__(self, name, folder, project):
        File._n += 1
        self.name, self.parentFolder, self.parentProject = name, folder, project
        self.id = f"F{File._n}"
        self.latestVersionNumber = 1
        self.hasChildReferences = False
        self.childReferences = Coll()

    def copy(self, folder):
        f = File(self.name + " (copy)", folder, self.parentProject)
        folder.dataFiles.items.append(f)
        return f


def project(name="PROJECT_2", pid="ID_3", tree=None):
    """tree: {'a/b': ['doc', ...]} (folders made as needed)."""
    root = Folder("root")
    proj = NS(name=name, id=pid, rootFolder=root)
    for path, files in (tree or {}).items():
        f = root
        for part in path.split("/"):
            nxt = f.dataFolders.itemByName(part)
            if nxt is None:
                nxt = Folder(part, f)
                f.dataFolders.items.append(nxt)
            f = nxt
        for n in files:
            f.dataFiles.items.append(File(n, f, proj))
    return proj


def find_file(proj, path, name):
    f = proj.rootFolder
    for part in path.split("/"):
        f = f.dataFolders.itemByName(part)
    return f.dataFiles.itemByName(name)


def app(hub="HUB_1", projects=(), active=None, modified=False, self_link=False):
    """active: (project, folder path, document name) or None."""
    data = NS(activeHub=NS(name=hub, dataProjects=Coll(projects)), activeProject=None)
    doc = None
    if active is not None:
        proj, path, name = active
        df = find_file(proj, path, name)
        assert df is not None, (path, name)
        design = NS(rootComponent=NS())
        doc = NS(dataFile=df, isModified=modified,
                 documentReferences=Coll([NS(dataFile=NS(id=df.id if self_link else "OTHER"))]),
                 products=NS(itemByProductType=lambda t: design))
    return NS(data=data, activeDocument=doc)


def load_runtime(monkeypatch, runtime_path, fusion_app):
    """Execute runtime + target + guard against fake adsk modules; return the globals."""
    adsk = types.ModuleType("adsk")
    adsk.core = types.ModuleType("adsk.core")
    adsk.fusion = types.ModuleType("adsk.fusion")
    adsk.fusion.Design = NS(cast=lambda x: x)
    adsk.core.Application = NS(get=lambda: fusion_app)
    for k, v in (("adsk", adsk), ("adsk.core", adsk.core), ("adsk.fusion", adsk.fusion)):
        monkeypatch.setitem(sys.modules, k, v)
    g = {"__name__": "fusion_script"}
    text = runtime_path.read_text(encoding="utf-8") + guard_text()
    exec(compile(text, str(runtime_path), "exec"), g)  # noqa: S102 - the Fusion runtime, against fakes
    return g
