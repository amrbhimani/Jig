# ruff: noqa
"""Runs inside Autodesk Fusion. `jig fusion-place-script` appends a PLAN and a run() entry point.

Places exported Jig parts in a robot copy (spec 6.6), in this order:
1. asserts the active hub and project and that the active document is the robot copy: jig-team.json's
   fusion.robot_copy, or on a machine whose jig-local.json names a sandbox, the plan's copy name
   (carrying the copy mark) in the sandbox robot folder. It must be off the never-edit list,
   unmodified, and not link to itself. Names are read from the two files at run time (target.py
   and guard_runtime.py are pasted below);
2. for each part: finds its document (made by `jig fusion-script`) in the work subfolder,
   inserts it into the root as a LINKED occurrence at the plan's placement, and adds an as-built
   rigid joint to the occurrence it mounts on, so it moves with that occurrence's joints. Nothing
   inside any linked component is edited: the joint lives in the copy's root;
3. self-check: reads back each new occurrence's world transform and compares it with the plan
   (0.001 mm, 0.001 degree); moves the joint each mount rides on and checks the new part kept its
   place relative to the mount and landed where the snapshot says; puts every joint back and
   checks that too; runs Fusion's interference analysis between the new parts and the neighbours
   the plan lists;
4. saves a new version of the copy only when every check passed, then closes it. A failed check
   raises and the copy is closed without saving.

Mode 'check' does steps 1 and 3 on an already placed copy (no inserting, ends in JIG_ROLLBACK, closing the copy unsaved, so
the joint moves are undone; nothing is saved).

Never swallow an exception (run closes the copy and re-raises): the error text is the diagnosis.
"""
import adsk.core, adsk.fusion, json, math, re, time

CM = 0.1
VERSION_SUFFIX = re.compile(r' v\d+$')
D2R = math.pi / 180.0


def M(flat_mm):
    a = list(flat_mm)
    for i in (3, 7, 11):
        a[i] = a[i] * CM
    m = adsk.core.Matrix3D.create()
    m.setWithArray(a)
    return m


def flat_mm(m):
    a = list(m.asArray())
    for i in (3, 7, 11):
        a[i] *= 10.0
    return a


def strip_path(path):
    out = []
    for part in path.split('+'):
        base, sep, num = part.rpartition(':')
        out.append(VERSION_SUFFIX.sub('', base) + sep + num if sep else part)
    return '+'.join(out)


def mat_diff(a, b):
    """(largest translation difference in mm, rotation angle between the two in degrees)."""
    dt = max(abs(a[i] - b[i]) for i in (3, 7, 11))
    ra = [[a[4 * r + c] for c in range(3)] for r in range(3)]
    rb = [[b[4 * r + c] for c in range(3)] for r in range(3)]
    tr = sum(ra[k][r] * rb[k][r] for r in range(3) for k in range(3))  # trace(Ra^T Rb)
    cosv = max(-1.0, min(1.0, (tr - 1.0) / 2.0))
    ang = math.degrees(math.acos(cosv))
    if ang < 1e-3:  # acos is coarse near 0: use the off-diagonal size instead
        s = 0.0
        for r in range(3):
            for c in range(3):
                s += (sum(ra[k][r] * rb[k][c] for k in range(3)) - (1.0 if r == c else 0.0)) ** 2
        ang = math.degrees(math.sqrt(s / 2.0))
    return dt, ang


def mul(a, b):
    out = [0.0] * 16
    for r in range(4):
        for c in range(4):
            out[4 * r + c] = sum(a[4 * r + k] * b[4 * k + c] for k in range(4))
    return out


def inv_rigid(a):
    r = [[a[4 * i + j] for j in range(3)] for i in range(3)]
    t = [a[3], a[7], a[11]]
    rt = [[r[j][i] for j in range(3)] for i in range(3)]
    ti = [-sum(rt[i][k] * t[k] for k in range(3)) for i in range(3)]
    return [rt[0][0], rt[0][1], rt[0][2], ti[0], rt[1][0], rt[1][1], rt[1][2], ti[1],
            rt[2][0], rt[2][1], rt[2][2], ti[2], 0.0, 0.0, 0.0, 1.0]


