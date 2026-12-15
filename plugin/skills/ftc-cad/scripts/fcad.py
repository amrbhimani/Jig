"""fcad: measuring and checking helpers for Autodesk Fusion, loaded from disk by Fusion MCP scripts.

Part of the Jig ftc-cad skill. Usage inside a Fusion MCP script (fill in the two absolute paths:
this scripts folder, and the team's jig-team.json):

    import sys, importlib
    sys.path.insert(0, '<absolute path to ftc-cad/scripts>')
    import fcad; importlib.reload(fcad)
    fcad.use_team('<absolute path to jig-team.json>')

    def run(_context: str):
        fcad.doc_info()

importlib.reload resets the team settings, so call use_team after every reload.
All inputs and printed outputs are in mm. Fusion works in cm internally.
Functions that only measure are safe in a readOnly script.
Do not catch exceptions around these calls: the error text is the diagnosis.
"""
import adsk.core, adsk.fusion, math, re, os, time, json

CM = 0.1       # cm per mm


# ---------- team settings (jig-team.json) ----------

_TEAM = None


class Team(object):
    """The team's settings, read from jig-team.json. See references/team-config.md."""

    def __init__(self, data, path):
        self.data = data
        self.path = path
        self.dir = os.path.dirname(os.path.abspath(path))
        f = data.get('fusion') or {}
        self.project = (f.get('project') or '').strip()
        self.work_folder = _split(f.get('work_folder'))
        self.work_subfolders = tuple(f.get('work_subfolders') or ('parts', 'reference', 'tests'))
        self.robot_copy = _split(f.get('robot_copy'))
        self.robot_originals = [_split(p) for p in (f.get('robot_originals') or [])]
        self.never_edit = [_split(p) for p in (f.get('never_edit') or [])] + self.robot_originals
        pr = data.get('printer') or {}
        self.printer = pr.get('name') or 'the team printer'
        bed = pr.get('bed_mm')
        self.bed_mm = [float(x) for x in bed] if bed else None
        self.rates = dict(RATES_MM3_S)
        self.rates.update({k.upper(): float(v) for k, v in (pr.get('print_rates_mm3_s') or {}).items()})
        fm = data.get('fits_mm') or {}
        self.fits = {k: v for k, v in fm.items() if isinstance(v, (int, float))}
        self.fits_by_material = {str(m).upper(): {k: v for k, v in (d or {}).items() if isinstance(v, (int, float))}
                                 for m, d in (fm.get('by_material') or {}).items()}
        self.export_folder = self.resolve(data.get('export_folder'))
        if not self.project:
            raise Exception('jig-team.json: fusion.project is empty')
        if not self.work_folder:
            raise Exception('jig-team.json: fusion.work_folder is empty; the skill never writes without one')
        if any(self.work_folder[:len(p)] == p for p in self.never_edit):
            raise Exception('jig-team.json: work_folder %s is inside a never_edit path' % '/'.join(self.work_folder))

    def resolve(self, p):
        """A path from the config: ~ expanded, relative paths taken from the config's folder."""
        if not p:
            return None
        p = os.path.expanduser(p)
        return p if os.path.isabs(p) else os.path.join(self.dir, p)


def _split(p):
    """'a/b/c' -> ['a', 'b', 'c'] (Fusion folder path inside the project)."""
    return [s.strip() for s in (p or '').strip().strip('/').split('/') if s.strip()]


def use_team(path):
    """Load the team's jig-team.json. Call after every importlib.reload(fcad)."""
    global _TEAM
    path = os.path.expanduser(path)
    if not os.path.isfile(path):
        raise Exception('use_team: no file at %r. Run the first-run setup in SKILL.md to write jig-team.json' % path)
    with open(path, 'r', encoding='utf-8') as fh:
        _TEAM = Team(json.load(fh), path)
    return _TEAM


def team():
    if _TEAM is None:
        raise Exception('team settings not loaded: call fcad.use_team(<path to jig-team.json>) after importing fcad')
    return _TEAM


def fit(key, default, material=None):
    """A print fit in mm: fits_mm[key] from jig-team.json (the team's coupon result) if set, else the
    untested starting value `default`, with a printed note so the report can say which it used.

    Each value is the MODELLED size that gave the wanted fit (groove_extra_r is the one allowance).
    material: for a material other than the team default, fits_mm.by_material[material] is tried first.
    """
    if _TEAM is not None and material:
        m = _TEAM.fits_by_material.get(str(material).upper(), {})
        if key in m:
            v = float(m[key])
            print('fit %s = %g mm (jig-team.json fits_mm.by_material %s)' % (key, v, material))
            return v
    if _TEAM is not None and key in _TEAM.fits:
        v = float(_TEAM.fits[key])
        print('fit %s = %g mm (jig-team.json fits_mm)' % (key, v))
        return v
    print('fit %s = %g mm (starting value, not yet tested on this printer)' % (key, default))
    return float(default)


