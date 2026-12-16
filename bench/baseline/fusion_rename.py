# Renames finished baseline documents in the sandbox `parts` folder so the next run can reuse the
# names the case asks for. Args: runs/rename-args.json {"from": [...], "suffix": " - fusion r1"}.
# Write script (renames only): asserts the sandbox hub and project; touches only closed files in `parts`.
import adsk.core, json, os

# The loader must pass __file__ (this file's absolute path) in the exec globals.
HERE = os.path.dirname(os.path.abspath(__file__))


def local_config():
    d = HERE
    while True:
        p = os.path.join(d, 'jig-local.json')
        if os.path.isfile(p):
            return p
        if os.path.dirname(d) == d:
            raise Exception('jig-local.json not found above ' + HERE)
        d = os.path.dirname(d)


def run(_context: str):
    app = adsk.core.Application.get()
    cfg = json.load(open(local_config()))['fusion']
    args = json.load(open(os.path.join(HERE, 'runs', 'rename-args.json')))
    hub = app.data.activeHub
    if hub.name != cfg['sandbox_hub']:
        raise Exception('not the sandbox hub')
    proj = [hub.dataProjects.item(i) for i in range(hub.dataProjects.count) if hub.dataProjects.item(i).name == cfg['sandbox_project']]
    if len(proj) != 1:
        raise Exception('sandbox project not found')
    folder = proj[0].rootFolder.dataFolders.itemByName('parts')
    open_ids = set(d.dataFile.id for d in app.documents if d.dataFile is not None)
    files = [folder.dataFiles.item(i) for i in range(folder.dataFiles.count)]
    for name in args['from']:
        hits = [f for f in files if f.name == name]
        if len(hits) != 1:
            raise Exception('%r: %d found in parts' % (name, len(hits)))
        if hits[0].id in open_ids:
            raise Exception('%r is open; close it first' % name)
        hits[0].name = name + args['suffix']
        print('renamed', name, '->', hits[0].name)
