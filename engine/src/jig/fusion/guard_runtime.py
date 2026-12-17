# ruff: noqa
"""Runs inside Autodesk Fusion, pasted after target.py into every Jig write script.

Reads jig-team.json and jig-local.json at run time (their paths are in the plan; their names never
are, so a script never carries the team's folder names), resolves the target with target.py, and
asserts hub, project, folder and document before anything is written.

Documents: a write script never leaves a modified document open. Fusion's autosave writes a
recovery file for one, and the recovery dialog that follows blocks every MCP call. So a script
refuses to start while any open document has unsaved changes (no_modified_open), opens the
document it needs itself (open_doc), and closes what it made or opened at the end (close_doc):
saved, or on any error without saving.
"""
import json as _json


def load_target(plan):
    team = local = None
    if plan.get('team_config'):
        team = _json.load(open(plan['team_config'], 'r', encoding='utf-8'))
    if plan.get('local_config'):
        local = _json.load(open(plan['local_config'], 'r', encoding='utf-8'))
    try:
        return resolve(team, local)
    except TargetError as e:
        raise refuse(e)


def refuse(e):
    return Exception('Refusing to run: %s' % e)


def target_project(app, target):
    """The target project in the active hub, made active. Asserts the hub (sandbox: by name) and
    that neither is a read-only team name."""
    hub = app.data.activeHub
    if hub is None:
        raise refuse('no active hub')
    if target['hub'] is not None and hub.name != target['hub']:
        raise refuse('the active hub is not the sandbox hub named in jig-local.json')
    if target['read_only_hub'] and hub.name == target['read_only_hub']:
        raise refuse('the active hub is the read-only team hub')
    proj = None
    for i in range(hub.dataProjects.count):
        p = hub.dataProjects.item(i)
        if p.name == target['project'] and (not target['project_id'] or p.id == target['project_id']):
            proj = p
    if proj is None:
        raise refuse('the %s project is not in the active hub' % ('sandbox' if target['mode'] == 'sandbox' else "team's"))
    if target['read_only_project'] and proj.name == target['read_only_project']:
        raise refuse('the project is the read-only team project')
    if app.data.activeProject is None or app.data.activeProject.id != proj.id:
        app.data.activeProject = proj
    if app.data.activeProject.id != proj.id:
        raise refuse('could not make the target project active')
    return proj


def folder_at(proj, path):
    f = proj.rootFolder
    for name in path:
        f = f.dataFolders.itemByName(name)
        if f is None:
            raise refuse('folder %s does not exist in the project; create it in Fusion first' % show(path))
    return f


def path_of(folder):
    """Folder names from the project root down to this folder."""
    out = []
    f = folder
    while f is not None and not f.isRoot:
        out.append(f.name)
        f = f.parentFolder
    return list(reversed(out))


def new_doc_target(app, plan):
    """(project, folder) for a script that saves NEW documents in <work folder>/<plan folder>."""
    t = load_target(plan)
    proj = target_project(app, t)
    try:
        path = new_doc_folder(t, plan['folder'])
    except TargetError as e:
        raise refuse(e)
    return proj, folder_at(proj, path)


def no_modified_open(app):
    """Refuse to start while any open document has unsaved changes."""
    bad = [d.name for d in app.documents if d.isModified]
    if bad:
        raise refuse('open documents with unsaved changes %r; close them first (without saving, if they are '
                     'Jig documents a failed script left behind)' % bad)


def close_doc(doc, saved=False):
    """Close a document this script made or opened, never saving it here. saved=True: it must
    already be saved (no unsaved changes), else it is closed anyway and the script fails."""
    if doc is None or not doc.isValid:
        return
    dirty = doc.isModified
    doc.close(False)
    if saved and dirty:
        raise Exception('the document had unsaved changes at the end; closed without saving them')


def open_doc(app, proj, folder_path, name, target):
    """`name` in `folder_path`, allowed by the target: the active document if it is that one, else
    opened here. Returns (doc, df, opened_here); then asserted like active_doc."""
    try:
        check_document(target, folder_path, name)
    except TargetError as e:
        raise refuse(e)
    folder = folder_at(proj, folder_path)
    hits = [folder.dataFiles.item(i) for i in range(folder.dataFiles.count) if folder.dataFiles.item(i).name == name]
    if len(hits) != 1:
        raise refuse('%r: %d found in %s' % (name, len(hits), show(folder_path)))
    doc = app.activeDocument
    df = doc.dataFile if doc is not None else None
    opened = False
    if df is None or df.id != hits[0].id:
        doc = app.documents.open(hits[0], True)
        opened = True
    try:
        doc, df = active_doc(app, proj, folder_path, name, target)
    except BaseException:
        if opened:
            close_doc(doc)
        raise
    return doc, df, opened


def active_doc(app, proj, folder_path, name, target):
    """The active document, asserted to be `name` in `folder_path` of the project, unmodified,
    and allowed by the target (inside the work folder, not on the never-edit list)."""
    try:
        check_document(target, folder_path, name)
    except TargetError as e:
        raise refuse(e)
    doc = app.activeDocument
    df = doc.dataFile if doc is not None else None
    if df is None or df.parentProject.id != proj.id or df.name != name or path_of(df.parentFolder) != list(folder_path):
        raise refuse('the active document is not %r in %s' % (name, show(folder_path)))
    try:
        check_document(target, path_of(df.parentFolder), df.name)
    except TargetError as e:
        raise refuse(e)
    if doc.isModified:
        raise refuse('the active document has unsaved changes; close it without saving and reopen it')
    return doc, df