# ---------- basics ----------

def app():
    return adsk.core.Application.get()


def design():
    d = adsk.fusion.Design.cast(app().activeProduct)
    if d is None:
        raise Exception('active product is not a Fusion design')
    return d


def root():
    return design().rootComponent


def P(x_mm, y_mm, z_mm):
    return adsk.core.Point3D.create(x_mm * CM, y_mm * CM, z_mm * CM)


def V(x, y, z):
    return adsk.core.Vector3D.create(x, y, z)


def mm(p):
    """Point3D (cm) -> tuple in mm, rounded to 0.01 mm (fits need hundredths, not whole mm)."""
    return (round(p.x * 10, 2), round(p.y * 10, 2), round(p.z * 10, 2))


def folders_of(df):
    """(project name, [folder, folder, ...]) for a DataFile, top-level folder first, root excluded."""
    names = []
    f = df.parentFolder
    while f is not None and not f.isRoot:
        names.append(f.name)
        f = f.parentFolder
    try:
        proj = df.parentProject.name
    except Exception:
        proj = '?'
    return proj, list(reversed(names))


def folder_path(df):
    """'Project:folder/.../folder' for a DataFile."""
    proj, names = folders_of(df)
    return proj + ':' + '/'.join(names)


def label(body):
    """Readable name for a body or body proxy: occurrence path + body name."""
    occ = body.assemblyContext
    if occ is not None:
        return occ.fullPathName + ' / ' + body.name
    comp = body.parentComponent
    return (comp.name if comp else '?') + ' / ' + body.name


# ---------- document checks ----------

def doc_info():
    doc = app().activeDocument
    d = design()
    df = doc.dataFile
    print('document:', doc.name, '| saved:', doc.isSaved, '| modified:', doc.isModified)
    print('location:', folder_path(df) if df else '(never saved)')
    if _TEAM is not None and df is not None:
        proj, names = folders_of(df)
        inside = proj == _TEAM.project and names[:len(_TEAM.work_folder)] == _TEAM.work_folder
        print('inside the team work folder %s:%s: %s' % (_TEAM.project, '/'.join(_TEAM.work_folder), 'YES' if inside else 'NO (read only)'))
    bad = []
    tl = d.timeline
    for i in range(tl.count):
        it = tl.item(i)
        if it.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            bad.append('%s: %s' % (it.name, it.errorOrWarningMessage))
    print('timeline items:', tl.count, '| unhealthy:', bad if bad else 'none')
    print('root bodies:', root().bRepBodies.count, '| occurrences:', root().allOccurrences.count)


def expect_doc(name=None, robot_copy=False):
    """Raise unless the active document is the one this script means to read or change.

    Fusion's active document can switch on its own (after a build, or when the user clicks), and a
    check that runs in the wrong file reports '0 bodies' and reads like a pass. Call this first in
    every script, read-only ones included.
    name: regex the saved file name must match. robot_copy=True: must be the team's robot copy.
    """
    doc = app().activeDocument
    df = doc.dataFile
    if df is None:
        raise Exception('expect_doc: active document %r has never been saved' % doc.name)
    proj, names = folders_of(df)
    if robot_copy:
        t = team()
        if not t.robot_copy:
            raise Exception('expect_doc: jig-team.json has no fusion.robot_copy')
        if proj != t.project or names + [df.name] != t.robot_copy:
            raise Exception('expect_doc: active document is %s:%s, not the robot copy %s:%s. Open the copy first.'
                            % (proj, '/'.join(names + [df.name]), t.project, '/'.join(t.robot_copy)))
    if name is not None and not re.search(name, df.name, re.I):
        raise Exception('expect_doc: active document is %r at %s, expected a name matching %r' % (df.name, folder_path(df), name))
    return '%s:%s' % (proj, '/'.join(names + [df.name]))