TOUCH_MM3 = 1e-3  # an interference body this small is faces touching, not a clash (as fusion-place-compare)


class Placer(object):
    def __init__(self, plan):
        self.plan = plan
        self.app = adsk.core.Application.get()
        self.out = {'copy': plan['copy_name'], 'mode': plan['mode'], 'parts': [], 'motion': [], 'interference': None}

    # ---------- safety ----------
    def guard(self):
        """Hub, project and active document (guard_runtime.py, pasted below): the active document must
        be the robot copy the target names (sandbox: the plan's copy name, carrying the copy mark, in
        the sandbox robot folder; team: jig-team.json's fusion.robot_copy), off the never-edit list,
        unmodified, and not linking to itself."""
        t = load_target(self.plan)
        proj = target_project(self.app, t)
        try:
            folder, name = robot_copy(t, self.plan['copy_name'])
            parts_path = new_doc_folder(t, self.plan['parts_folder'])
        except TargetError as e:
            raise refuse(e)
        no_modified_open(self.app)
        doc, df, _ = open_doc(self.app, proj, folder, name, t)
        self.doc = doc
        parts = folder_at(proj, parts_path)
        self.proj, self.doc, self.df, self.parts_folder, self.target = proj, doc, df, parts, t
        self.design = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
        self.root = self.design.rootComponent
        # a copy that is really the original under a new name would show its own id among its links
        for i in range(doc.documentReferences.count):
            if doc.documentReferences.item(i).dataFile.id == df.id:
                raise refuse('the active document links to itself')
        return proj

    # ---------- lookups ----------
    def occurrences_by_id(self):
        return dict((strip_path(o.fullPathName), o) for o in self.root.allOccurrences)

    def part_file(self, name):
        hits = [self.parts_folder.dataFiles.item(i) for i in range(self.parts_folder.dataFiles.count)
                if self.parts_folder.dataFiles.item(i).name == name]
        if len(hits) != 1:
            raise Exception('part document %r: %d found in the work subfolder, need exactly 1' % (name, len(hits)))
        return hits[0]

    def joints(self):
        out = {}
        for coll in (self.root.allJoints, self.root.allAsBuiltJoints):
            for j in coll:
                out[j.name] = j
        return out

    # ---------- placing ----------
    def place(self):
        occs = self.occurrences_by_id()
        for p in self.plan['parts']:
            if p['occurrence'] in occs:
                raise Exception('part %r is already in the copy as %r; place each part once' % (p['id'], p['occurrence']))
            if p['attach_to'] is not None and p['attach_to'] not in occs:
                raise Exception('part %r: mount occurrence %r not found in the copy' % (p['id'], p['attach_to']))
        for p in self.plan['parts']:
            t = time.time()
            df = self.part_file(p['document'])
            occ = self.root.occurrences.addByInsert(df, M(p['placement_fusion_mm']), True)
            if not occ.isReferencedComponent:
                raise Exception('part %r was not inserted as a linked component' % p['id'])
            if strip_path(occ.fullPathName) != p['occurrence']:
                raise Exception('part %r came in as %r, the plan expects %r' % (p['id'], strip_path(occ.fullPathName), p['occurrence']))
            occ.transform2 = M(p['placement_fusion_mm'])
            joint_name = None
            if p['attach_to'] is not None:
                mount = self.occurrences_by_id()[p['attach_to']]
                ji = self.root.asBuiltJoints.createInput(occ, mount, None)
                ji.setAsRigidJointMotion()
                j = self.root.asBuiltJoints.add(ji)
                j.name = p['joint_name']
                joint_name = j.name
            else:
                occ.isGrounded = True
            self.out['parts'].append({'id': p['id'], 'occurrence': p['occurrence'], 'document': p['document'],
                                      'document_version': df.latestVersionNumber, 'joint': joint_name,
                                      'insert_s': time.time() - t})

    # ---------- checks ----------
    def check_placements(self):
        occs = self.occurrences_by_id()
        rows = []
        for p in self.plan['parts']:
            occ = occs.get(p['occurrence'])
            if occ is None:
                raise Exception('part %r: occurrence %r not in the copy' % (p['id'], p['occurrence']))
            got = flat_mm(occ.transform2)
            dt, da = mat_diff(got, p['placement_fusion_mm'])
            rows.append({'id': p['id'], 'occurrence': p['occurrence'], 'linked': occ.isReferencedComponent,
                         'placement_fusion_mm': got, 'translation_diff_mm': dt, 'rotation_diff_deg': da,
                         'ok': dt <= self.plan['tol_mm'] and da <= self.plan['tol_deg'] and occ.isReferencedComponent})
        return rows

    def check_motion(self):
        joints = self.joints()
        rows = []
        for m in self.plan['motion_tests']:
            j = joints.get(m['joint'])
            if j is None:
                raise Exception('joint %r not found in the copy' % m['joint'])
            mo = j.jointMotion
            rotate = hasattr(mo, 'rotationValue')
            before = mo.rotationValue / D2R if rotate else mo.slideValue * 10.0
            saved_diff = abs(before - m['value_saved'])
            if rotate:
                saved_diff = min(saved_diff, abs(360.0 - saved_diff))
            occs = self.occurrences_by_id()
            part, mount = occs[m['occurrence']], occs[m['mount']]
            rel0 = mul(inv_rigid(flat_mm(mount.transform2)), flat_mm(part.transform2))
            p0 = flat_mm(part.transform2)
            target = before + m['delta']
            if rotate:
                mo.rotationValue = target * D2R
            else:
                mo.slideValue = target / 10.0
            occs = self.occurrences_by_id()
            part, mount = occs[m['occurrence']], occs[m['mount']]
            moved = flat_mm(part.transform2)
            rel1 = mul(inv_rigid(flat_mm(mount.transform2)), moved)
            rel_dt, rel_da = mat_diff(rel0, rel1)
            exp_dt, exp_da = mat_diff(moved, m['expected_fusion_mm'])
            mv_dt, mv_da = mat_diff(p0, moved)
            if rotate:
                mo.rotationValue = before * D2R
            else:
                mo.slideValue = before / 10.0
            occs = self.occurrences_by_id()
            back_dt, back_da = mat_diff(flat_mm(occs[m['occurrence']].transform2), p0)
            tol_mm, tol_deg = self.plan['tol_mm'], self.plan['tol_deg']
            rows.append({'part': m['part'], 'joint': m['joint'], 'value_before': before, 'value_moved': target,
                         'value_saved_in_snapshot': m['value_saved'], 'saved_value_diff': saved_diff,
                         'part_moved_mm': mv_dt, 'part_turned_deg': mv_da,
                         'relative_to_mount_diff_mm': rel_dt, 'relative_to_mount_diff_deg': rel_da,
                         'vs_snapshot_diff_mm': exp_dt, 'vs_snapshot_diff_deg': exp_da,
                         'restored_diff_mm': back_dt, 'restored_diff_deg': back_da,
                         'ok': saved_diff <= tol_deg and (mv_dt > 1.0 or mv_da > 1.0) and rel_dt <= tol_mm and rel_da <= tol_deg
                               and exp_dt <= tol_mm and exp_da <= tol_deg and back_dt <= tol_mm and back_da <= tol_deg})
        return rows

    def remove_occurrences(self):
        """Delete the occurrences the brief removes or replaces from the copy, before the new parts
        go in (their children and joints go with them). Only the copy changes: the plan refused any
        occurrence inside a linked component. A component used more than once loses the occurrence
        in every use, so the count of occurrences gone is checked against the plan."""
        rows = []
        plan = self.plan.get('remove') or []
        if not plan:
            return rows
        occs = self.occurrences_by_id()
        for r in plan:
            o = occs.get(r['occurrence'])
            if o is None:
                raise Exception('remove: occurrence %r is not in the copy' % r['occurrence'])
            ctx = o.assemblyContext
            while ctx is not None:
                if ctx.isReferencedComponent:
                    raise Exception('remove: %r is inside the linked component %r; refusing to change another document'
                                    % (r['occurrence'], ctx.fullPathName))
                ctx = ctx.assemblyContext
        before = len(occs)
        for r in plan:
            self.occurrences_by_id()[r['occurrence']].deleteMe()
        after = self.occurrences_by_id()
        for r in plan:
            gone = r['occurrence'] not in after and all(w not in after for w in r['with'])
            rows.append({'occurrence': r['occurrence'], 'reason': r['reason'], 'with': len(r['with']), 'gone': gone})
        want = sum(1 + len(r['with']) for r in plan)
        if before - len(after) != want:
            raise Exception('remove: %d occurrences went from the copy, the plan removes %d' % (before - len(after), want))
        return rows

    def check_interference(self):
        t = time.time()
        occs = self.occurrences_by_id()
        ids = list(self.plan['interference']['new']) + list(self.plan['interference']['neighbours'])
        missing = [i for i in ids if i not in occs]
        if missing:
            raise Exception('interference: occurrences not found: %r' % missing)
        ents = adsk.core.ObjectCollection.create()
        body_owner = {}
        for i in ids:
            for b in occs[i].bRepBodies:
                if b.isSolid:
                    ents.add(b)
                    body_owner[b.entityToken] = i
        ii = self.design.createInterferenceInput(ents)
        ii.areCoincidentFacesIncluded = True
        res = self.design.analyzeInterference(ii)
        new = set(self.plan['interference']['new'])
        rows = []
        for k in range(res.count):
            r = res.item(k)
            a = body_owner.get(r.entityOne.entityToken)
            b = body_owner.get(r.entityTwo.entityToken)
            if a is None or b is None:
                # results may come back as native bodies: match by component and position
                a = a or self.owner_of(r.entityOne, ids, occs)
                b = b or self.owner_of(r.entityTwo, ids, occs)
            if a not in new and b not in new:
                continue
            # An InterferenceResult has entityOne, entityTwo, interferenceBody and isCreateBody only
            # (Fusion 2707, read with dir() on real results). Touching faces come back as a body of
            # volume 0 (areCoincidentFacesIncluded), a clash as a body with volume.
            ib = r.interferenceBody
            vol = ib.volume * 1000.0 if ib is not None else 0.0
            rows.append({'parts': sorted([a, b]), 'volume_mm3': vol, 'coincident': vol <= TOUCH_MM3})
        rows.sort(key=lambda r: r['parts'])
        return {'bodies': ents.count, 'results': res.count, 'pairs': rows, 'time_s': time.time() - t}

    def owner_of(self, body, ids, occs):
        comp = body.parentComponent
        hits = [i for i in ids if occs[i].component == comp]
        return hits[0] if len(hits) == 1 else 'unknown:%s' % body.name

    # ---------- main ----------
    def run(self):
        """Opens the copy (unless it is already the active document), places and checks, saves, and
        closes it. Any failure, and the check mode's JIG_ROLLBACK, closes it without saving, so no
        modified document is left open (guard_runtime.py)."""
        self.doc = None
        try:
            self.steps()
        except BaseException:
            close_doc(self.doc)
            raise
        close_doc(self.doc, saved=True)
        self.out['closed'] = True
        print('JIG_PLACE ' + json.dumps(self.out, separators=(',', ':')))

    def steps(self):
        t0 = time.time()
        self.guard()
        if self.plan['mode'] == 'place':
            self.out['removed'] = self.remove_occurrences()
            self.place()
        t_place = time.time()
        self.out['placements'] = self.check_placements()
        self.out['motion'] = self.check_motion()
        self.out['interference'] = self.check_interference() if self.plan['interference']['new'] else None
        t_check = time.time()
        ok = (all(r['ok'] for r in self.out['placements']) and all(r['ok'] for r in self.out['motion'])
              and all(r['gone'] for r in self.out.get('removed', [])))
        self.out['ok'] = ok
        tag = 'JIG_PLACE ' + json.dumps(self.out, separators=(',', ':'))
        if not ok:
            print(tag)
            raise Exception('JIG_PLACE_FAILED: a placement or motion check failed; nothing was saved. ' + tag)
        if self.plan['mode'] == 'check':
            print(tag)
            raise Exception('JIG_ROLLBACK: the check is done; this error undoes its joint moves. ' + tag)
        saved = self.doc.save(self.plan['save_description'])
        if not saved:
            raise Exception('JIG_PLACE_FAILED: save failed. ' + tag)
        self.out['saved'] = True
        self.out['version'] = self.df.latestVersionNumber
        self.out['time_s'] = {'place': t_place - t0, 'check': t_check - t_place, 'save': time.time() - t_check,
                              'total': time.time() - t0}


