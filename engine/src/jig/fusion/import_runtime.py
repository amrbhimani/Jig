# ruff: noqa
"""Runs inside Autodesk Fusion, read-only (`readOnly: true`) except the hidden pass below. `jig fusion-import-script` appends a
PLAN and a run() entry point to this file's text.

Each run:
1. asserts the active document is the saved document named in the plan (and, if the plan names
   one, that it lives in the named project); nothing is modified, saved or closed;
2. on the first run, reads the whole design (assembly tree, placements, visibility, linked
   documents and versions, bodies with Fusion's own numbers, joints, as-built joints, rigid
   groups, up axis) and writes <out>/fusion/scan.json; later runs check the document has not
   changed since that scan (same version, not modified) and refuse to mix two states;
3. writes one STEP file per unique component with solid bodies, <out>/parts/<id>.step, in the
   component's own frame (a part document, whose bodies sit in the root component with no
   occurrences, is one component placed once at the origin), until the plan's time budget is spent; a component whose STEP already
   exists with the same fingerprint is skipped, and with `previous` set, an unchanged component
   (same document version or same fingerprint) is copied from the previous snapshot instead of
   exported. Run the same script again until it reports remaining == 0;
4. prints one line: JIG_IMPORT {json}.

Fusion's STEP export leaves out hidden geometry: a component none of whose occurrences is visible
(or whose own bodies are hidden) exports an empty or partial file. The read-only runs write those
components as triangle meshes instead: one binary STL per solid body (STL export takes a single
body and writes it whether shown or not), within the plan's mesh_deviation_mm (default 0.02) of
the true surface. `prepare` makes a closed solid of each and marks the part mesh-only.

The hidden pass (mode 'hidden', readOnly: false) is for the sandbox or copies only, never for a
team's own document: for each hidden component it adds a temporary component under the root
holding copies of the bodies, exports that as STEP, and raises JIG_ROLLBACK so Fusion undoes the
changes. It never saves. Fusion would still mark the document modified, and autosave would then
write a recovery file whose dialog blocks every MCP call (decision 007), so the hidden pass refuses
to start while any open document has unsaved changes (no_modified_open) and closes the document
without saving when it ends, on JIG_ROLLBACK or any other error (close_doc; both from
guard_runtime.py, pasted after this file).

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
        self.t0 = time.time()
        self.log_path = None
        self.changes = []

    def log(self, msg):
        """Progress goes to <out>/fusion/progress.log as it happens: a run cut off by the MCP's
        time limit still shows how far it got."""
        if self.log_path is None:
            return
        with open(self.log_path, 'a', encoding='utf-8') as f:
            f.write('%8.3f %s\n' % (time.time() - self.t0, msg))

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
        parts, f = [], df.parentFolder
        while f is not None and not f.isRoot:
            parts.append(f.name)
            f = f.parentFolder
        path = '/'.join(reversed(parts))
        if self.plan.get('folder') and path != self.plan['folder']:
            raise Exception('Refusing to run: the active document is in folder %r, not %r' % (path, self.plan['folder']))
        if self.plan.get('mode') == 'hidden':
            self.hidden_pass_allowed(df, list(reversed(parts)))
        design = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
        if design is None:
            raise Exception('Refusing to run: the active document has no design')
        self.doc, self.df, self.design = doc, df, design
        return doc

    def hidden_pass_allowed(self, df, folder):
        """The hidden pass changes the document (unhides, then rolls back): only a document in the
        Jig work folder (the sandbox, or the robot copy and work folder on a team machine), never a
        team's own document. Refuses before anything changes, leaving the document open as it was."""
        why = ('the hidden pass changes the document, so it runs only on a document in the Jig work folder '
               '(the sandbox, or the robot copy); for a team\'s own document use the read pass, which writes hidden '
               'parts as meshes')
        try:
            t = load_target(self.plan)
        except Exception as e:
            raise Exception('Refusing to run the hidden pass: %s (%s)' % (e, why))
        hub = self.app.data.activeHub
        if t['hub'] is not None and (hub is None or hub.name != t['hub']):
            raise Exception('Refusing to run the hidden pass: the active hub is not the sandbox hub (%s)' % why)
        if df.parentProject.name != t['project'] or df.parentProject.name == t.get('read_only_project'):
            raise Exception('Refusing to run the hidden pass: the document is not in the Jig project (%s)' % why)
        try:
            check_document(t, folder, self.plan['doc_name'])
        except TargetError as e:
            raise Exception('Refusing to run the hidden pass: %s (%s)' % (e, why))

    # ---------- scan ----------
    def body_info(self, b):
        # BRepBody.physicalProperties is low accuracy (0.1 % off on freeform parts, centres of mass
        # 0.3 mm off on screws); very high matches an exact recomputation.
        pp = b.getPhysicalProperties(adsk.fusion.CalculationAccuracy.VeryHighCalculationAccuracy)
        mat = b.material
        info = {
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
        if pp.volume <= 0 and b.volume > 0:
            # Seen in Fusion 2707: physical properties of a closed solid give volume, mass and area 0
            # at every accuracy while BRepBody.volume is right. Use that, and mark the body: Fusion's
            # own mass totals leave it out, and its centre of mass is unknown.
            info.update({'volume_mm3': b.volume * 1000.0, 'mass_g': pp.density * b.volume * 1000.0,
                         'area_mm2': b.area * 100.0, 'com_mm': None, 'physical_properties_failed': True})
        return info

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
            bc = info['com_mm'] if info['com_mm'] is not None else c  # unknown: its box centre
            for k in range(3):
                com[k] += bc[k] * w
        wsum = mass if mass > 0 else vol
        com = [c / wsum for c in com] if wsum > 0 else [0.0, 0.0, 0.0]
        src = {'volume_mm3': vol, 'bbox_min_mm': lo, 'bbox_max_mm': hi, 'face_count': faces, 'com_mm': com,
               'mass_g': mass, 'area_mm2': area}
        fp_data = [[b['name'], b['material'], _r(b['volume_mm3'], 3), _r(b['area_mm2'], 3), b['faces']] for b in bodies]
        fp_data.append([_r(x, 3) for x in lo + hi])
        fingerprint = hashlib.sha256(json.dumps(fp_data, sort_keys=True).encode()).hexdigest()[:16]
        return bodies, src, fingerprint

    def doc_record(self, key, df, version, is_root, reference=None):
        self.log('document record ' + key)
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
        seen_ids = set()
        self.ambiguous_paths = set()  # full paths two occurrences share (same name, different documents)

        comp_key = component_key

        self.log('scan: start')

        def visit(occ, parent_id, parent_doc):
            name = strip_version(occ.name)
            oid = name if parent_id is None else parent_id + '+' + name
            if oid in seen_ids:
                # Fusion lets two siblings share a name when they come from different documents
                # that share a name; the second (third, ...) gets ~2 (~3, ...).
                k = 2
                while '%s~%d' % (oid, k) in seen_ids:
                    k += 1
                issues.append({'code': 'occurrence_name_repeated', 'message': 'two sibling occurrences are both named %r in Fusion; this one is %r here' % (occ.name, '%s~%d' % (name, k)), 'occurrence': '%s~%d' % (oid, k)})
                oid = '%s~%d' % (oid, k)
            seen_ids.add(oid)
            doc_key = parent_doc
            if occ.isReferencedComponent:
                rdf, version, out_of_date, nested = linked_document(occ)
                k = doc_keys.get(rdf.id)
                if k is None:
                    k = 'doc%d' % len(docs)
                    doc_keys[rdf.id] = k
                    rec = self.doc_record(k, rdf, version, False)
                    rec['out_of_date'] = out_of_date
                    rec['nested'] = nested
                    docs.append(rec)
                    if out_of_date:
                        issues.append({'code': 'linked_out_of_date', 'message': out_of_date_message(rdf.name, version, rdf.latestVersionNumber), 'occurrence': oid})
                doc_key = k
            comp = occ.component
            ck = comp_key(comp)
            if ck not in comps:
                solids = [b for b in comp.bRepBodies if b.isSolid]
                others = [b for b in comp.bRepBodies if not b.isSolid]
                # partNumber and description cost about 0.5 s each per component (Fusion 2707), so
                # they are read only on request; part numbers are parsed from names anyway.
                props = self.plan.get('read_properties')
                rec = {'key': ck, 'name': comp.name, 'part_number_text': (comp.partNumber or None) if props else None,
                       'description': (comp.description or None) if props else None,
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
            self.log('occurrence ' + oid)
            occs.append({'id': oid, 'name': name, 'fusion_name': occ.name, 'component': ck, 'parent': parent_id,
                         'placement_fusion_mm': mat_mm(occ.transform2), 'light_bulb_on': occ.isLightBulbOn,
                         'visible': occ.isVisible, 'grounded': occ.isGrounded, 'referenced': occ.isReferencedComponent,
                         'suppressed': bool(getattr(occ, 'isSuppressed', False))})
            if occ.fullPathName in by_path:
                self.ambiguous_paths.add(occ.fullPathName)
            else:
                by_path[occ.fullPathName] = oid
            for i in range(occ.childOccurrences.count):
                visit(occ.childOccurrences.item(i), oid, doc_key)

        for i in range(root.occurrences.count):
            visit(root.occurrences.item(i), None, 'root')
        root_solids = [b for b in root.bRepBodies if b.isSolid]
        if root_solids and root.occurrences.count == 0:
            # A part document: its bodies sit in the root component and there are no occurrences.
            # The root becomes the one component, placed once at the origin.
            ck = comp_key(root)
            rec = {'key': ck, 'name': root.name, 'part_number_text': None, 'description': None, 'document': 'root',
                   'linked': False, 'bodies': [], 'source': None, 'fingerprint': None, 'children': 0,
                   'mesh_bodies': root.meshBodies.count, 'root': True}
            rec['bodies'], rec['source'], rec['fingerprint'] = self.comp_numbers(root, root_solids)
            comps[ck] = rec
            comp_order.append(ck)
            name = strip_version(root.name)
            occs.append({'id': name, 'name': name, 'fusion_name': root.name, 'component': ck, 'parent': None,
                         'placement_fusion_mm': mat_mm(adsk.core.Matrix3D.create()), 'light_bulb_on': True,
                         'visible': True, 'grounded': True, 'referenced': False, 'suppressed': False, 'root': True})
            issues.append({'code': 'part_document', 'message': 'a part document: its %d solid bodies in the root component are imported as one part placed at the origin' % len(root_solids)})
        elif root_solids:
            issues.append({'code': 'root_bodies', 'message': '%d solid bodies sit in the root component and are not imported' % len(root_solids)})

        # ids: slug of the name, made unique in order of first use
        for ck, cid in zip(comp_order, unique_ids([comps[ck]['name'] for ck in comp_order])):
            comps[ck]['id'] = cid

        self.log('scan: %d occurrences, %d components' % (len(occs), len(comps)))
        joints = []
        seen_names = {}
        for kind, coll in (('joint', root.allJoints), ('as_built', root.allAsBuiltJoints)):
            for j in coll:
                self.log('joint ' + j.name)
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
            # Fusion's API does not say whether the group was made with "include children"; the
            # snapshot moves children with their parent anyway unless they have a joint of their own.
            ctx = g.assemblyContext
            groups.append({'name': g.name, 'context': by_path.get(ctx.fullPathName) if ctx else None,
                           'occurrences': members, 'include_children': getattr(g, 'includeChildren', None),
                           'suppressed': bool(getattr(g, 'isSuppressed', False))})
        self.log('scan: rigid groups done')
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
        JT = adsk.fusion.JointTypes
        names = {JT.RigidJointType: 'rigid', JT.RevoluteJointType: 'revolute', JT.SliderJointType: 'slider',
                 JT.CylindricalJointType: 'cylindrical', JT.PinSlotJointType: 'pin_slot', JT.PlanarJointType: 'planar',
                 JT.BallJointType: 'ball'}
        # Read through the assembly (proxy), a joint's origin and JointMotion's axis vectors are in
        # the robot's frame, also for joints inside sub-assemblies and linked documents; the motion
        # check against Fusion confirms the vectors are the directions Fusion moves parts along.
        # JointGeometry's own axis vectors are not used: Fusion 2707 returns the identity triad.
        # An as-built joint inside a linked document comes back unproxied: its occurrences carry no
        # context path and its geometry and vectors are in the linked document's frame, so they are
        # moved into the robot through the joint's context occurrence.
        ctx = j.assemblyContext
        if kind == 'as_built':
            geo = j.geometry
        else:
            geo = j.geometryOrOriginTwo
            if geo is not None and not hasattr(geo, 'origin') and hasattr(geo, 'geometry'):
                geo = geo.geometry  # a JointOrigin
        one, two = j.occurrenceOne, j.occurrenceTwo
        native = ctx is not None and any(o is not None and o.assemblyContext is None for o in (one, two))
        T = ctx.transform2 if native else None

        def pt(p):
            if T is not None:
                p = p.copy()
                p.transformBy(T)
            return mm3(p)

        def vec_w(v):
            if T is not None:
                v = v.copy()
                v.transformBy(T)
            return vec(v)

        origin = pt(geo.origin) if geo is not None else None

        def side(o):
            if o is None:
                return None
            path = o.fullPathName
            if native and o.assemblyContext is None:
                path = ctx.fullPathName + '+' + path
            if path in self.ambiguous_paths:
                issues.append({'code': 'joint_side_ambiguous', 'message': 'joint %r names %r, which two occurrences share in Fusion; the first was taken' % (j.name, path), 'joint': j.name})
            return by_path.get(path, '?' + path)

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
            dofs.append({'kind': 'rotate', 'name': name, 'axis': vec_w(axis), 'origin_mm': origin, 'value_deg': value * D,
                         'min_deg': lo, 'max_deg': hi})

        def slide(name, axis, value, limits):
            lo, hi = lim(limits, 10.0)
            dofs.append({'kind': 'slide', 'name': name, 'axis': vec_w(axis), 'value_mm': value * 10.0, 'min_mm': lo, 'max_mm': hi})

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
        rec = {'name': j.name, 'kind': kind, 'type': tname, 'from_linked_frame': native,
               'occurrence_one': side(one), 'occurrence_two': side(two),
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
            out[component_key(c)] = c
        return out

    def export(self, scan, t_start):
        out = self.plan['out_dir']
        parts = os.path.join(out, 'parts')
        os.makedirs(parts, exist_ok=True)
        state_path = os.path.join(out, 'fusion', 'export-state.json')
        state = json.load(open(state_path, encoding='utf-8')) if os.path.isfile(state_path) else {}
        prev = self.previous_index()
        cmap = None
        em = self.design.exportManager
        done = exported = reused = meshed = 0
        reused_names, exported_names = [], []
        remaining = []
        budget = self.plan.get('budget_s', 40.0)
        hidden = set(needs_unhide(scan))
        hidden_mode = self.plan.get('mode') == 'hidden'
        hidden_remaining = []
        doc_versions = {d['key']: d['version'] for d in scan['documents']}
        doc_names = {d['key']: d['name'] for d in scan['documents']}
        for c in scan['components']:
            if not c['bodies']:
                continue
            is_hidden = c['key'] in hidden
            if hidden_mode and not is_hidden:
                continue
            # Hidden parts: Fusion's STEP export leaves hidden geometry out, so the read pass writes
            # each solid body as an STL instead (exports a body as it is, hidden or not, and changes
            # nothing). The hidden pass (sandbox or copies only) writes them exactly instead.
            as_mesh = is_hidden and not hidden_mode
            if as_mesh and self.plan.get('hidden_parts', 'mesh') == 'skip':
                hidden_remaining.append(c['id'])
                continue
            files = part_files(parts, c, as_mesh)
            tag = ('mesh:' if as_mesh else '') + c['fingerprint']
            if state.get(c['id']) == tag and all(os.path.isfile(f) for f in files):
                done += 1
                continue
            mesh_files = part_files(parts, c, True)
            if not as_mesh and state.get(c['id']) == 'mesh:' + c['fingerprint'] and all(os.path.isfile(f) for f in mesh_files):
                done += 1  # an earlier run fell back to a mesh (its STEP came out empty)
                continue
            # Unchanged since the previous import: same document version, or the same numbers
            # (fingerprint) when the document was saved again for another part's sake.
            p = prev.get(c['key'])
            if p is not None and p['as_mesh'] == as_mesh:
                same_version = p['doc_name'] == doc_names[c['document']] and p['doc_version'] == doc_versions[c['document']]
                if (same_version or p['fingerprint'] == c['fingerprint']) and all(os.path.isfile(f) for f in p['files']):
                    for src, dst in zip(p['files'], files):
                        shutil.copyfile(src, dst)
                    state[c['id']] = tag
                    reused += 1
                    reused_names.append(c['id'])
                    continue
            if time.time() - t_start > budget:
                remaining.append(c['id'])
                continue
            if cmap is None:
                cmap = self.components_by_key()
            self.log('export ' + c['id'])
            comp = cmap.get(c['key'])
            if comp is None:
                raise Exception('component %r disappeared since the scan' % c['name'])
            if as_mesh:
                self.export_mesh(c, comp, em, files)
                meshed += 1
            else:
                path = files[0]
                tmp = os.path.join(parts, c['id'] + '.partial.step')  # Fusion adds .stp to any other extension
                if hidden_mode:
                    self.export_copy(c, comp, em, tmp)
                else:
                    opts = em.createSTEPExportOptions(tmp, comp)
                    if not em.execute(opts):
                        raise Exception('STEP export failed for component %r' % c['name'])
                if step_has_solid(tmp):
                    os.replace(tmp, path)
                else:
                    # Fusion wrote a STEP with no solid in it (seen for some mirrored components):
                    # fall back to the bodies as meshes, which STL export does write.
                    os.remove(tmp)
                    self.log('step empty, meshing ' + c['id'])
                    as_mesh = True
                    files = part_files(parts, c, True)
                    tag = 'mesh:' + c['fingerprint']
                    self.export_mesh(c, comp, em, files)
                    meshed += 1
            state[c['id']] = tag
            exported += 1
            exported_names.append(c['id'])
            json.dump(state, open(state_path, 'w', encoding='utf-8'))
        json.dump(state, open(state_path, 'w', encoding='utf-8'))
        return {'exported': exported, 'meshed': meshed, 'reused': reused, 'already_done': done, 'remaining': len(remaining),
                'exported_ids': exported_names, 'reused_ids': reused_names, 'remaining_ids': remaining[:20],
                'hidden_total': len(hidden), 'hidden_remaining': len(hidden_remaining),
                'hidden_remaining_ids': hidden_remaining[:20]}

    def export_mesh(self, c, comp, em, files):
        """A hidden part, read-only: one binary STL per solid body, in the component's frame, mm,
        within plan['mesh_deviation_mm'] of the true surface. STL export takes a single body and
        writes it whether or not it is shown; nothing in the document changes."""
        solids = [b for b in comp.bRepBodies if b.isSolid]
        if len(solids) != len(files):
            raise Exception('component %r has %d solid bodies, the scan saw %d' % (c['name'], len(solids), len(files)))
        dev_cm = self.plan.get('mesh_deviation_mm', 0.02) / 10.0
        for b, path in zip(solids, files):
            tmp = path[:-4] + '.partial.stl'
            o = em.createSTLExportOptions(b, tmp)
            o.isBinaryFormat = True
            o.unitType = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
            o.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementCustom
            o.surfaceDeviation = dev_cm
            o.normalDeviation = 10.0  # degrees, unlike the rest of the API (radians(10) gave 26x the triangles)
            if not em.execute(o):
                raise Exception('STL export failed for body %r of component %r' % (b.name, c['name']))
            os.replace(tmp, path)

    def export_copy(self, c, comp, em, tmp):
        """Hidden pass only. Fusion's STEP export leaves hidden geometry out, and a hide set inside a
        linked document cannot be undone from the assembly, so the pass copies the component's solid
        bodies (in the component's own frame) into a new temporary component under the root and
        exports that. The run ends in JIG_ROLLBACK, which removes the temporary component."""
        tbm = adsk.fusion.TemporaryBRepManager.get()
        root = self.design.rootComponent
        occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        tc = occ.component
        tc.name = comp.name
        parametric = self.design.designType == adsk.fusion.DesignTypes.ParametricDesignType
        bf = tc.features.baseFeatures.add() if parametric else None
        if bf:
            bf.startEdit()
        n = 0
        for b in comp.bRepBodies:
            if not b.isSolid:
                continue
            nb = tc.bRepBodies.add(tbm.copy(b), bf) if bf else tc.bRepBodies.add(tbm.copy(b))
            nb.name = b.name
            n += 1
        if bf:
            bf.finishEdit()
        self.changes.append('temporary component %r with copies of its %d solid bodies' % (comp.name, n))
        opts = em.createSTEPExportOptions(tmp, tc)
        if not em.execute(opts):
            raise Exception('STEP export failed for the copy of component %r' % c['name'])

    def previous_index(self):
        """{fusion component key: {fingerprint, doc_name, doc_version, as_mesh, files}} from a previous import."""
        pdir = self.plan.get('previous')
        if not pdir:
            return {}
        sp = os.path.join(pdir, 'fusion', 'scan.json')
        if not os.path.isfile(sp):
            raise Exception('previous import has no fusion/scan.json: %s' % pdir)
        ps = json.load(open(sp, encoding='utf-8'))
        pst = os.path.join(pdir, 'fusion', 'export-state.json')
        pstate = json.load(open(pst, encoding='utf-8')) if os.path.isfile(pst) else {}
        dn = {d['key']: (d['name'], d['version']) for d in ps['documents']}
        out = {}
        for c in ps['components']:
            if not c['bodies']:
                continue
            name, ver = dn[c['document']]
            as_mesh = str(pstate.get(c['id'], '')).startswith('mesh:')
            out[c['key']] = {'fingerprint': c['fingerprint'], 'doc_name': name, 'doc_version': ver, 'as_mesh': as_mesh,
                             'files': part_files(os.path.join(pdir, 'parts'), c, as_mesh)}
        return out

    # ---------- main ----------
    def run(self):
        if self.plan.get('mode') != 'hidden':
            return self.steps()
        no_modified_open(self.app)
        self.doc = None
        try:
            self.steps()
        except BaseException:
            close_doc(self.doc)  # never saved: closing without saving discards the temporary components
            raise

    def steps(self):
        t0 = time.time()
        self.guard()
        out = self.plan['out_dir']
        fdir = os.path.join(out, 'fusion')
        os.makedirs(fdir, exist_ok=True)
        self.log_path = os.path.join(fdir, 'progress.log')
        with open(os.path.join(fdir, 'plan.json'), 'w', encoding='utf-8') as f:
            json.dump(self.plan, f, indent=1)
        self.log('run: start, document v%s' % self.df.versionNumber)
        scan_path = os.path.join(fdir, 'scan.json')
        fresh = False
        if os.path.isfile(scan_path):
            scan = json.load(open(scan_path, encoding='utf-8'))
            d = scan['document']
            if d['version'] != self.df.versionNumber:
                raise Exception('Refusing to continue: the document changed since the scan in %s (v%s then, v%s now); '
                                'start a new import folder' % (scan_path, d['version'], self.df.versionNumber))
            if self.doc.isModified and not d['modified'] and self.plan.get('mode') != 'hidden' and not self.plan.get('allow_modified'):
                raise Exception('Refusing to continue: the document has unsaved changes since the scan in %s; close it '
                                'without saving, reopen it and run again' % scan_path)
        elif self.plan.get('mode') == 'hidden':
            raise Exception('Refusing to run: the hidden pass needs the scan of a read-only run first (%s)' % scan_path)
        else:
            if self.doc.isModified and not self.plan.get('allow_modified'):
                raise Exception('Refusing to run: the document has unsaved changes; the import reads the saved state')
            scan = self.scan()
            tmp = scan_path + '.part'
            json.dump(scan, open(tmp, 'w', encoding='utf-8'), indent=1)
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
        line = json.dumps(out_json, separators=(',', ':'))
        # A run longer than the MCP call's timeout keeps going in Fusion; this line says it finished.
        self.log('run: done ' + line)
        if self.plan.get('mode') == 'hidden':
            out_json['changes_rolled_back'] = self.changes
            line = json.dumps(out_json, separators=(',', ':'))
            with open(os.path.join(fdir, 'hidden-pass.json'), 'w', encoding='utf-8') as f:
                f.write(line)
            self.log('hidden pass: %d changes, rolling back and closing the document without saving' % len(self.changes))
            print('JIG_IMPORT ' + line)
            # Deliberate: an exception makes Fusion undo every change this script made.
            raise Exception('JIG_ROLLBACK: the hidden pass is done; this error undoes its %d changes. JIG_IMPORT %s'
                            % (len(self.changes), line))
        print('JIG_IMPORT ' + line)


def component_key(comp):
    """A component's key: its document's id and its own id. Component.id alone is not unique:
    Fusion keeps component ids when a document is copied, so a robot linking a document and its
    copies holds several different components with one id."""
    df = comp.parentDesign.parentDocument.dataFile
    return '%s#%s' % (df.id if df is not None else 'unsaved', comp.id)


def unique_ids(names):
    """Component ids: the slug of each name, with -2, -3 ... added on repeats, never equal to an id
    already given (a second "Roller" and a part named "Roller 2" must not both be roller-2)."""
    taken, out = set(), []
    for name in names:
        base = slug(name)
        cand, n = base, 1
        while cand in taken:
            n += 1
            cand = '%s-%d' % (base, n)
        taken.add(cand)
        out.append(cand)
    return out


def step_has_solid(path):
    """Whether a STEP file holds any solid (Fusion writes an empty one for geometry it skips)."""
    with open(path, 'rb') as f:
        data = f.read()
    return b'MANIFOLD_SOLID_BREP' in data or b'BREP_WITH_VOIDS' in data


def part_files(parts, c, as_mesh):
    """Where a part's geometry goes: <id>.step, or for a mesh-only part one STL per solid body."""
    if as_mesh:
        return [os.path.join(parts, '%s.b%d.stl' % (c['id'], i)) for i in range(len(c['bodies']))]
    return [os.path.join(parts, c['id'] + '.step')]


def out_of_date_message(name, used, latest):
    """Fusion marks a link out of date also when it is at its latest version but a document it
    links in turn is not."""
    if used == latest:
        return 'linked document %r is at its latest version (v%s), but Fusion marks it out of date: a document it links is out of date' % (name, used)
    return 'linked document %r: v%s used, v%s is the latest' % (name, used, latest)


def linked_document(occ):
    """The linked document an occurrence comes from: (data file, version used, out of date, nested).
    A link inside a linked document has no readable documentReference ("Cannot get
    allDocumentReferences of a non-top-level document", Fusion 2707); its component's design
    belongs to the linked document as loaded, whose data file is the version in use."""
    try:
        ref = occ.documentReference
    except RuntimeError:
        ref = None
    if ref is not None:
        return ref.dataFile, ref.version, bool(ref.isOutOfDate), False
    df = occ.component.parentDesign.parentDocument.dataFile
    return df, df.versionNumber, df.versionNumber != df.latestVersionNumber, True


def needs_unhide(scan):
    """Keys of components whose STEP export would lose geometry to hidden state: no visible
    occurrence, or a hidden solid body."""
    visible = set(o['component'] for o in scan['occurrences'] if o['visible'])
    out = []
    for c in scan['components']:
        if not c['bodies']:
            continue
        if c['key'] not in visible or any(b['hidden'] for b in c['bodies']):
            out.append(c['key'])
    return out
