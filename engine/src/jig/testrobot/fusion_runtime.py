# ruff: noqa
"""Runs inside Autodesk Fusion. `jig testrobot fusion-scripts` appends a PLAN and a run() entry point.

Builds (part of) the synthetic test robot as a real Fusion assembly in the sandbox project's
`test-robot` folder: components with solid bodies (built from the recipes with Fusion's own
modeller, one base feature per component), occurrences, linked inserts of other sandbox
documents, materials, hidden and grounded flags, joints with limits, as-built joints and rigid
groups. Every placement is checked against the plan before saving.

Stages (plan['stage']):
  'new'      create a NEW document, build everything in the plan, save it as plan['doc_name']
  'continue' the active document must be plan['doc_name'] in the test-robot folder; add the
             plan's remaining items and save a new version
  'change'   the active document must be plan['doc_name']; cut the plan's tool into one
             component's first body and save a new version (used to test re-import)
  'update'   the active document must be plan['doc_name']; update its out-of-date links, save

Every script asserts the sandbox hub, project and folder from jig-local.json before writing and
never touches a document outside that folder. It refuses to start while any open document has
unsaved changes, opens the document it needs, and closes it at the end: saved, or on any error
without saving (a modified document left open makes Fusion's autosave raise a recovery dialog that
blocks every MCP call). Do not catch exceptions: a failed script rolls back.
"""
import adsk.core, adsk.fusion, json, math, re, time

CM = 0.1
VERSION_SUFFIX = re.compile(r' v\d+$')


def no_modified_open(app):
    """Refuse to start while any open document has unsaved changes: Fusion's autosave would write a
    recovery file for it, and the recovery dialog that follows blocks every MCP call."""
    bad = [d.name for d in app.documents if d.isModified]
    if bad:
        raise Exception('Refusing to run: open documents with unsaved changes %r; close them first (without saving '
                        'if they are sandbox documents a failed script left behind)' % bad)


def close_doc(doc, saved=False):
    """Close a document this script made or opened. saved=True: it must have no unsaved changes."""
    if doc is None or not doc.isValid:
        return
    if saved and doc.isModified:
        doc.close(False)
        raise Exception('the document still had unsaved changes after the stage; closed without saving them')
    doc.close(False)


def P(xyz):
    return adsk.core.Point3D.create(xyz[0] * CM, xyz[1] * CM, xyz[2] * CM)


def V(xyz):
    return adsk.core.Vector3D.create(xyz[0], xyz[1], xyz[2])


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


