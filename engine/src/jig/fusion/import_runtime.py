# ruff: noqa
"""Runs inside Autodesk Fusion, read-only (`readOnly: true`). `jig fusion-import-script` appends a
PLAN and a run() entry point to this file's text.

Each run:
1. asserts the active document is the saved document named in the plan (and, if the plan names
   one, that it lives in the named project); nothing is modified, saved or closed;
2. on the first run, reads the whole design (assembly tree, placements, visibility, linked
   documents and versions, bodies with Fusion's own numbers, joints, as-built joints, rigid
   groups, up axis) and writes <out>/fusion/scan.json; later runs check the document has not
   changed since that scan (same version, not modified) and refuse to mix two states;
3. writes one STEP file per unique component with solid bodies, <out>/parts/<id>.step, in the
   component's own frame, until the plan's time budget is spent; a component whose STEP already
   exists with the same fingerprint is skipped, and with `previous` set, an unchanged component
   (same document version or same fingerprint) is copied from the previous snapshot instead of
   exported. Run the same script again until it reports remaining == 0;
4. prints one line: JIG_IMPORT {json}.

Fusion works in cm and radians; everything written here is mm and degrees except the placements,
which stay in Fusion's frame (mm): `jig snapshot prepare` turns them into the robot frame.
Do not catch exceptions: the error text is the diagnosis.
"""
import adsk.core, adsk.fusion, hashlib, json, math, os, re, shutil, time

SCAN_FORMAT = 'jig-fusion-scan'
SCAN_VERSION = 1
VERSION_SUFFIX = re.compile(r' v\d+$')


def _r(v, n=6):
    return round(float(v), n)


def mm3(p):
    return [p.x * 10.0, p.y * 10.0, p.z * 10.0]


def vec(v):
    return [v.x, v.y, v.z]


def mat_mm(m):
    a = list(m.asArray())
    for i in (3, 7, 11):
        a[i] *= 10.0
    return a


def slug(text):
    s = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')
    return (s or 'part')[:100]


def iso(epoch):
    if not isinstance(epoch, (int, float)) or epoch <= 0:
        return None
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(epoch))


def strip_version(name):
    """Fusion shows a linked occurrence as 'Doc v7:1'; the version is not part of its identity."""
    base, sep, num = name.rpartition(':')
    if not sep:
        return VERSION_SUFFIX.sub('', name)
    return VERSION_SUFFIX.sub('', base) + ':' + num