def guard_write(new_doc=False):
    """Raise unless the active document is safe to change.

    Safe = saved in the team's work folder (fusion.work_folder in jig-team.json) or below it, and not
    under any never_edit or robot_originals path; or an unsaved new document when new_doc=True.
    The team's own robot files and sub-assemblies are never safe: editing them changes the team's
    real CAD for everyone. First line of every write script.
    """
    t = team()
    doc = app().activeDocument
    df = doc.dataFile
    if df is None:
        if new_doc:
            return 'new unsaved document'
        raise Exception('guard_write: active document has never been saved; pass new_doc=True only for a document this script just created')
    proj, names = folders_of(df)
    full = names + [df.name]
    where = '%s:%s' % (proj, '/'.join(names))
    if proj != t.project or names[:len(t.work_folder)] != t.work_folder:
        raise Exception('guard_write: refusing to change "%s" at %s (not inside the team work folder %s:%s)'
                        % (doc.name, where, t.project, '/'.join(t.work_folder)))
    for p in t.never_edit:
        if full[:len(p)] == p:
            raise Exception('guard_write: refusing to change "%s": it is under never_edit path %s' % (doc.name, '/'.join(p)))
    return where


def _project_root():
    """Root folder of the team's Fusion project: from an open document if one is in it, else the active hub."""
    t = team()
    for d in app().documents:
        df = d.dataFile
        if df is not None and df.parentProject.name == t.project:
            return df.parentProject.rootFolder
    hub = app().data.activeHub
    for i in range(hub.dataProjects.count):
        p = hub.dataProjects.item(i)
        if p.name == t.project:
            return p.rootFolder
    raise Exception('Fusion project %r not found in the active hub %r' % (t.project, hub.name))


def _walk(folder, names, create=False):
    """Go down one known level at a time (listing a project recursively times out)."""
    for n in names:
        nxt = folder.dataFolders.itemByName(n)
        if nxt is None:
            if not create:
                return None
            nxt = folder.dataFolders.add(n)
            print('created folder', n)
        folder = nxt
    return folder


def work_folder(sub=None, create=False):
    """The team's work folder (fusion.work_folder), or one of its allowed subfolders.

    Subfolders listed in fusion.work_subfolders are created when missing. The work folder itself is
    only created with create=True, which needs the user's approval: it is a new folder in the team's project.
    """
    t = team()
    f = _walk(_project_root(), t.work_folder, create=create)
    if f is None:
        raise Exception('work folder %s:%s does not exist. Ask the user, then call work_folder(create=True) once'
                        % (t.project, '/'.join(t.work_folder)))
    if sub is None:
        return f
    if sub not in t.work_subfolders:
        raise Exception('subfolder %r not allowed; use one of %s (fusion.work_subfolders)' % (sub, t.work_subfolders))
    g = f.dataFolders.itemByName(sub)
    if g is None:
        g = f.dataFolders.add(sub)
        print('created folder %s/%s' % ('/'.join(t.work_folder), sub))
    return g


def find_file(path):
    """DataFile at 'folder/.../name' inside the team project, or None. Does not open it."""
    parts = _split(path)
    folder = _walk(_project_root(), parts[:-1])
    if folder is None:
        return None
    for i in range(folder.dataFiles.count):
        df = folder.dataFiles.item(i)
        if df.name == parts[-1]:
            return df
    return None


def robot_versions():
    """Latest version and save date of the team's robot files and the robot copy, without opening them.

    The newest save is not always the competition robot, and the copy can fall behind the original.
    Run before any CAD work; if an original is newer than the copy, ask the user which robot to use.
    """
    t = team()
    rows = [('original', p) for p in t.robot_originals]
    if t.robot_copy:
        rows.append(('copy', t.robot_copy))
    for kind, p in rows:
        df = find_file('/'.join(p))
        if df is None:
            print('  %-8s %s: NOT FOUND' % (kind, '/'.join(p)))
            continue
        when = getattr(df, 'dateModified', None)
        when = time.strftime('%Y-%m-%d %H:%M', time.localtime(when)) if isinstance(when, (int, float)) and when > 0 else '?'
        print('  %-8s %s | v%s | saved %s' % (kind, '/'.join(p), df.latestVersionNumber, when))


# ---------- finding bodies ----------

def all_bodies(visible_only=True):
    """Every body in the design as an assembly-context proxy (or native for root bodies)."""
    out = []
    r = root()
    for b in r.bRepBodies:
        if b.isSolid and (b.isVisible or not visible_only):
            out.append(b)
    for occ in r.allOccurrences:
        if visible_only and not occ.isVisible:
            continue
        for b in occ.bRepBodies:
            if b.isSolid and (b.isVisible or not visible_only):
                out.append(b)
    return out