def _copy_folder(app, plan):
    t = load_target(plan)
    proj = target_project(app, t)
    try:
        folder_path, name = robot_copy(t, plan['copy_name'])
    except TargetError as e:
        raise refuse(e)
    return t, proj, folder_path, name


def open_copy(plan):
    """Open the robot copy unmodified, so a read-only import can read it; nothing is changed.
    close_copy closes it again, in its own step."""
    t0 = time.time()
    app = adsk.core.Application.get()
    t, proj, folder_path, name = _copy_folder(app, plan)
    no_modified_open(app)
    doc, df, opened = open_doc(app, proj, folder_path, name, t)
    print('JIG_OPEN ' + json.dumps({'ok': True, 'document': df.name, 'version': df.latestVersionNumber,
                                    'opened': opened, 'time_s': time.time() - t0}, separators=(',', ':')))


def close_copy(plan):
    """Close the robot copy if it is open. A read-only step leaves it unmodified; if it is modified,
    something else changed it: it is closed unsaved anyway and the report says so."""
    app = adsk.core.Application.get()
    t, proj, folder_path, name = _copy_folder(app, plan)
    folder = folder_at(proj, folder_path)
    hits = [d for d in app.documents if d.dataFile is not None and d.dataFile.name == name
            and d.dataFile.parentProject.id == proj.id and d.dataFile.parentFolder.id == folder.id]
    dirty = [d.isModified for d in hits]
    for d in hits:
        close_doc(d)
    print('JIG_CLOSE ' + json.dumps({'ok': not any(dirty), 'closed': len(hits), 'had_unsaved_changes': any(dirty)},
                                    separators=(',', ':')))


