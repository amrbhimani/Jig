# ruff: noqa
"""Runs inside Autodesk Fusion, read-only. Lists the documents of the team's project so a person can
pick which robot to import; it opens nothing. `jig fusion-candidates-script` appends a PLAN and a
run() entry point to this file's text.

Hub and project names come from the config files at run time, never from this file. On a
developer machine (a git-ignored jig-local.json): the run starts on the sandbox hub, switches to the
team hub only to read the project's folder tree, and switches back in a `finally` (the switch back is
asserted). On a team machine (jig-team.json only): it reads the project jig-team.json names on the
active hub and switches nothing. It writes <out> (JSON) and prints only counts: JIG_CANDIDATES {json}.
Run it again until it says complete.
"""
import adsk.core, json, os, time


def iso(epoch):
    if not isinstance(epoch, (int, float)) or epoch <= 0:
        return None
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(epoch))


def find_hub(data, name):
    for i in range(data.dataHubs.count):
        h = data.dataHubs.item(i)
        if h.name == name:
            return h
    raise Exception('hub named in the local config not found')


def run_listing(plan):
    t0 = time.time()
    app = adsk.core.Application.get()
    data = app.data
    home = data.activeHub
    if plan.get('local_config'):  # developer machine: from the sandbox hub to the team hub and back
        cfg = json.load(open(plan['local_config'], 'r', encoding='utf-8'))['fusion']
        sandbox_hub, project_name = cfg['sandbox_hub'], cfg['team_project_read_only']
        if home is None or home.name != sandbox_hub:
            raise Exception('Refusing to run: start on the sandbox hub')
        team = find_hub(data, cfg['team_hub_read_only'])
    else:  # team machine: the project jig-team.json names, on the hub already active
        cfg = json.load(open(plan['team_config'], 'r', encoding='utf-8'))['fusion']
        sandbox_hub, project_name = None, cfg['project']
        if home is None:
            raise Exception('Refusing to run: no active hub')
        team = home
    # Resumable: the out file keeps the files listed so far and the folders still to read (path, the
    # index of the next file in it, whether its sub-folders are queued already). Run again until 'complete' is true.
    prev = json.load(open(plan['out'], encoding='utf-8')) if os.path.isfile(plan['out']) else None
    if prev is not None and not prev.get('complete'):
        files, pending = prev['all_documents'], prev['pending']
    else:
        files, pending = [], [['', 0, False]]
    budget = plan.get('budget_s', 30.0)
    timing = {}
    cache = {}  # folder path -> DataFolder, for this run
    try:
        if team is not home:
            data.activeHub = team
        proj = None
        for i in range(team.dataProjects.count):
            p = team.dataProjects.item(i)
            if p.name == project_name:
                proj = p
        if proj is None:
            raise Exception('team project named in the config not found')
        while pending and time.time() - t0 < budget:
            path, start, queued = pending[0]
            folder = cache.get(path)
            if folder is None:
                folder = proj.rootFolder
                for part in [x for x in path.split('/') if x]:
                    folder = folder.dataFolders.itemByName(part)
                    if folder is None:
                        raise Exception('a folder disappeared during the listing')
            # Each read of folder.dataFiles / dataFolders asks the server again (about 2 s), so read
            # each collection once.
            subs = folder.dataFolders
            dfs = folder.dataFiles
            if not queued:
                for i in range(subs.count):
                    sub = subs.item(i)
                    sp = (path + '/' if path else '') + sub.name
                    cache[sp] = sub
                    pending.append([sp, 0, False])
            n = dfs.count
            i = start
            while i < n and time.time() - t0 < budget:
                ta = time.time()
                f = dfs.item(i)
                rec = {'folder': path}
                for key, get in (('name', lambda: f.name), ('version', lambda: f.versionNumber),
                                 ('latest_version', lambda: f.latestVersionNumber),
                                 ('saved_at', lambda: iso(getattr(f, 'dateModified', None))),
                                 ('extension', lambda: f.fileExtension), ('assembly', lambda: bool(f.hasChildReferences)),
                                 ('fusion_id', lambda: f.id)):
                    tb = time.time()
                    rec[key] = get()
                    timing[key] = timing.get(key, 0.0) + time.time() - tb
                timing['item'] = timing.get('item', 0.0) + (time.time() - ta)
                files.append(rec)
                i += 1
            if i >= n:
                pending.pop(0)
            else:
                pending[0] = [path, i, True]  # sub-folders already queued
    finally:
        if team is not home:
            data.activeHub = home
    if sandbox_hub is not None and (data.activeHub is None or data.activeHub.name != sandbox_hub):
        raise Exception('the active hub is not the sandbox hub after the listing; switch back by hand')
    truncated = bool(pending)
    designs = [f for f in files if f['extension'] == 'f3d']
    candidates = sorted([f for f in designs if f['assembly']], key=lambda f: f['saved_at'] or '', reverse=True)
    out = {'listed_at': iso(time.time()), 'complete': not truncated, 'note': 'listing only: no document was opened',
           'candidates': candidates, 'all_documents': files, 'pending': pending}
    with open(plan['out'], 'w', encoding='utf-8') as fh:
        json.dump(out, fh, indent=1)
    summary = {'ok': True, 'documents': len(files), 'designs': len(designs), 'candidates': len(candidates),
               'complete': not truncated, 'folders_left': len(pending), 'back_on_sandbox_hub': sandbox_hub is not None, 'time_s': time.time() - t0,
               'property_time_s': dict((k, round(v, 2)) for k, v in timing.items())}
    print('JIG_CANDIDATES ' + json.dumps(summary, separators=(',', ':')))