def find_bodies(pattern, visible_only=True, show=True):
    """Bodies whose label (occurrence path / body name) matches a regex, case-insensitive."""
    rx = re.compile(pattern, re.I)
    hits = [b for b in all_bodies(visible_only) if rx.search(label(b))]
    if show:
        print('find_bodies(%r): %d' % (pattern, len(hits)))
        for b in hits[:40]:
            bb = b.boundingBox
            print('  ', label(b), '| box mm', mm(bb.minPoint), '->', mm(bb.maxPoint))
        if len(hits) > 40:
            print('   ...', len(hits) - 40, 'more')
    return hits


def _one(x):
    if isinstance(x, str):
        hits = find_bodies(x, show=False)
        if not hits:
            raise Exception('no visible body matches %r' % x)
        if len(hits) > 1:
            raise Exception('%d bodies match %r, be more specific: %s' % (len(hits), x, [label(b) for b in hits[:8]]))
        return hits[0]
    return x


def _many(x):
    if isinstance(x, str):
        return find_bodies(x, show=False)
    if isinstance(x, (list, tuple)):
        out = []
        for i in x:
            out.extend(_many(i))
        return out
    return [x]


# ---------- distances ----------

def gap(a, b, show=True):
    """Minimum distance in mm between two bodies (or regexes matching one body each)."""
    a = _one(a); b = _one(b)
    r = app().measureManager.measureMinimumDistance(a, b)
    d = r.value * 10
    if show:
        print('gap %.2f mm | %s  <->  %s | at %s / %s' % (d, label(a), label(b), mm(r.positionOne), mm(r.positionTwo)))
    return d


def _bbox_gap_mm(b1, b2):
    a = b1.boundingBox; c = b2.boundingBox
    dx = max(0, a.minPoint.x - c.maxPoint.x, c.minPoint.x - a.maxPoint.x)
    dy = max(0, a.minPoint.y - c.maxPoint.y, c.minPoint.y - a.maxPoint.y)
    dz = max(0, a.minPoint.z - c.maxPoint.z, c.minPoint.z - a.maxPoint.z)
    return math.sqrt(dx * dx + dy * dy + dz * dz) * 10


def nearest(body, top=10, within_mm=50, exclude=None, visible_only=True):
    """Closest other bodies to one body, sorted, measured exactly.

    visible_only=False also checks hidden bodies (parts hidden in the current view are
    still on the robot). Hidden ones are marked (hidden).
    """
    body = _one(body)
    ex = re.compile(exclude, re.I) if exclude else None
    me = label(body)
    cands = []
    for b in all_bodies(visible_only):
        lb = label(b)
        if lb == me or (ex and ex.search(lb)):
            continue
        if _bbox_gap_mm(body, b) <= within_mm:
            cands.append(b)
    res = []
    for b in cands:
        r = app().measureManager.measureMinimumDistance(body, b)
        hidden = '' if (b.isVisible and (b.assemblyContext is None or b.assemblyContext.isVisible)) else ' (hidden)'
        res.append((r.value * 10, label(b) + hidden, mm(r.positionTwo)))
    res.sort()
    print('nearest to %s (%d candidates within %g mm):' % (me, len(cands), within_mm))
    if not cands:
        print('  WARNING: 0 bodies checked. Not a pass until you know why: wrong document, hidden parts (visible_only=False), or exclude too broad.')
    for d, lb, p in res[:top]:
        flag = '  <-- CLASH' if d < 0.01 else ('  <-- under 3 mm' if d < 3 else '')
        print('  %7.2f mm  %s  at %s%s' % (d, lb, p, flag))
    return res[:top]


# ---------- rotating sweeps ----------

def _perp(ax):
    a = V(*ax); a.normalize()
    t = V(1, 0, 0) if abs(a.x) < 0.9 else V(0, 1, 0)
    u = a.crossProduct(t); u.normalize()
    v = a.crossProduct(u); v.normalize()
    return a, u, v