class Scanner(object):
    def __init__(self, plan):
        self.plan = plan
        self.app = adsk.core.Application.get()

    # ---------- guard ----------
    def guard(self):
        doc = self.app.activeDocument
        if doc is None:
            raise Exception('Refusing to run: no active document')
        if doc.name != self.plan['doc_name'] and strip_version(doc.name + ':0')[:-2] != self.plan['doc_name']:
            raise Exception('Refusing to run: the active document is %r, not %r' % (doc.name, self.plan['doc_name']))
        df = doc.dataFile
        if df is None:
            raise Exception('Refusing to run: the active document has never been saved')
        if self.plan.get('project') and df.parentProject.name != self.plan['project']:
            raise Exception('Refusing to run: the active document is not in project %r' % self.plan['project'])
        design = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
        if design is None:
            raise Exception('Refusing to run: the active document has no design')
        self.doc, self.df, self.design = doc, df, design
        return doc

    # ---------- scan ----------
    def body_info(self, b):
        pp = b.physicalProperties
        mat = b.material
        return {
            'name': b.name,
            'material': mat.name if mat else None,
            'density_g_per_cm3': pp.density * 1000.0,
            'mass_g': pp.mass * 1000.0,
            'volume_mm3': pp.volume * 1000.0,
            'area_mm2': pp.area * 100.0,
            'com_mm': mm3(pp.centerOfMass),
            'faces': b.faces.count,
            'hidden': not b.isLightBulbOn,
        }

    def comp_numbers(self, comp, solids):
        mm = self.app.measureManager
        lo, hi = [1e99] * 3, [-1e99] * 3
        vol = mass = area = 0.0
        com = [0.0, 0.0, 0.0]
        faces = 0
        bodies = []
        for b in solids:
            info = self.body_info(b)
            bodies.append(info)
            ob = mm.getOrientedBoundingBox(b, adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 1, 0))
            c = mm3(ob.centerPoint)
            half = [ob.length * 5.0, ob.width * 5.0, ob.height * 5.0]
            for k in range(3):
                lo[k] = min(lo[k], c[k] - half[k])
                hi[k] = max(hi[k], c[k] + half[k])
            vol += info['volume_mm3']
            mass += info['mass_g']
            area += info['area_mm2']
            faces += info['faces']
            w = info['mass_g'] if info['mass_g'] > 0 else info['volume_mm3']
            for k in range(3):
                com[k] += info['com_mm'][k] * w
        wsum = mass if mass > 0 else vol
        com = [c / wsum for c in com] if wsum > 0 else [0.0, 0.0, 0.0]
        src = {'volume_mm3': vol, 'bbox_min_mm': lo, 'bbox_max_mm': hi, 'face_count': faces, 'com_mm': com,
               'mass_g': mass, 'area_mm2': area}
        fp_data = [[b['name'], b['material'], _r(b['volume_mm3'], 3), _r(b['area_mm2'], 3), b['faces']] for b in bodies]
        fp_data.append([_r(x, 3) for x in lo + hi])
        fingerprint = hashlib.sha256(json.dumps(fp_data, sort_keys=True).encode()).hexdigest()[:16]
        return bodies, src, fingerprint

    def doc_record(self, key, df, version, is_root, reference=None):
        rec = {'key': key, 'name': df.name, 'version': version, 'latest_version': df.latestVersionNumber,
               'saved_at': iso(getattr(df, 'dateModified', None)), 'fusion_id': df.id, 'is_root': is_root}
        if reference is not None:
            rec['out_of_date'] = bool(reference.isOutOfDate)
        return rec

    def scan(self):
        t0 = time.time()
        design, root = self.design, self.design.rootComponent
        issues = []
        docs = [self.doc_record('root', self.df, self.df.versionNumber, True)]
        doc_keys = {self.df.id: 'root'}
        comps = {}  # fusion component id -> record
        comp_order = []
        occs = []
        by_path = {}  # Fusion fullPathName -> our occurrence id

        def comp_key(comp):
            return comp.id

        def visit(occ, parent_id, parent_doc):
            name = strip_version(occ.name)
            oid = name if parent_id is None else parent_id + '+' + name
            doc_key = parent_doc
            if occ.isReferencedComponent:
                ref = occ.documentReference
                rdf = ref.dataFile
                k = doc_keys.get(rdf.id)
                if k is None:
                    k = 'doc%d' % len(docs)
                    doc_keys[rdf.id] = k
                    docs.append(self.doc_record(k, rdf, ref.version, False, ref))
                    if ref.isOutOfDate:
                        issues.append({'code': 'linked_out_of_date', 'message': 'linked document %r: v%s used, v%s is the latest' % (rdf.name, ref.version, rdf.latestVersionNumber), 'occurrence': oid})
                doc_key = k
            comp = occ.component
            ck = comp_key(comp)
            if ck not in comps:
                solids = [b for b in comp.bRepBodies if b.isSolid]
                others = [b for b in comp.bRepBodies if not b.isSolid]
                rec = {'key': ck, 'name': comp.name, 'part_number_text': comp.partNumber if hasattr(comp, 'partNumber') else None,
                       'description': comp.description or None if hasattr(comp, 'description') else None,
                       'document': doc_key, 'linked': doc_key != 'root', 'bodies': [], 'source': None,
                       'fingerprint': None, 'children': comp.occurrences.count, 'mesh_bodies': comp.meshBodies.count}
                if solids:
                    rec['bodies'], rec['source'], rec['fingerprint'] = self.comp_numbers(comp, solids)
                    if comp.occurrences.count:
                        issues.append({'code': 'bodies_and_children', 'message': 'component has its own bodies and sub-components; its STEP holds both', 'component': ck})
                if others:
                    issues.append({'code': 'surface_bodies', 'message': '%d non-solid bodies not imported' % len(others), 'component': ck})
                if comp.meshBodies.count:
                    issues.append({'code': 'mesh_bodies', 'message': '%d mesh bodies not imported' % comp.meshBodies.count, 'component': ck})
                comps[ck] = rec
                comp_order.append(ck)
            occs.append({'id': oid, 'name': name, 'fusion_name': occ.name, 'component': ck, 'parent': parent_id,
                         'placement_fusion_mm': mat_mm(occ.transform2), 'light_bulb_on': occ.isLightBulbOn,
                         'visible': occ.isVisible, 'grounded': occ.isGrounded, 'referenced': occ.isReferencedComponent,
                         'suppressed': bool(getattr(occ, 'isSuppressed', False))})
            by_path[occ.fullPathName] = oid
            for i in range(occ.childOccurrences.count):
                visit(occ.childOccurrences.item(i), oid, doc_key)

        for i in range(root.occurrences.count):
            visit(root.occurrences.item(i), None, 'root')
        root_solids = [b for b in root.bRepBodies if b.isSolid]
        if root_solids:
            issues.append({'code': 'root_bodies', 'message': '%d solid bodies sit in the root component and are not imported' % len(root_solids)})

        # ids: slug of the name, made unique in order of first use
        used = {}
        for ck in comp_order:
            base = slug(comps[ck]['name'])
            n = used.get(base, 0)
            used[base] = n + 1
            comps[ck]['id'] = base if n == 0 else '%s-%d' % (base, n + 1)

        joints = []
        seen_names = {}
        for kind, coll in (('joint', root.allJoints), ('as_built', root.allAsBuiltJoints)):
            for j in coll:
                joints.append(self.joint_info(j, kind, by_path, issues))
        for jr in joints:
            seen_names[jr['name']] = seen_names.get(jr['name'], 0) + 1
        for jr in joints:
            if seen_names[jr['name']] > 1 and jr.get('context'):
                jr['name'] = jr['context'] + '+' + jr['name']
        groups = []
        for g in root.allRigidGroups:
            members = []
            for o in g.occurrences:
                p = by_path.get(o.fullPathName)
                if p is None:
                    issues.append({'code': 'rigid_group_unknown_occurrence', 'message': 'rigid group %r names an occurrence the scan did not see' % g.name})
                    continue
                members.append(p)
                if g.includeChildren:
                    members.extend(x['id'] for x in occs if x['id'].startswith(p + '+'))
            ctx = g.assemblyContext
            groups.append({'name': g.name, 'context': by_path.get(ctx.fullPathName) if ctx else None,
                           'occurrences': members, 'include_children': g.includeChildren,
                           'suppressed': bool(getattr(g, 'isSuppressed', False))})
        tv = design.namedViews.topNamedView.camera
        up = [tv.eye.x - tv.target.x, tv.eye.y - tv.target.y, tv.eye.z - tv.target.z]
        n = math.sqrt(sum(u * u for u in up)) or 1.0
        prefs = self.app.preferences
        scan = {
            'format': SCAN_FORMAT, 'format_version': SCAN_VERSION,
            'scanned_at': iso(time.time()),
            'fusion_version': self.app.version,
            'document': {'name': self.doc.name, 'version': self.df.versionNumber, 'modified': self.doc.isModified},
            'root_component': root.name,
            'up_vector': [u / n for u in up],
            'default_material_preference': prefs.materialPreferences.defaultMaterial.name if prefs.materialPreferences.defaultMaterial else None,
            'root_material': root.material.name if root.material else None,
            'documents': docs,
            'components': [comps[k] for k in comp_order],
            'occurrences': occs,
            'joints': joints,
            'rigid_groups': groups,
            'issues': issues,
            'scan_time_s': time.time() - t0,
        }
        return scan

    def joint_info(self, j, kind, by_path, issues):
        jm = j.jointMotion
        jt = jm.jointType
        T = adsk.fusion.JointTypes
        names = {T.RigidJointType: 'rigid', T.RevoluteJointType: 'revolute', T.SliderJointType: 'slider',
                 T.CylindricalJointType: 'cylindrical', T.PinSlotJointType: 'pin_slot', T.PlanarJointType: 'planar',
                 T.BallJointType: 'ball'}
        if kind == 'as_built':
            geo = j.geometry
        else:
            geo = j.geometryOrOriginTwo
            if geo is not None and not hasattr(geo, 'origin') and hasattr(geo, 'geometry'):
                geo = geo.geometry  # a JointOrigin
        origin = mm3(geo.origin) if geo is not None else None

        def side(o):
            if o is None:
                return None
            return by_path.get(o.fullPathName, '?' + o.fullPathName)

        def lim(l, scale):
            if l is None:
                return [None, None]
            lo = l.minimumValue * scale if l.isMinimumValueEnabled else None
            hi = l.maximumValue * scale if l.isMaximumValueEnabled else None
            return [lo, hi]

        D = 180.0 / math.pi
        dofs = []

        def rot(name, axis, value, limits):
            lo, hi = lim(limits, D)
            dofs.append({'kind': 'rotate', 'name': name, 'axis': vec(axis), 'origin_mm': origin, 'value_deg': value * D,
                         'min_deg': lo, 'max_deg': hi})

        def slide(name, axis, value, limits):
            lo, hi = lim(limits, 10.0)
            dofs.append({'kind': 'slide', 'name': name, 'axis': vec(axis), 'value_mm': value * 10.0, 'min_mm': lo, 'max_mm': hi})

        tname = names.get(jt, 'unknown')
        if tname == 'revolute':
            rot('rotation', jm.rotationAxisVector, jm.rotationValue, jm.rotationLimits)
        elif tname == 'slider':
            slide('slide', jm.slideDirectionVector, jm.slideValue, jm.slideLimits)
        elif tname == 'cylindrical':
            rot('rotation', jm.rotationAxisVector, jm.rotationValue, jm.rotationLimits)
            slide('slide', jm.rotationAxisVector, jm.slideValue, jm.slideLimits)
        elif tname == 'pin_slot':
            rot('rotation', jm.rotationAxisVector, jm.rotationValue, jm.rotationLimits)
            slide('slide', jm.slideDirectionVector, jm.slideValue, jm.slideLimits)
        elif tname == 'planar':
            slide('primary', jm.primarySlideDirectionVector, jm.primarySlideValue, jm.primarySlideLimits)
            slide('secondary', jm.secondarySlideDirectionVector, jm.secondarySlideValue, jm.secondarySlideLimits)
            rot('rotation', jm.normalDirectionVector, jm.rotationValue, jm.rotationLimits)
        elif tname == 'ball':
            rot('pitch', jm.pitchDirectionVector, jm.pitchValue, jm.pitchLimits)
            rot('yaw', jm.yawDirectionVector, jm.yawValue, jm.yawLimits)
            rot('roll', jm.rollDirectionVector, jm.rollValue, jm.rollLimits)
        ctx = j.assemblyContext
        rec = {'name': j.name, 'kind': kind, 'type': tname,
               'occurrence_one': side(j.occurrenceOne), 'occurrence_two': side(j.occurrenceTwo),
               'origin_mm': origin, 'dofs': dofs,
               'suppressed': bool(j.isSuppressed), 'locked': bool(getattr(j, 'isLocked', False)),
               'healthy': j.healthState == adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState if hasattr(j, 'healthState') else None,
               'context': by_path.get(ctx.fullPathName) if ctx else None}
        if tname != 'rigid' and origin is None:
            issues.append({'code': 'joint_without_geometry', 'message': 'joint has no geometry to read its origin from', 'joint': j.name})
        return rec

    # ---------- export ----------
    def components_by_key(self):
        out = {}
        for c in self.design.allComponents:
            out[c.id] = c
        return out

    def export(self, scan, t_start):
        out = self.plan['out_dir']
        parts = os.path.join(out, 'parts')
        os.makedirs(parts, exist_ok=True)
        state_path = os.path.join(out, 'fusion', 'export-state.json')
        state = json.load(open(state_path)) if os.path.isfile(state_path) else {}
        prev = self.previous_index()
        cmap = None
        em = self.design.exportManager
        done = exported = reused = 0
        reused_names, exported_names = [], []
        remaining = []
        budget = self.plan.get('budget_s', 40.0)
        todo = [c for c in scan['components'] if c['bodies']]
        doc_versions = {d['key']: d['version'] for d in scan['documents']}
        doc_names = {d['key']: d['name'] for d in scan['documents']}
        for c in todo:
            path = os.path.join(parts, c['id'] + '.step')
            if state.get(c['id']) == c['fingerprint'] and os.path.isfile(path):
                done += 1
                continue
            p = prev.get(c['key'])
            if p is not None:
                same_version = p['doc_name'] == doc_names[c['document']] and p['doc_version'] == doc_versions[c['document']]
                if (same_version or p['fingerprint'] == c['fingerprint']) and os.path.isfile(p['step']):
                    shutil.copyfile(p['step'], path)
                    state[c['id']] = c['fingerprint']
                    reused += 1
                    reused_names.append(c['id'])
                    continue
            if time.time() - t_start > budget:
                remaining.append(c['id'])
                continue
            if cmap is None:
                cmap = self.components_by_key()
            comp = cmap.get(c['key'])
            if comp is None:
                raise Exception('component %r disappeared since the scan' % c['name'])
            tmp = path + '.part'
            opts = em.createSTEPExportOptions(tmp, comp)
            if not em.execute(opts):
                raise Exception('STEP export failed for component %r' % c['name'])
            os.replace(tmp, path)
            state[c['id']] = c['fingerprint']
            exported += 1
            exported_names.append(c['id'])
            json.dump(state, open(state_path, 'w'))
        json.dump(state, open(state_path, 'w'))
        return {'exported': exported, 'reused': reused, 'already_done': done, 'remaining': len(remaining),
                'exported_ids': exported_names, 'reused_ids': reused_names, 'remaining_ids': remaining[:20]}

    def previous_index(self):
        """{fusion component key: {fingerprint, doc_name, doc_version, step}} from a previous import."""
        pdir = self.plan.get('previous')
        if not pdir:
            return {}
        sp = os.path.join(pdir, 'fusion', 'scan.json')
        if not os.path.isfile(sp):
            raise Exception('previous import has no fusion/scan.json: %s' % pdir)
        ps = json.load(open(sp))
        dn = {d['key']: (d['name'], d['version']) for d in ps['documents']}
        out = {}
        for c in ps['components']:
            if not c['bodies']:
                continue
            name, ver = dn[c['document']]
            out[c['key']] = {'fingerprint': c['fingerprint'], 'doc_name': name, 'doc_version': ver,
                             'step': os.path.join(pdir, 'parts', c['id'] + '.step')}
        return out

    # ---------- main ----------
    def run(self):
        t0 = time.time()
        self.guard()
        out = self.plan['out_dir']
        fdir = os.path.join(out, 'fusion')
        os.makedirs(fdir, exist_ok=True)
        scan_path = os.path.join(fdir, 'scan.json')
        fresh = False
        if os.path.isfile(scan_path):
            scan = json.load(open(scan_path))
            d = scan['document']
            if d['version'] != self.df.versionNumber or self.doc.isModified != d['modified'] or self.doc.isModified:
                raise Exception('Refusing to continue: the document changed since the scan in %s (v%s then, v%s now, modified %s); '
                                'start a new import folder' % (scan_path, d['version'], self.df.versionNumber, self.doc.isModified))
        else:
            if self.doc.isModified and not self.plan.get('allow_modified'):
                raise Exception('Refusing to run: the document has unsaved changes; the import reads the saved state')
            scan = self.scan()
            tmp = scan_path + '.part'
            json.dump(scan, open(tmp, 'w'), indent=1)
            os.replace(tmp, scan_path)
            fresh = True
        t_scan = time.time() - t0
        res = self.export(scan, t0)
        out_json = {'ok': True, 'document': scan['document']['name'], 'version': scan['document']['version'],
                    'scanned_now': fresh, 'components': len(scan['components']),
                    'with_bodies': sum(1 for c in scan['components'] if c['bodies']),
                    'occurrences': len(scan['occurrences']), 'joints': len(scan['joints']),
                    'issues': len(scan['issues']), 'time_s': {'scan': t_scan, 'total': time.time() - t0}}
        out_json.update(res)
        print('JIG_IMPORT ' + json.dumps(out_json, separators=(',', ':')))
