"""A small fake of the Fusion data API (hub, projects, folders, files, open documents), enough to
run the generated scripts' guards and their open/save/close discipline offline, and a loader that
executes a runtime as Fusion would: the runtime's text plus target.py, guard_runtime.py and save_runtime.py."""

from __future__ import annotations

import sys
import types
from types import SimpleNamespace as NS

from jig.fusion.writer import guard_text, save_text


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
    _n = 0

    def __init__(self, name, parent=None):
        Folder._n += 1
        self.id = f"D{Folder._n}"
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
        self.isComplete = True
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


class Doc:
    """An open document. close(False) is the only close the scripts may use."""

    def __init__(self, app, df, modified=False, self_link=False):
        self.app, self.dataFile, self.isModified, self.isValid = app, df, modified, True
        self.saves = []
        self.upload_ticks = 3  # event-loop turns until a save shows as a new version; None: never
        self.documentReferences = Coll([NS(dataFile=NS(id=df.id if (df and self_link) else "OTHER"))])
        design = NS(rootComponent=NS())
        self.products = NS(itemByProductType=lambda t: design)

    @property
    def name(self):
        return self.dataFile.name if self.dataFile else "Untitled"

    def save(self, description):
        """As Fusion's: returns at once, and the version changes only while Fusion's event loop runs
        (adsk.doEvents), first the number and one turn later isComplete."""
        self.saves.append(description)
        if self.isModified:
            self.dataFile.isComplete = False
            self.app.uploads.append([self.dataFile, self.upload_ticks])
        self.isModified = False
        return True

    def saveAs(self, name, folder, description, tag):
        self.dataFile = File(name, folder, self.app.data.activeProject)
        self.dataFile.latestVersionNumber = 0
        folder.dataFiles.items.append(self.dataFile)
        return self.save(description)

    def close(self, save_changes):
        assert save_changes is False, "scripts never save on close"
        assert self.isValid
        self.isValid = False
        self.app.closed.append((self.name, self.isModified))
        self.app.documents.items.remove(self)
        if self.app.activeDocument is self:
            self.app.activeDocument = self.app.documents.items[-1] if self.app.documents.items else None


class Docs(Coll):
    def __init__(self, app):
        super().__init__()
        self.app = app

    def add(self, _type):
        d = Doc(self.app, None, modified=True)
        self.items.append(d)
        self.app.activeDocument = d
        return d

    def open(self, df, visible=True):
        self.app.opened.append(df.name)
        d = Doc(self.app, df)
        self.items.append(d)
        self.app.activeDocument = d
        return d


class App:
    def __init__(self, data):
        self.data = data
        self.documents = Docs(self)
        self.activeDocument = None
        self.opened, self.closed = [], []
        self.uploads = []

    def do_events(self):
        for u in list(self.uploads):
            if u[1] is None:
                continue
            u[1] -= 1
            if u[1] == 0:
                u[0].latestVersionNumber += 1
            elif u[1] < 0:
                u[0].isComplete = True
                self.uploads.remove(u)


def app(hub="HUB_1", projects=(), active=None, modified=False, self_link=False, also_open=()):
    """active: (project, folder path, document name) or None, opened as the active document.
    also_open: more (project, folder path, name, modified) documents open behind it."""
    data = NS(activeHub=NS(name=hub, dataProjects=Coll(projects)), activeProject=None)
    a = App(data)
    for proj, path, name, mod in also_open:
        a.documents.items.append(Doc(a, find_file(proj, path, name), modified=mod))
    if active is not None:
        proj, path, name = active
        df = find_file(proj, path, name)
        assert df is not None, (path, name)
        a.activeDocument = Doc(a, df, modified=modified, self_link=self_link)
        a.documents.items.append(a.activeDocument)
    return a


def load_runtime(monkeypatch, runtime_path, fusion_app):
    """Execute runtime + target + guard against fake adsk modules; return the globals."""
    adsk = types.ModuleType("adsk")
    adsk.core = types.ModuleType("adsk.core")
    adsk.fusion = types.ModuleType("adsk.fusion")
    adsk.fusion.Design = NS(cast=lambda x: x)
    adsk.core.DocumentTypes = NS(FusionDesignDocumentType=1)
    adsk.core.Application = NS(get=lambda: fusion_app)
    adsk.doEvents = lambda: fusion_app.do_events()
    for k, v in (("adsk", adsk), ("adsk.core", adsk.core), ("adsk.fusion", adsk.fusion)):
        monkeypatch.setitem(sys.modules, k, v)
    g = {"__name__": "fusion_script"}
    text = runtime_path.read_text(encoding="utf-8") + guard_text() + save_text()
    exec(compile(text, str(runtime_path), "exec"), g)  # noqa: S102 - the Fusion runtime, against fakes
    return g