def sweep(axis_pt_mm, axis_dir, radius_mm, stations_mm=(0,), n=24, exclude=None,
          min_r_mm=0.0, clearance_mm=3.0, show_all=False, visible_only=True):
    """Ray-cast outward from a rotation axis to find structure inside a tip radius.

    axis_pt_mm: a point on the axis (mm). axis_dir: axis direction, e.g. (1, 0, 0).
    radius_mm: tip radius of the spinning part. stations_mm: offsets along the axis to test
    (for example the two faces and the middle of a belt). n: rays per station.
    exclude: regex of bodies to ignore (the spinning part itself, its shaft, bearings).
    min_r_mm: ignore hits closer than this (inside the hub).
    Prints the worst clearance (hit distance minus tip radius) and any angle under clearance_mm.
    visible_only=False also hits hidden bodies; then exclude old removed parts by regex.
    About 0.3-1 s per ray.
    """
    a, u, v = _perp(axis_dir)
    ex = re.compile(exclude, re.I) if exclude else None
    r = root()
    worst = None; bad = []
    t0 = time.time()
    for s in stations_mm:
        o = P(*axis_pt_mm)
        o = adsk.core.Point3D.create(o.x + a.x * s * CM, o.y + a.y * s * CM, o.z + a.z * s * CM)
        for k in range(n):
            th = 2 * math.pi * k / n
            d = V(u.x * math.cos(th) + v.x * math.sin(th),
                  u.y * math.cos(th) + v.y * math.sin(th),
                  u.z * math.cos(th) + v.z * math.sin(th))
            hp = adsk.core.ObjectCollection.create()
            ents = r.findBRepUsingRay(o, d, adsk.fusion.BRepEntityTypes.BRepBodyEntityType, -1.0, visible_only, hp)
            best = None
            for i in range(ents.count):
                b = adsk.fusion.BRepBody.cast(ents.item(i))
                if b is None:
                    continue
                lb = label(b)
                if ex and ex.search(lb):
                    continue
                dist = o.distanceTo(hp.item(i)) * 10
                if dist < min_r_mm:
                    continue
                if best is None or dist < best[0]:
                    best = (dist, lb)
            if best is None:
                continue
            c = best[0] - radius_mm
            row = (round(c, 2), s, round(math.degrees(th)), round(best[0], 2), best[1])
            if worst is None or c < worst[0]:
                worst = row
            if c < clearance_mm or show_all:
                bad.append(row)
    print('sweep r=%.1f mm, %d stations x %d rays, %.1f s' % (radius_mm, len(stations_mm), n, time.time() - t0))
    print('  (angle is measured from the first perpendicular direction %s)' % (tuple(round(x, 3) for x in (u.x, u.y, u.z)),))
    if worst is None:
        print('  no structure hit by any ray')
        return None
    print('  worst clearance %.2f mm at station %g mm, angle %d deg: hit %.2f mm from axis on %s' % worst)
    for row in bad:
        print('   clearance %7.2f | station %g | angle %4d | hit at %.2f mm | %s' % row)
    return worst


def spin_clearance(axis_pt_mm, axis_dir, radius_mm, half_len_mm, exclude=None, visible_only=True,
                   top=8, clearance_mm=3.0):
    """Exact worst-case clearance for a part spinning about an axis. Preferred over sweep().

    Measures the minimum distance from the axis segment (axis_pt +/- half_len along axis_dir,
    i.e. the part's width) to every nearby body, then subtracts the tip radius. That is the
    closest any point of a full revolution gets, with no ray sampling gaps.
    exclude: regex for the spinning part itself, its shaft, bearings, spacers, removed parts.
    """
    a = V(*axis_dir); a.normalize()
    c = P(*axis_pt_mm)
    h = half_len_mm * CM
    p1 = adsk.core.Point3D.create(c.x - a.x * h, c.y - a.y * h, c.z - a.z * h)
    p2 = adsk.core.Point3D.create(c.x + a.x * h, c.y + a.y * h, c.z + a.z * h)
    tbm = adsk.fusion.TemporaryBRepManager.get()
    wire, _ = tbm.createWireFromCurves([adsk.core.Line3D.create(p1, p2)])
    ex = re.compile(exclude, re.I) if exclude else None
    reach = (radius_mm + 30.0) * CM
    lo = [min(p1.x, p2.x) - reach, min(p1.y, p2.y) - reach, min(p1.z, p2.z) - reach]
    hi = [max(p1.x, p2.x) + reach, max(p1.y, p2.y) + reach, max(p1.z, p2.z) + reach]
    rows = []; side = []
    t0 = time.time()
    for b in all_bodies(visible_only):
        lb = label(b)
        if ex and ex.search(lb):
            continue
        bb = b.boundingBox
        if (bb.maxPoint.x < lo[0] or bb.minPoint.x > hi[0] or bb.maxPoint.y < lo[1] or bb.minPoint.y > hi[1]
                or bb.maxPoint.z < lo[2] or bb.minPoint.z > hi[2]):
            continue
        r = app().measureManager.measureMinimumDistance(wire, b)
        d = r.value * 10
        q = r.positionTwo
        t = ((q.x - c.x) * a.x + (q.y - c.y) * a.y + (q.z - c.z) * a.z) * 10   # mm along axis
        hidden = '' if (b.isVisible and (b.assemblyContext is None or b.assemblyContext.isVisible)) else ' (hidden)'
        if abs(t) > half_len_mm + 0.05:
            side.append((round(abs(t) - half_len_mm, 2), lb + hidden, mm(q)))
        else:
            rows.append((round(d - radius_mm, 2), round(d, 2), lb + hidden, mm(q)))
    if not rows and not side:
        raise Exception('spin_clearance checked 0 bodies. That is a failed check, not a pass: wrong active document, '
                        'parts hidden (try visible_only=False), or exclude too broad.')
    rows.sort(); side.sort()
    print('spin_clearance r=%.1f mm over %.1f mm width, %d bodies checked, %.1f s' % (radius_mm, 2 * half_len_mm, len(rows) + len(side), time.time() - t0))
    print(' in the path of the spinning part:')
    for row in rows[:top]:
        flag = '  <-- HITS' if row[0] < 0 else ('  <-- under %g mm' % clearance_mm if row[0] < clearance_mm else '')
        print('  clearance %7.2f mm | %.2f mm from axis | %s at %s%s' % (row + (flag,)))
    print(' beside it (closest point is past the part\'s faces; number = axial gap from the face):')
    for row in side[:3]:
        print('  side gap %6.2f mm | %s at %s' % row)
    return rows[:top]