class Builder(object):
    def __init__(self, plan):
        self.plan = plan
        self.app = adsk.core.Application.get()
        self.tb = adsk.fusion.TemporaryBRepManager.get()
        self.comps = {}  # part id -> native component
        self.sketch_pts = {}
        self.report = {'joints': [], 'moved_by_joint': []}

    # ---------- safety ----------
    def guard(self):
        cfg = json.load(open(self.plan['local_config'], 'r', encoding='utf-8'))['fusion']
        hub = self.app.data.activeHub
        if hub is None or hub.name != cfg['sandbox_hub']:
            raise Exception('Refusing to run: the active hub is not the sandbox hub named in jig-local.json')
        if hub.name == cfg.get('team_hub_read_only'):
            raise Exception('Refusing to run: the sandbox hub name matches the read-only team hub')
        proj = None
        for i in range(hub.dataProjects.count):
            p = hub.dataProjects.item(i)
            if p.name == cfg['sandbox_project'] and (not cfg.get('sandbox_project_id') or p.id == cfg['sandbox_project_id']):
                proj = p
        if proj is None:
            raise Exception('Refusing to run: the sandbox project is not in the active hub')
        if self.app.data.activeProject is None or self.app.data.activeProject.id != proj.id:
            self.app.data.activeProject = proj
        if self.app.data.activeProject.id != proj.id:
            raise Exception('Refusing to run: could not make the sandbox project active')
        if proj.name == cfg.get('team_project_read_only'):
            raise Exception('Refusing to run: the sandbox project name matches the read-only team project')
        fname = self.plan['folder']
        if fname != 'test-robot' or fname not in cfg.get('sandbox_folders', []):
            raise Exception('Refusing to run: folder %r is not the sandbox test-robot folder' % fname)
        folder = proj.rootFolder.dataFolders.itemByName(fname)
        if folder is None:
            raise Exception('Refusing to run: sandbox folder %r does not exist' % fname)
        self.proj, self.folder = proj, folder
        return proj, folder

    def existing_doc(self):
        """The plan's document in the test-robot folder: the active one if it is that, else opened
        here (and closed again at the end, see build)."""
        doc = self.app.activeDocument
        df = doc.dataFile if doc else None
        if df is None or df.parentProject.id != self.proj.id or df.parentFolder.id != self.folder.id or df.name != self.plan['doc_name']:
            hits = [self.folder.dataFiles.item(i) for i in range(self.folder.dataFiles.count)
                    if self.folder.dataFiles.item(i).name == self.plan['doc_name']]
            if len(hits) != 1:
                raise Exception('Refusing to run: %r: %d found in the sandbox test-robot folder' % (self.plan['doc_name'], len(hits)))
            doc = self.app.documents.open(hits[0], True)
            df = doc.dataFile if doc else None
            if df is None or df.id != hits[0].id:
                raise Exception('could not open %r' % self.plan['doc_name'])
        self.doc = doc
        self.design = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
        self.root = self.design.rootComponent
        return doc

    def new_doc(self):
        existing = set(self.folder.dataFiles.item(i).name for i in range(self.folder.dataFiles.count))
        if self.plan['doc_name'] in existing:
            raise Exception('Refusing to run: %r already exists in the test-robot folder' % self.plan['doc_name'])
        doc = self.app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        if self.app.activeDocument != doc or doc.dataFile is not None:
            raise Exception('the new document is not the active, unsaved document')
        self.doc = doc
        self.design = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
        self.design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        self.design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        self.root = self.design.rootComponent
        return doc

    # ---------- materials ----------
    def setup_materials(self):
        lib = self.app.materialLibraries.itemByName('Fusion Material Library')
        base = lib.materials.itemByName('Steel')
        self.mats = {}
        made = []
        for m in self.plan['materials']:
            want = m['density_g_per_cm3'] * 1000.0  # kg/m^3, the unit of the Density property
            have = self.design.materials.itemByName(m['name'])
            if have is None:
                libm = lib.materials.itemByName(m['name'])
                if libm is not None and abs(libm.materialProperties.itemByName('Density').value - want) < 1e-6:
                    self.mats[m['name']] = libm
                    continue
                have = self.design.materials.addByCopy(base, m['name'])
                have.materialProperties.itemByName('Density').value = want
                made.append(m['name'])
            elif abs(have.materialProperties.itemByName('Density').value - want) > 1e-6:
                raise Exception('material %r exists in the design with another density' % m['name'])
            self.mats[m['name']] = have
        self.report['materials_made'] = made

    # ---------- geometry ----------
    def solid(self, r):
        tb = self.tb
        op = r['op']
        if op == 'box':
            lo, hi = r['min_mm'], r['max_mm']
            c = [(a + b) / 2 for a, b in zip(lo, hi)]
            ob = adsk.core.OrientedBoundingBox3D.create(P(c), V((1, 0, 0)), V((0, 1, 0)),
                                                       (hi[0] - lo[0]) * CM, (hi[1] - lo[1]) * CM, (hi[2] - lo[2]) * CM)
            return tb.createBox(ob)
        if op == 'cylinder':
            b, a, L = r['base_mm'], r['axis'], r['length_mm']
            n = math.sqrt(sum(x * x for x in a))
            e = [b[k] + a[k] / n * L for k in range(3)]
            return tb.createCylinderOrCone(P(b), r['radius_mm'] * CM, P(e), r['radius_mm'] * CM)
        if op == 'prism':
            return self.rect_prism(r)
        if op == 'union':
            out = self.solid(r['items'][0])
            for it in r['items'][1:]:
                if not tb.booleanOperation(out, self.solid(it), adsk.fusion.BooleanTypes.UnionBooleanType):
                    raise Exception('union failed')
            return out
        if op == 'cut':
            out = self.solid(r['base'])
            for t in r['tools']:
                if not tb.booleanOperation(out, self.solid(t), adsk.fusion.BooleanTypes.DifferenceBooleanType):
                    raise Exception('cut failed')
            return out
        raise Exception('recipe %r is not supported by the Fusion builder' % op)

    def rect_prism(self, r):
        """A prism whose outline is a rectangle (the only kind the plan allows; checked in Python):
        an oriented box, since the temporary B-Rep manager cannot extrude a face."""
        w, d = r['from_mm'], r['to_mm'] - r['from_mm']
        pl = r['plane']
        pts = [(u, v, w) if pl == 'xy' else (w, u, v) if pl == 'yz' else (u, w, v) for u, v in r['points_mm']]
        n = (0, 0, 1) if pl == 'xy' else (1, 0, 0) if pl == 'yz' else (0, 1, 0)
        a = [pts[1][k] - pts[0][k] for k in range(3)]
        b = [pts[2][k] - pts[1][k] for k in range(3)]
        la, lb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
        c = [sum(p[k] for p in pts) / 4.0 + n[k] * d / 2.0 for k in range(3)]
        ob = adsk.core.OrientedBoundingBox3D.create(P(c), V([x / la for x in a]), V([x / lb for x in b]),
                                                   la * CM, lb * CM, abs(d) * CM)
        return self.tb.createBox(ob)

    def fill_component(self, comp, part):
        comp.name = part['name']
        if part.get('description'):
            comp.description = part['description']
        if not part['bodies']:
            return
        bf = comp.features.baseFeatures.add()
        bf.startEdit()
        made = []
        for b in part['bodies']:
            body = comp.bRepBodies.add(self.solid(b['solid']), bf)
            made.append((body, b))
        bf.finishEdit()
        bodies = [x for x in comp.bRepBodies]
        if len(bodies) != len(part['bodies']):
            raise Exception('component %r has %d bodies, expected %d' % (part['name'], len(bodies), len(part['bodies'])))
        for body, b in zip(bodies, part['bodies']):
            body.name = b['name']
            if b.get('material'):
                body.material = self.mats[b['material']]
            if b.get('hidden'):
                body.isLightBulbOn = False

    # ---------- occurrences ----------
    def add_occurrence(self, parent_comp, parent_proxy, part_id, local):
        """Add one occurrence (and, for a new sub-assembly, its children).

        Fusion 2707.1.23 ignores the transform given to addExistingComponent inside a
        sub-component (a second bearing landed 340 mm away, and setting the proxy's transform
        is undone by the next recompute). So a further copy of a part inside a sub-assembly is
        added at the root at its world placement and moved into the sub-assembly, which keeps
        its place; the result is checked."""
        parts = self.plan['parts']
        new = part_id not in self.comps
        world = local
        if parent_proxy is not None:
            pw = flat_mm(parent_proxy.transform2)
            world = [sum(pw[4 * r + k] * local[4 * k + c] for k in range(4)) for r in range(4) for c in range(4)]
        if new:
            occ = parent_comp.occurrences.addNewComponent(M(local))
            self.comps[part_id] = occ.component
            self.fill_component(occ.component, parts[part_id])
            proxy = occ if parent_proxy is None else occ.createForAssemblyContext(parent_proxy)
        elif parent_proxy is None:
            occ = proxy = parent_comp.occurrences.addExistingComponent(self.comps[part_id], M(local))
        else:
            tmp = self.root.occurrences.addExistingComponent(self.comps[part_id], M(world))
            proxy = tmp.moveToComponent(parent_proxy)
            occ = proxy.nativeObject or proxy
        got = flat_mm(proxy.transform2)
        if max(abs(a - b) for a, b in zip(got, world)) > 1e-9:
            raise Exception('could not place %r: %r instead of %r' % (proxy.fullPathName, got, world))
        if new:
            for ch in parts[part_id].get('children', []):
                self.add_occurrence(occ.component, proxy, ch['part'], ch['local'])
        return occ

    def proxies(self):
        return dict((strip_path(o.fullPathName), o) for o in self.root.allOccurrences)

    def find_file(self, name):
        for i in range(self.folder.dataFiles.count):
            f = self.folder.dataFiles.item(i)
            if f.name == name:
                return f
        raise Exception('linked document %r not found in the test-robot folder' % name)

    # ---------- joints ----------
    def joint_point(self, occ, world_mm):
        comp = occ.component
        key = comp.id
        sk = self.sketch_pts.get(key)
        if sk is None:
            sk = comp.sketches.add(comp.xYConstructionPlane)
            sk.name = 'Jig joint points'
            self.sketch_pts[key] = sk
        inv = occ.transform2.copy()
        inv.invert()
        p = P(world_mm)
        p.transformBy(inv)
        sp = sk.sketchPoints.add(p)
        return adsk.fusion.JointGeometry.createByPoint(sp.createForAssemblyContext(occ))

    def root_point(self, world_mm):
        sk = self.sketch_pts.get('root')
        if sk is None:
            sk = self.root.sketches.add(self.root.xYConstructionPlane)
            sk.name = 'Jig joint points'
            self.sketch_pts['root'] = sk
        return adsk.fusion.JointGeometry.createByPoint(sk.sketchPoints.add(P(world_mm)))

    def set_motion(self, ji, j, d):
        if j['type'] == 'rigid':
            ji.setAsRigidJointMotion()
        elif j['type'] == 'revolute':
            ji.setAsRevoluteJointMotion(d)
        elif j['type'] == 'slider':
            ji.setAsSliderJointMotion(d)
        else:
            raise Exception('joint type %r is not supported by the builder' % j['type'])

    def motion_vector(self, joint, j):
        m = joint.jointMotion
        return (m.rotationAxisVector if j['type'] == 'revolute' else m.slideDirectionVector).asArray()

    def aimed(self, make, j):
        """Create the joint with X, then Y, then Z as its direction until its motion vector (world,
        the direction Fusion moves parts along) is the plan's axis; a wrong one is deleted again.
        JointGeometry's own axis vectors cannot decide this: they read back as the identity triad
        (Fusion 2707), and a joint cannot be edited without rolling the timeline back. If only the
        reverse direction exists, it is used with negated limits (sign -1)."""
        D = adsk.fusion.JointDirections
        if j['type'] == 'rigid':
            return make(None), 1
        want = j['axis_fusion']
        flipped = None
        for d in (D.XAxisJointDirection, D.YAxisJointDirection, D.ZAxisJointDirection):
            joint = make(d)
            v = self.motion_vector(joint, j)
            if max(abs(a - b) for a, b in zip(v, want)) < 1e-9:
                return joint, 1
            if flipped is None and max(abs(a + b) for a, b in zip(v, want)) < 1e-9:
                flipped = d
            joint.deleteMe()
        if flipped is None:
            raise Exception('joint %r: no direction of its geometry moves along %r' % (j['name'], want))
        return make(flipped), -1

    def set_limits(self, joint, j, sign=1):
        if j['type'] == 'rigid':
            return
        jm = joint.jointMotion
        if j['type'] == 'revolute':
            lim, scale = jm.rotationLimits, math.pi / 180.0
        else:
            lim, scale = jm.slideLimits, CM
        lo, hi = j.get('min'), j.get('max')
        if sign < 0:
            lo, hi = (None if hi is None else -hi), (None if lo is None else -lo)
        if lo is not None:
            lim.isMinimumValueEnabled = True
            lim.minimumValue = lo * scale
        if hi is not None:
            lim.isMaximumValueEnabled = True
            lim.maximumValue = hi * scale

    def add_joint(self, j, px):
        before = dict((k, o.transform2.asArray()) for k, o in px.items())
        one, two = px[j['one']], px[j['two']]
        print('JIG_JOINT %s (%s%s) %s | %s' % (j['name'], j['type'], ', as-built' if j['as_built'] else '', j['one'], j['two']))
        if j['as_built']:
            geo = None if j['type'] == 'rigid' else self.root_point(j['origin_fusion_mm'])

            def make(d):
                ji = self.root.asBuiltJoints.createInput(one, two, geo)
                self.set_motion(ji, j, d)
                return self.root.asBuiltJoints.add(ji)
        else:
            g1, g2 = self.joint_point(one, j['origin_fusion_mm']), self.joint_point(two, j['origin_fusion_mm'])

            def make(d):
                ji = self.root.joints.createInput(g1, g2)
                self.set_motion(ji, j, d)
                return self.root.joints.add(ji)
        joint, sign = self.aimed(make, j)
        joint.name = j['name']
        self.set_limits(joint, j, sign)
        if sign < 0:
            self.report.setdefault('reversed_axes', []).append(j['name'])
        moved = [k for k, o in self.proxies().items() if k in before and max(abs(a - b) for a, b in zip(before[k], o.transform2.asArray())) > 1e-9]
        if moved:
            raise Exception('joint %r moved %d occurrences (first %r); refusing to save a robot that is not where the definition puts it' % (j['name'], len(moved), moved[0]))
        self.report['joints'].append(j['name'])

    # ---------- checks ----------
    def check_placements(self):
        px = self.proxies()
        worst, where = 0.0, None
        bad = []
        missing = []
        for oid, want in self.plan['expect'].items():
            o = px.get(oid)
            if o is None:
                missing.append(oid)
                continue
            got = flat_mm(o.transform2)
            d = max(abs(a - b) * (1.0 if i in (3, 7, 11) else 100.0) for i, (a, b) in enumerate(zip(got, want)))
            if d > 1e-6:
                bad.append(oid)
            if d > worst:
                worst, where, pair = d, oid, ([round(x, 4) for x in got], [round(x, 4) for x in want])
        extra = [k for k in px if k not in self.plan['expect']]
        if missing or extra or worst > 1e-6:
            raise Exception('placements do not match the plan: missing %r, unexpected %r, %d wrong, worst %.3g mm at %r (got, want) %r; wrong: %r'
                            % (missing[:5], extra[:5], len(bad), worst, where, pair if worst > 1e-6 else None, bad[:12]))
        return {'occurrences_checked': len(self.plan['expect']), 'worst_placement_error_mm': worst}

    def save(self, description):
        before = version_before_save(self.doc)  # save_runtime.py, pasted below
        changed = self.doc.isModified or not before  # saving an unchanged document makes no version
        if self.doc.dataFile is None:
            ok = self.doc.saveAs(self.plan['doc_name'], self.folder, description, '')
        else:
            ok = self.doc.save(description)
        if not ok:
            raise Exception('save failed')
        self.saved = version_after_save(self.doc, before, self.t0) if changed else {'version': before, 'version_before_save': before}
        return ok

    # ---------- stages ----------
    def build(self):
        """One stage. Never leaves a modified document open (Fusion's autosave would write a recovery
        file and its dialog then blocks every MCP call): refuses to start while one is open, closes
        the document it made or opened at the end, and on any error closes it WITHOUT saving
        before the error goes on (sandbox test-robot documents only)."""
        t0 = self.t0 = time.time()
        self.saved = None
        self.guard()
        if self.plan['stage'] == 'close':
            return self.close_open()
        no_modified_open(self.app)
        self.doc = None
        if self.plan['stage'] == 'open':
            return self.open_only(t0)
        try:
            self.stage(t0)
        except BaseException:
            close_doc(self.doc)
            raise
        close_doc(self.doc, saved=True)

    def open_only(self, t0):
        """Stage 'open': open the plan's document unchanged and leave it open and active, for a
        read-only import; stage 'close' closes it again, in its own step."""
        self.existing_doc()
        df = self.doc.dataFile
        print('JIG_OPEN ' + json.dumps({'ok': True, 'document': df.name, 'version': df.latestVersionNumber,
                                        'time_s': time.time() - t0}, separators=(',', ':')))

    def close_open(self):
        """Stage 'close': close the plan's document if it is open. A read-only step leaves it
        unmodified; a modified one is closed unsaved anyway and the report says so."""
        hits = [d for d in self.app.documents if d.dataFile is not None and d.dataFile.name == self.plan['doc_name']
                and d.dataFile.parentProject.id == self.proj.id and d.dataFile.parentFolder.id == self.folder.id]
        dirty = [d.isModified for d in hits]
        for d in hits:
            close_doc(d)
        print('JIG_CLOSE ' + json.dumps({'ok': not any(dirty), 'closed': len(hits), 'had_unsaved_changes': any(dirty)},
                                        separators=(',', ':')))

    def stage(self, t0):
        stage = self.plan['stage']
        if stage == 'new':
            self.new_doc()
        else:
            self.existing_doc()
        if stage in ('new', 'continue'):
            self.setup_materials()
            for item in self.plan.get('occurrences', []):
                self.add_occurrence(self.root, None, item['part'], item['local'])
            for ins in self.plan.get('inserts', []):
                df = self.find_file(ins['doc_name'])
                self.root.occurrences.addByInsert(df, M(ins['local']), True)
            t_geo = time.time()
            px = self.proxies()
            for oid, flags in self.plan.get('flags', {}).items():
                o = px[oid]
                if flags.get('grounded'):
                    o.isGrounded = True
                if flags.get('hidden'):
                    o.isLightBulbOn = False
            for j in self.plan.get('joints', []):
                self.add_joint(j, self.proxies())
            px = self.proxies()
            for g in self.plan.get('rigid_groups', []):
                rg = self.root.rigidGroups.add(adsk.core.ObjectCollection.createWithArray([px[o] for o in g['occurrences']]), False)
                rg.name = g['name']
            self.report.update(self.check_placements())
            self.report['time_s'] = {'geometry': t_geo - t0, 'assembly': time.time() - t_geo}
            if self.plan.get('save', True):
                self.save('Jig test robot (synthetic), built by jig.testrobot')
        elif stage == 'change':
            self.change()
        elif stage == 'motion':
            self.motion(t0)  # ends in JIG_ROLLBACK
        elif stage == 'update':
            self.doc.updateAllReferences() if hasattr(self.doc, 'updateAllReferences') else None
            out_of_date = [o.fullPathName for o in self.root.allOccurrences if o.isReferencedComponent and o.documentReference.isOutOfDate]
            if out_of_date:
                raise Exception('links still out of date after updating: %r' % out_of_date)
            self.save('Jig test robot: linked documents updated')
        df = self.doc.dataFile
        self.report.update({'ok': True, 'stage': stage, 'document': df.name if df else None,
                            'version': df.versionNumber if df else None, 'closed': True, 'total_s': time.time() - t0})
        self.report.update(self.saved or {})
        print('JIG_TESTROBOT_BUILD ' + json.dumps(self.report, separators=(',', ':')))

    def motion(self, t0):
        """Set joint values pose by pose, read every occurrence's world placement, write them to the
        plan's out file, then raise JIG_ROLLBACK so Fusion undoes every joint move. Never saves."""
        joints = {}
        for coll in (self.root.allJoints, self.root.allAsBuiltJoints):
            for j in coll:
                joints[j.name] = j
        D = math.pi / 180.0

        def get(j):
            m = j.jointMotion
            if hasattr(m, 'rotationValue'):
                return ('rotate', m.rotationValue / D)
            if hasattr(m, 'slideValue'):
                return ('slide', m.slideValue * 10.0)
            raise Exception('joint %r: only revolute and slider joints can be posed' % j.name)

        def put(j, value):
            m = j.jointMotion
            if hasattr(m, 'rotationValue'):
                m.rotationValue = value * D
            else:
                m.slideValue = value / 10.0

        touched = sorted(set(n for p in self.plan['poses'] for n in p['pose']))
        missing = [n for n in touched if n not in joints]
        if missing:
            raise Exception('joints not found: %r' % missing)
        sign = {}
        for n in touched:
            m = joints[n].jointMotion
            v = (m.rotationAxisVector if hasattr(m, 'rotationValue') else m.slideDirectionVector).asArray()
            dot = sum(a * b for a, b in zip(v, self.plan['axes'][n]))
            if abs(abs(dot) - 1.0) > 1e-9:
                raise Exception('joint %r moves along %r, not along the defined axis %r' % (n, v, self.plan['axes'][n]))
            sign[n] = 1.0 if dot > 0 else -1.0
        saved = dict((n, get(joints[n])[1]) for n in touched)
        out = {'document': self.doc.dataFile.name, 'version': self.doc.dataFile.versionNumber, 'saved': saved,
               'reversed': [n for n in touched if sign[n] < 0], 'poses': []}
        for p in self.plan['poses']:
            t = time.time()
            want = dict((n, sign[n] * p['pose'][n] if n in p['pose'] else saved[n]) for n in touched)
            for n in touched:
                put(joints[n], want[n])
            got = dict((n, get(joints[n])[1]) for n in touched)
            bad = dict((n, (got[n], want[n])) for n in touched if abs(got[n] - want[n]) > 1e-6)
            if bad:
                raise Exception('pose %r: Fusion did not take the values %r' % (p['name'], bad))
            placements = dict((strip_path(o.fullPathName), flat_mm(o.transform2)) for o in self.root.allOccurrences)
            out['poses'].append({'name': p['name'], 'pose': p['pose'], 'fusion_values': dict((n, want[n]) for n in p['pose']),
                                 'placements_fusion_mm': placements, 'time_s': time.time() - t})
        with open(self.plan['out'], 'w', encoding='utf-8') as f:
            json.dump(out, f)
        summary = {'ok': True, 'stage': 'motion', 'poses': len(out['poses']), 'out': self.plan['out'], 'total_s': time.time() - t0}
        print('JIG_TESTROBOT_MOTION ' + json.dumps(summary, separators=(',', ':')))
        raise Exception('JIG_ROLLBACK: the motion check is done; this error undoes its joint moves. JIG_TESTROBOT_MOTION '
                        + json.dumps(summary, separators=(',', ':')))

    def change(self):
        ch = self.plan['change']
        comp = None
        for c in self.design.allComponents:
            if c.name == ch['component'] and c.parentDesign == self.design:
                comp = c
        if comp is None:
            raise Exception('component %r not found in this document' % ch['component'])
        target = comp.bRepBodies.item(0)
        before = target.physicalProperties.volume * 1000.0
        bf = comp.features.baseFeatures.add()
        bf.startEdit()
        tool = comp.bRepBodies.add(self.solid(ch['tool']), bf)
        bf.finishEdit()
        tool = comp.bRepBodies.item(comp.bRepBodies.count - 1)
        ci = comp.features.combineFeatures.createInput(target, adsk.core.ObjectCollection.createWithArray([tool]))
        ci.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
        ci.isKeepToolBodies = False
        comp.features.combineFeatures.add(ci)
        after = comp.bRepBodies.item(0).physicalProperties.volume * 1000.0
        if comp.bRepBodies.count != ch.get('bodies_after', 1):
            raise Exception('change left %d bodies' % comp.bRepBodies.count)
        self.report['change'] = {'component': ch['component'], 'volume_before_mm3': before, 'volume_after_mm3': after}
        self.save(ch.get('description', 'Jig re-import test change'))