def copy_robot(plan):
    """Copy the robot document into a plainly named copy beside it (part 1). Sandbox only: in a
    team's project the team makes the copy and records it in jig-team.json. Never opens, saves or
    edits the original: DataFile.copy works on the cloud file."""
    t0 = time.time()
    app = adsk.core.Application.get()
    t = load_target(plan)
    if t['mode'] != 'sandbox':
        raise refuse("Jig copies the robot only in the sandbox; in a team's project the team makes the copy")
    t, proj, folder_path, copy_name = _copy_folder(app, plan)
    if t['copy_mark'] in plan['source_name']:
        raise refuse('the source %r already carries the copy mark' % plan['source_name'])
    folder = folder_at(proj, folder_path)
    files = [folder.dataFiles.item(i) for i in range(folder.dataFiles.count)]
    src = [f for f in files if f.name == plan['source_name']]
    if len(src) != 1:
        raise Exception('source %r: %d found in %s' % (plan['source_name'], len(src), show(folder_path)))
    if any(f.name == copy_name for f in files):
        raise refuse('%r already exists in %s' % (copy_name, show(folder_path)))
    before = set(f.id for f in files)
    new = src[0].copy(folder)
    if new is None or new.id in before:
        raise Exception('the copy was not made')
    new.name = copy_name
    refs = []
    for i in range(new.childReferences.count) if new.hasChildReferences else []:
        refs.append({'name': new.childReferences.item(i).name})
    out = {'ok': True, 'source': src[0].name, 'source_version': src[0].latestVersionNumber, 'copy': new.name,
           'copy_version': new.latestVersionNumber, 'links': refs, 'time_s': time.time() - t0}
    print('JIG_COPY ' + json.dumps(out, separators=(',', ':')))