def belt_clearance(p1_mm, p2_mm, axis_dir, tip_radius_mm, half_width_mm, exclude=None,
                   visible_only=True, top=8, clearance_mm=3.0):
    """Exact worst-case clearance for everything sticking out of a belt (fins, cleats).

    p1_mm, p2_mm: the two pulley axis points on the belt's mid-plane. axis_dir: pulley axis.
    tip_radius_mm: fin tip distance from the pulley axis when wrapping the pulley
    (pitch radius + half backing + fin length). half_width_mm: half the belt width.
    The fin tips sweep a stadium around the segment p1-p2; this measures every nearby body
    against the flat strip between the axes and subtracts the tip radius, so both straight
    runs and both pulley wraps are covered (pulleys must be the same size).
    """
    a = V(*axis_dir); a.normalize()
    q1 = P(*p1_mm); q2 = P(*p2_mm)
    L = q1.distanceTo(q2)
    if L < 1e-6:
        raise Exception('p1 and p2 are the same point; use spin_clearance')
    d = V(q2.x - q1.x, q2.y - q1.y, q2.z - q1.z); d.normalize()
    if abs(d.dotProduct(a)) > 1e-3:
        raise Exception('p1-p2 must be perpendicular to the axis (both on the belt mid-plane)')
    c = adsk.core.Point3D.create((q1.x + q2.x) / 2, (q1.y + q2.y) / 2, (q1.z + q2.z) / 2)
    tbm = adsk.fusion.TemporaryBRepManager.get()
    obb = adsk.core.OrientedBoundingBox3D.create(c, d, a, L, 2 * half_width_mm * CM, 0.0002)
    strip = tbm.createBox(obb)
    ex = re.compile(exclude, re.I) if exclude else None
    reach = (tip_radius_mm + clearance_mm + 5.0) * CM
    lo = [min(q1.x, q2.x) - reach, min(q1.y, q2.y) - reach, min(q1.z, q2.z) - reach]
    hi = [max(q1.x, q2.x) + reach, max(q1.y, q2.y) + reach, max(q1.z, q2.z) + reach]
    rows = []; side = []
    t0 = time.time()
    for b in all_bodies(visible_only):
        lb = label(b)
        if ex and ex.search(lb):
            continue
        bb = b.boundingBox
        if (bb.maxPoint.x < lo[0] or bb.minPoint.x > hi[0] or bb.maxPoint.y < lo[1] or bb.minPoint.y > hi[1]
                or bb.maxPoint.z < lo[2] or bb.minPoint.z > hi[2]):
            continue
        r = app().measureManager.measureMinimumDistance(strip, b)
        dist = r.value * 10
        q = r.positionTwo
        t = ((q.x - c.x) * a.x + (q.y - c.y) * a.y + (q.z - c.z) * a.z) * 10
        hidden = '' if (b.isVisible and (b.assemblyContext is None or b.assemblyContext.isVisible)) else ' (hidden)'
        if abs(t) > half_width_mm + 0.05:
            side.append((round(abs(t) - half_width_mm, 2), lb + hidden, mm(q)))
        else:
            rows.append((round(dist - tip_radius_mm, 2), round(dist, 2), lb + hidden, mm(q)))
    if not rows and not side:
        raise Exception('belt_clearance checked 0 bodies. That is a failed check, not a pass: wrong active document, '
                        'parts hidden (try visible_only=False), or exclude too broad.')
    rows.sort(); side.sort()
    print('belt_clearance tip r=%.1f mm, centres %.1f mm apart, width %.1f mm, %d bodies, %.1f s' % (tip_radius_mm, L * 10, 2 * half_width_mm, len(rows) + len(side), time.time() - t0))
    print(' in the path of the fins:')
    for row in rows[:top]:
        flag = '  <-- HITS' if row[0] < 0 else ('  <-- under %g mm' % clearance_mm if row[0] < clearance_mm else '')
        print('  clearance %7.2f mm | %.2f mm from the axis strip | %s at %s%s' % (row + (flag,)))
    print(' beside it (axial gap from the belt face):')
    for row in side[:3]:
        print('  side gap %6.2f mm | %s at %s' % row)
    return rows[:top]


# ---------- interference ----------

def interference(patterns, include_coincident=False, min_mm3=0.001):
    """Clashes between all bodies matching the regex(es). Reports body names and volumes."""
    bodies = _many(patterns)
    if len(bodies) < 2:
        raise Exception('interference needs at least 2 bodies, found %d' % len(bodies))
    coll = adsk.core.ObjectCollection.create()
    for b in bodies:
        coll.add(b)
    d = design()
    inp = d.createInterferenceInput(coll)
    inp.areCoincidentFacesIncluded = include_coincident
    t0 = time.time()
    res = d.analyzeInterference(inp)
    rows = []
    for i in range(res.count):
        it = res.item(i)
        vol = it.interferenceBody.volume * 1000.0
        if vol < min_mm3:
            continue
        bb = it.interferenceBody.boundingBox
        rows.append((round(vol, 3), it.entityOne.name, it.entityTwo.name, mm(bb.minPoint), mm(bb.maxPoint)))
    rows.sort(reverse=True)
    print('interference over %d bodies, %.1f s: %d clashes over %g mm3' % (len(bodies), time.time() - t0, len(rows), min_mm3))
    for r in rows:
        print('  %10.3f mm3 | %s  x  %s | box %s -> %s' % r)
    return rows


# ---------- printing ----------

def _union_box(bodies):
    mn = [1e9] * 3; mx = [-1e9] * 3
    for b in bodies:
        bb = b.boundingBox
        for i, (lo, hi) in enumerate(((bb.minPoint.x, bb.maxPoint.x), (bb.minPoint.y, bb.maxPoint.y), (bb.minPoint.z, bb.maxPoint.z))):
            mn[i] = min(mn[i], lo * 10); mx[i] = max(mx[i], hi * 10)
    return mn, mx


def _default_bodies(bodies):
    """Resolve bodies; with None use visible root bodies and warn loudly about hidden solids."""
    if bodies is not None:
        return _many(bodies) if not hasattr(bodies, 'objectType') else [bodies]
    vis = [b for b in root().bRepBodies if b.isSolid and b.isVisible]
    hid = [b.name for b in root().bRepBodies if b.isSolid and not b.isVisible]
    if hid:
        print('  WARNING: hidden solid bodies NOT included: %s. Make sure the visible body is the real print version.' % hid)
    return vis


def _bed(bed_mm):
    """(x, y, z) bed size in mm: the argument (one number or three), else printer.bed_mm from jig-team.json."""
    if bed_mm is None:
        if _TEAM is None or not _TEAM.bed_mm:
            raise Exception('bed_fit: no bed size. Pass bed_mm or set printer.bed_mm in jig-team.json')
        bed_mm = _TEAM.bed_mm
    if isinstance(bed_mm, (int, float)):
        bed_mm = [bed_mm] * 3
    b = [float(x) for x in bed_mm]
    return (b + [b[-1]] * 3)[:3]


def bed_fit(bodies=None, bed_mm=None):
    """Check print size against the team printer's bed and that the part sits on Z = 0.

    bodies: regex, list, or None for every visible root body in the active part document.
    bed_mm: one number or (x, y, z); default printer.bed_mm from jig-team.json.
    """
    bx, by, bz = _bed(bed_mm)
    bl = _default_bodies(bodies)
    if not bl:
        raise Exception('bed_fit: no bodies')
    mn, mx = _union_box(bl)
    sx, sy, sz = mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]
    ok_xy = (sx <= bx and sy <= by) or (sx <= by and sy <= bx)
    ok_z0 = abs(mn[2]) < 0.01
    ok_h = sz <= bz
    print('bed_fit %d bodies: %.1f x %.1f mm footprint, %.1f mm tall, bottom at Z = %.2f mm' % (len(bl), sx, sy, sz, mn[2]))
    print('  fits %g x %g mm bed: %s | sits on Z = 0: %s | height under %g mm: %s' % (bx, by, 'YES' if ok_xy else 'NO', 'YES' if ok_z0 else 'NO, move it', bz, 'YES' if ok_h else 'NO'))
    if not ok_xy and math.hypot(sx, sy) / math.sqrt(2) <= min(bx, by):
        print('  note: may fit if rotated 45 deg on the plate; check in the slicer')
    return dict(x=sx, y=sy, z=sz, zmin=mn[2], fits=ok_xy and ok_z0 and ok_h)


# Rough solid-volume print rates (mm3/s) for when no slicer is to hand. TPU is slow because soft
# filament must be printed slowly. Override per printer with printer.print_rates_mm3_s.
RATES_MM3_S = {'TPU': 3.0, 'PETG': 12.0, 'PLA': 15.0, 'ABS': 12.0, 'ASA': 12.0}


def volume(bodies=None, material=None, copies=1):
    """Total volume and a rough print-time guess (not a slicer estimate).

    material: 'PETG', 'TPU 95A'... default materials.default from jig-team.json, else PETG.
    """
    if material is None:
        material = ((_TEAM.data.get('materials') or {}).get('default') if _TEAM else None) or 'PETG'
    bl = _default_bodies(bodies)
    v = sum(b.volume for b in bl) * copies   # cm3
    rates = _TEAM.rates if _TEAM else RATES_MM3_S
    key = material.upper().split()[0] if material.strip() else 'PETG'
    rate = rates.get(material.upper(), rates.get(key, 10.0))
    hours = v * 1000.0 / rate / 3600.0
    print('volume %.2f cm3 (%d bodies x %d copies) | rough %s time %.1f h at %.0f mm3/s solid, plus about 10 min per plate; trust the slicer over this' % (v, len(bl), copies, material, hours, rate))
    return v, hours


def export_3mf(bodies=None, folder=None, prefix=None, stl=False):
    """Export each body to its own 3MF (or STL), mesh refinement High. Returns the paths.

    folder: default export_folder from jig-team.json. Works in a read-only script.
    """
    if folder is None:
        if _TEAM is None or not _TEAM.export_folder:
            raise Exception('export_3mf: no folder. Pass folder or set export_folder in jig-team.json')
        folder = _TEAM.export_folder
    folder = os.path.expanduser(folder)
    bl = _default_bodies(bodies)
    if not bl:
        raise Exception('export_3mf: no bodies')
    os.makedirs(folder, exist_ok=True)
    em = design().exportManager
    doc = app().activeDocument.name
    out = []
    for b in bl:
        base = (prefix or doc) + ('' if len(bl) == 1 else ' - ' + b.name)
        base = re.sub(r'[\\/:*?"<>|]', '-', base).strip()
        path = os.path.join(folder, base + ('.stl' if stl else '.3mf'))
        if stl:
            opt = em.createSTLExportOptions(b, path)
            opt.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        else:
            opt = em.createC3MFExportOptions(b, path)
            opt.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        if not em.execute(opt):
            raise Exception('export failed for ' + label(b))
        size = os.path.getsize(path) if os.path.exists(path) else -1
        print('exported', path, '| %.0f KB' % (size / 1024.0))
        out.append(path)
    return out


# ---------- parameters ----------

def params():
    up = design().userParameters
    print('user parameters:', up.count)
    for p in up:
        print('  %-22s = %-40s -> %s | %s' % (p.name, p.expression, design().unitsManager.formatInternalValue(p.value, p.unit) if p.unit else round(p.value, 6), p.comment))


# ---------- viewing ----------

def fit_view():
    """Zoom the viewport to fit the model. Call before a screenshot with direction 'current'."""
    app().activeViewport.fit()
    print('view fitted')
