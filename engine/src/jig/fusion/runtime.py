# ruff: noqa
"""Runs inside Autodesk Fusion. The Fusion script writer appends a PLAN (from the native build)
and a run() entry point to this file's text.

What it does, in order:
1. asserts the active hub and project and the folder it saves in: the work folder and subfolder from
   jig-team.json, pinned to the sandbox when jig-local.json names one (names read at run time,
   never stored in the script; the rules are target.py's, pasted below with guard_runtime.py);
2. creates a NEW design document, asserts it is the active one, sets units to mm;
3. adds user parameters with comments;
4. makes each feature in the plan's order with the part file's names: sketches whose points,
   sizes and positions are dimensions bound to expressions of those parameters, then extrudes,
   revolves, holes, fillets, chamfers, shells, patterns, mirrors, combines;
5. after every feature records volume, bounding box and face count (the self-check);
6. a feature outside the supported set: imports the native result as STEP from that point on,
   removes the Fusion bodies made so far, and reports which feature stopped it;
7. saves the document into that folder and prints one JSON document.

Do not catch exceptions here: the error text is the diagnosis.
"""
import adsk.core, adsk.fusion, json, math, os, time

CM = 0.1  # cm per mm
TOL_FIND_MM = 2e-3


def _app():
    return adsk.core.Application.get()


def P(xyz):
    return adsk.core.Point3D.create(xyz[0] * CM, xyz[1] * CM, xyz[2] * CM)


def mmv(p):
    return [p.x * 10.0, p.y * 10.0, p.z * 10.0]


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def VI(text, kind='length'):
    """ValueInput from an expression; a bare number gets its unit so it never depends on settings."""
    t = str(text).strip()
    try:
        float(t)
        if kind == 'length':
            t = t + ' mm'
        elif kind == 'angle':
            t = t + ' deg'
    except ValueError:
        pass
    return adsk.core.ValueInput.createByString(t)


def expr_text(text, kind='length'):
    t = str(text).strip()
    try:
        float(t)
        return t + (' mm' if kind == 'length' else ' deg' if kind == 'angle' else '')
    except ValueError:
        return t


def extent_kind(ext):
    """How Fusion made an extrude's extent: 'two_sides', 'symmetric' or 'one_side'."""
    if ext.extentTwo is not None:
        return 'two_sides'
    if adsk.fusion.SymmetricExtentDefinition.cast(ext.extentOne) is not None:
        return 'symmetric'
    return 'one_side'


def coll(items):
    c = adsk.core.ObjectCollection.create()
    for i in items:
        c.add(i)
    return c


class Runner(object):
    def __init__(self, plan):
        self.plan = plan
        self.app = _app()
        self.sketches = {}  # name -> SketchInfo
        self.planes = {}
        self.features = {}  # name -> Fusion feature
        self.bodies = {}  # name -> BRepBody
        self.report = []
        self.fallback_from = None

    # ----- safety -----
    def guard(self):
        """Asserts hub, project and the folder new documents go in (guard_runtime.py, pasted below:
        jig-team.json's work folder, pinned to the sandbox by jig-local.json)."""
        return new_doc_target(self.app, self.plan)

    # ----- measuring -----
    def all_bodies(self):
        root = self.design.rootComponent
        out = [b for b in root.bRepBodies if b.isSolid]
        for occ in root.allOccurrences:
            out.extend(b for b in occ.bRepBodies if b.isSolid)
        return out

    def metrics(self):
        bodies = self.all_bodies()
        if not bodies:
            return {'volume_mm3': 0.0, 'bbox_mm': None, 'faces': 0, 'bodies': 0}
        mm = self.app.measureManager
        lo = [1e99] * 3
        hi = [-1e99] * 3
        vol = 0.0
        faces = 0
        for b in bodies:
            vol += b.physicalProperties.volume * 1000.0
            faces += b.faces.count
            ob = mm.getOrientedBoundingBox(b, adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 1, 0))
            c = mmv(ob.centerPoint)
            half = [ob.length * 5.0, ob.width * 5.0, ob.height * 5.0]
            for k in range(3):
                lo[k] = min(lo[k], c[k] - half[k])
                hi[k] = max(hi[k], c[k] + half[k])
        return {'volume_mm3': vol, 'bbox_mm': lo + hi, 'faces': faces, 'bodies': len(bodies)}

    # ----- finding entities the native build picked -----
    def find_face(self, fp, bodies=None):
        best, score2, best_s = None, None, 1e99
        for b in (bodies or self.all_bodies()):
            for f in b.faces:
                a = f.area * 100.0
                c = mmv(f.centroid)
                s = dist(c, fp['centroid_mm']) + abs(a - fp['area_mm2']) / max(fp['area_mm2'], 1.0)
                if s < best_s:
                    score2, best_s, best = best_s, s, f
                elif score2 is None or s < score2:
                    score2 = s
        if best is None or best_s > TOL_FIND_MM:
            raise Exception('could not find the face %s (best score %.5f)' % (json.dumps(fp), best_s))
        return best

    def edge_desc(self, e):
        g = e.geometry
        ct = g.curveType
        if ct == adsk.core.Curve3DTypes.Circle3DCurveType:
            return {'type': 'circle', 'center_mm': mmv(g.center), 'r_mm': g.radius * 10.0}
        ev = e.evaluator
        ok, t0, t1 = ev.getParameterExtents()
        ok, pm = ev.getPointAtParameter((t0 + t1) / 2.0)
        ends = [mmv(e.startVertex.geometry), mmv(e.endVertex.geometry)]
        t = {adsk.core.Curve3DTypes.Line3DCurveType: 'line', adsk.core.Curve3DTypes.Arc3DCurveType: 'arc'}.get(ct, 'other')
        return {'type': t, 'ends_mm': ends, 'mid_mm': mmv(pm)}

    def edge_score(self, d, fp):
        if fp['type'] == 'circle':
            if d['type'] != 'circle':
                return 1e9
            return dist(d['center_mm'], fp['center_mm']) + abs(d['r_mm'] - fp['r_mm'])
        if d['type'] == 'circle':
            return 1e9
        a, b = d['ends_mm']
        p, q = fp['ends_mm']
        s = min(dist(a, p) + dist(b, q), dist(a, q) + dist(b, p))
        if fp['type'] in ('line', 'arc') and d['type'] == fp['type']:
            s += dist(d['mid_mm'], fp['mid_mm'])
        return s

    def find_edges(self, fps, body):
        descs = [(e, self.edge_desc(e)) for e in body.edges]
        out = []
        for fp in fps:
            scored = sorted(((self.edge_score(d, fp), i) for i, (e, d) in enumerate(descs)))
            if not scored or scored[0][0] > TOL_FIND_MM:
                raise Exception('could not find the edge %s (best score %.5f)' % (json.dumps(fp), scored[0][0] if scored else -1))
            out.append(descs[scored[0][1]][0])
        return out

    def body(self, name):
        b = self.bodies.get(name)
        if b is None or not b.isValid:
            raise Exception('lost track of body %r' % name)
        return b

    def refresh_bodies(self):
        """Body objects can be replaced by features: refresh by name."""
        root = self.design.rootComponent
        for i in range(root.bRepBodies.count):
            b = root.bRepBodies.item(i)
            self.bodies[b.name] = b

    # ----- sketches -----
    def make_sketch(self, f):
        root = self.design.rootComponent
        if f['face'] is not None:
            target = self.find_face(f['face'])
        elif f['plane'] in ('XY', 'XZ', 'YZ'):
            target = {'XY': root.xYConstructionPlane, 'XZ': root.xZConstructionPlane, 'YZ': root.yZConstructionPlane}[f['plane']]
        else:
            target = self.planes[f['plane']]
        sk = root.sketches.add(target)
        sk.name = f['name']
        if f['face'] is not None:
            # Fusion projects the face's edges into a sketch made on a face; the part file did not
            # ask for them, and they would add profiles, so remove them.
            for c in list(sk.sketchCurves):
                if c.isReference:
                    c.deleteMe()
        info = SketchInfo(self, sk, f['frame'])
        for ent in f['entities']:
            if ent['kind'] in ('arc',):
                info.add(ent)
        for ent in f['entities']:
            if ent['kind'] not in ('arc',):
                info.add(ent)
        self.sketches[f['name']] = info
        extra = {'fully_constrained': sk.isFullyConstrained, 'profiles': sk.profiles.count}
        if info.notes:
            extra['notes'] = info.notes
        return sk, extra

    def profiles(self, sk_name, regions, checks=None):
        """The sketch profiles the plan's regions name, each checked against the plan before the
        feature is made: area and centroid (model space) of the closest profile. A profile that does
        not match stops the script here, before the feature, so the new document is closed unsaved."""
        info = self.sketches[sk_name]
        sk = info.sk
        out = []
        for fp in regions:
            best, best_s, best_row = None, 1e99, None
            for i in range(sk.profiles.count):
                pr = sk.profiles.item(i)
                ap = pr.areaProperties(adsk.fusion.CalculationAccuracy.VeryHighCalculationAccuracy)
                a = ap.area * 100.0
                c_raw = mmv(ap.centroid)
                c_model = mmv(sk.sketchToModelSpace(ap.centroid))
                d = min(dist(c_raw, fp['centroid_mm']), dist(c_model, fp['centroid_mm']))
                rel = abs(a - fp['area_mm2']) / max(fp['area_mm2'], 1.0)
                s = d + rel
                if s < best_s:
                    best, best_s = pr, s
                    best_row = {'area_mm2': round(a, 6), 'plan_area_mm2': round(fp['area_mm2'], 6),
                                'area_rel_diff': rel, 'centroid_diff_mm': d}
            if best is None or best_s > 1e-3:
                raise Exception('sketch %r: no profile matches region %s (closest: %s); stopped before the feature'
                                % (sk_name, json.dumps(fp), json.dumps(best_row)))
            if checks is not None:
                checks.append(best_row)
            out.append(best)
        return coll(out)

    def sketch_normal(self, sk_name):
        sk = self.sketches[sk_name].sk
        n = sk.xDirection.crossProduct(sk.yDirection)
        return [n.x, n.y, n.z]

    # ----- features -----
    def op_enum(self, op):
        F = adsk.fusion.FeatureOperations
        return {'new': F.NewBodyFeatureOperation, 'join': F.JoinFeatureOperation, 'cut': F.CutFeatureOperation,
                'intersect': F.IntersectFeatureOperation}[op]

    def do_plane(self, f):
        root = self.design.rootComponent
        base = {'XY': root.xYConstructionPlane, 'XZ': root.xZConstructionPlane, 'YZ': root.yZConstructionPlane}[f['base']]
        inp = root.constructionPlanes.createInput()
        inp.setByOffset(base, VI(f['offset']['e']))
        pl = root.constructionPlanes.add(inp)
        pl.name = f['name']
        self.planes[f['name']] = pl
        return pl, {}

    def do_extrude(self, f):
        root = self.design.rootComponent
        checks = []
        prof = self.profiles(f['sketch'], f['regions'], checks)
        inp = root.features.extrudeFeatures.createInput(prof, self.op_enum(f['op']))
        D = adsk.fusion.ExtentDirections
        n = self.sketch_normal(f['sketch'])
        sign = D.PositiveExtentDirection if sum(a * b for a, b in zip(n, f['dir_vec'])) > 0 else D.NegativeExtentDirection
        if f['through_all']:
            # Not the retired setAllExtent: Fusion makes setAllExtent(SymmetricExtentDirection) one
            # sided, so a symmetric through-all cut from a mid plane removed half (finger rotor A).
            TA = adsk.fusion.ThroughAllExtentDefinition
            if f['direction'] == 'symmetric':
                inp.setTwoSidesExtent(TA.create(), TA.create())
            else:
                inp.setOneSideExtent(TA.create(), sign)
        elif f['direction'] == 'symmetric':
            inp.setSymmetricExtent(VI(f['distance']['e']), True)
        else:
            inp.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VI(f['distance']['e'])), sign)
        if f['op'] != 'new':
            inp.participantBodies = [self.body(f['body'])]
        ext = root.features.extrudeFeatures.add(inp)
        ext.name = f['name']
        extent = extent_kind(ext)
        want = ('two_sides', 'symmetric') if f['direction'] == 'symmetric' else ('one_side',)
        if extent not in want:
            raise Exception('feature %r: Fusion made a %s extent, the plan is %s' % (f['name'], extent, f['direction']))
        if f['op'] == 'new':
            b = ext.bodies.item(0)
            b.name = f['body']
            self.bodies[f['body']] = b
        self.features[f['name']] = ext
        return ext, {'profile_checks': checks, 'extent': extent}

    def do_cut(self, f):
        return self.do_extrude(f)

    def do_revolve(self, f):
        root = self.design.rootComponent
        prof = self.profiles(f['sketch'], f['regions'])
        axis = {'X': root.xConstructionAxis, 'Y': root.yConstructionAxis, 'Z': root.zConstructionAxis}[f['axis']]
        inp = root.features.revolveFeatures.createInput(prof, axis, self.op_enum(f['op']))
        inp.setAngleExtent(False, VI(f['angle']['e'], 'angle'))
        if f['op'] != 'new':
            inp.participantBodies = [self.body(f['body'])]
        rev = root.features.revolveFeatures.add(inp)
        rev.name = f['name']
        if f['op'] == 'new':
            b = rev.bodies.item(0)
            b.name = f['body']
            self.bodies[f['body']] = b
        self.features[f['name']] = rev
        return rev, {}

    def do_hole(self, f):
        root = self.design.rootComponent
        holes = root.features.holeFeatures
        d = VI(f['d']['e'])
        if f.get('counterbore'):
            inp = holes.createCounterboreInput(d, VI(f['counterbore']['d']['e']), VI(f['counterbore']['depth']['e']))
        elif f.get('countersink'):
            inp = holes.createCountersinkInput(d, VI(f['countersink']['d']['e']), VI(f['countersink']['angle']['e'], 'angle'))
        else:
            inp = holes.createSimpleInput(d)
        pts = self.sketches[f['sketch']].hole_points
        inp.setPositionBySketchPoints(coll(pts))
        if f['through_all']:
            inp.setAllExtent(adsk.fusion.ExtentDirections.PositiveExtentDirection)
        else:
            inp.setDistanceExtent(VI(f['depth']['e']))
        inp.participantBodies = [self.body(f['body'])]
        h = holes.add(inp)
        h.name = f['name']
        if not f['through_all']:
            h.tipAngle.expression = '180 deg'  # flat bottom, as the native build
        self.features[f['name']] = h
        return h, {}

    def do_fillet(self, f):
        root = self.design.rootComponent
        b = self.body(f['body'])
        edges = coll(self.find_edges(f['edges'], b))
        inp = root.features.filletFeatures.createInput()
        if hasattr(inp, 'edgeSetInputs'):
            inp.edgeSetInputs.addConstantRadiusEdgeSet(edges, VI(f['radius']['e']), False)
        else:
            inp.addConstantRadiusEdgeSet(edges, VI(f['radius']['e']), False)
        fe = root.features.filletFeatures.add(inp)
        fe.name = f['name']
        self.features[f['name']] = fe
        return fe, {}

    def do_chamfer(self, f):
        root = self.design.rootComponent
        b = self.body(f['body'])
        edges = coll(self.find_edges(f['edges'], b))
        inp = root.features.chamferFeatures.createInput2()
        inp.chamferEdgeSets.addEqualDistanceChamferEdgeSet(edges, VI(f['distance']['e']), False)
        ch = root.features.chamferFeatures.add(inp)
        ch.name = f['name']
        self.features[f['name']] = ch
        return ch, {}

    def do_shell(self, f):
        root = self.design.rootComponent
        b = self.body(f['body'])
        faces = coll([self.find_face(fp, [b]) for fp in f['faces']])
        inp = root.features.shellFeatures.createInput(faces, False)
        inp.insideThickness = VI(f['thickness']['e'])
        try:
            inp.shellType = adsk.fusion.ShellTypes.SharpOffsetShellType
        except AttributeError:
            pass  # older Fusion: sharp is the only type
        sh = root.features.shellFeatures.add(inp)
        sh.name = f['name']
        self.features[f['name']] = sh
        return sh, {}

    def entities(self, f):
        if f.get('features'):
            return coll([self.features[n] for n in f['features']])
        return coll([self.body(n) for n in f['bodies']])

    def after_copy(self, feat, f):
        """Name the bodies a pattern or mirror made. Fusion's feature.bodies also lists the source
        bodies, so the new ones are found as unknown bodies and matched to the native copies by
        volume and centre of mass."""
        fps = f.get('new_body_fps') or []
        if not fps:
            return
        root = self.design.rootComponent
        known = set(b.entityToken for b in self.bodies.values() if b.isValid)
        cands = [root.bRepBodies.item(i) for i in range(root.bRepBodies.count)]
        cands = [b for b in cands if b.entityToken not in known]
        for fp in fps:
            best, best_s = None, 1e99
            for b in cands:
                pp = b.physicalProperties
                s = dist(mmv(pp.centerOfMass), fp['centroid_mm']) + abs(pp.volume * 1000.0 - fp['volume_mm3']) / max(fp['volume_mm3'], 1.0)
                if s < best_s:
                    best, best_s = b, s
            if best is None or best_s > 1e-3:
                raise Exception('feature %r: no new body matches the native copy %r (best %.5f)' % (f['name'], fp['name'], best_s))
            best.name = fp['name']
            self.bodies[fp['name']] = best
            cands.remove(best)

    def add_copy(self, coll_, inp, f):
        """Add a pattern or mirror. Copies of features use 'identical' compute (each copy is the
        original tool, as in the native build). Fusion refuses 'identical' when a copy lands
        off the body (PATTERN_FEATURES_NO_PASTE_INT_EDGES); then 'adjust' is tried, and the row
        notes it so the self-check comparison shows any difference."""
        if not f.get('features'):
            return coll_.add(inp), {}
        P = adsk.fusion.PatternComputeOptions
        inp.patternComputeOption = P.IdenticalPatternCompute
        try:
            return coll_.add(inp), {}
        except RuntimeError as err:
            inp.patternComputeOption = P.AdjustPatternCompute
            feat = coll_.add(inp)
            return feat, {'compute': 'adjust', 'notes': ['identical compute refused: %s' % str(err).split('//')[-1].strip()[:120]]}

    def do_pattern(self, f):
        root = self.design.rootComponent
        axes = {'X': root.xConstructionAxis, 'Y': root.yConstructionAxis, 'Z': root.zConstructionAxis}
        d1 = f['direction'].lstrip('+')
        s1 = f['spacing']['e'] if not d1.startswith('-') else '-(%s)' % f['spacing']['e']
        T = adsk.fusion.PatternDistanceType.SpacingPatternDistanceType
        inp = root.features.rectangularPatternFeatures.createInput(
            self.entities(f), axes[d1.lstrip('-')], VI(f['count']['e'], 'number'), VI(s1), T)
        if f.get('direction2'):
            d2 = f['direction2'].lstrip('+')
            s2 = f['spacing2']['e'] if not d2.startswith('-') else '-(%s)' % f['spacing2']['e']
            inp.setDirectionTwo(axes[d2.lstrip('-')], VI(f['count2']['e'], 'number'), VI(s2))
        else:
            # Fusion's input starts with a second direction of its own; a one-direction pattern
            # must say it has a single row (found by the coverage block: 9 copies instead of 3)
            inp.quantityTwo = adsk.core.ValueInput.createByReal(1)
        pf, extra = self.add_copy(root.features.rectangularPatternFeatures, inp, f)
        pf.name = f['name']
        self.features[f['name']] = pf
        self.after_copy(pf, f)
        return pf, extra

    def do_circular_pattern(self, f):
        root = self.design.rootComponent
        axes = {'X': root.xConstructionAxis, 'Y': root.yConstructionAxis, 'Z': root.zConstructionAxis}
        inp = root.features.circularPatternFeatures.createInput(self.entities(f), axes[f['axis']])
        inp.quantity = VI(f['count']['e'], 'number')
        inp.totalAngle = VI(f['angle']['e'], 'angle')
        inp.isSymmetric = False
        pf, extra = self.add_copy(root.features.circularPatternFeatures, inp, f)
        pf.name = f['name']
        self.features[f['name']] = pf
        self.after_copy(pf, f)
        return pf, extra

    def do_mirror(self, f):
        root = self.design.rootComponent
        plane = {'XY': root.xYConstructionPlane, 'XZ': root.xZConstructionPlane, 'YZ': root.yZConstructionPlane}[f['plane']]
        inp = root.features.mirrorFeatures.createInput(self.entities(f), plane)
        if f.get('bodies') and f.get('join'):
            inp.isCombine = True
        mf, extra = self.add_copy(root.features.mirrorFeatures, inp, f)
        mf.name = f['name']
        self.features[f['name']] = mf
        self.after_copy(mf, f)
        return mf, extra

    def do_combine(self, f):
        root = self.design.rootComponent
        inp = root.features.combineFeatures.createInput(self.body(f['target']), coll([self.body(n) for n in f['tools']]))
        inp.operation = self.op_enum(f['op'])
        inp.isKeepToolBodies = bool(f['keep_tools'])
        cf = root.features.combineFeatures.add(inp)
        cf.name = f['name']
        if not f['keep_tools']:
            for n in f['tools']:
                self.bodies.pop(n, None)
        self.features[f['name']] = cf
        return cf, {}

    def fallback(self, f):
        """Feature outside the supported set: replace the bodies with the native result as STEP."""
        root = self.design.rootComponent
        path = self.plan.get('fallback_step')
        if not path or not os.path.isfile(path):
            raise Exception('feature %r is not supported in Fusion and no fallback STEP file was written' % f['name'])
        for b in list(root.bRepBodies):
            root.features.removeFeatures.add(b)
        im = self.app.importManager
        opts = im.createSTEPImportOptions(path)
        before = root.occurrences.count
        im.importToTarget(opts, root)
        for i in range(before, root.occurrences.count):
            root.occurrences.item(i).component.name = '%s (native STEP)' % f['name']
        self.fallback_from = f['name']

    # ----- main -----
    def run(self):
        """Make, save and close the new document. On any error it is closed without saving, so no
        modified document is ever left open (guard_runtime.py)."""
        t0 = time.time()
        proj, folder = self.guard()
        no_modified_open(self.app)
        doc = self.app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        try:
            out = self.build(doc, folder, t0)
        except BaseException:
            close_doc(doc)
            raise
        close_doc(doc, saved=True)
        out['closed'] = True
        print('JIG_SELF_CHECK ' + json.dumps(out, separators=(',', ':')))

    def build(self, doc, folder, t0):
        if self.app.activeDocument != doc or doc.dataFile is not None:
            raise Exception('the new document is not the active, unsaved document')
        self.design = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
        self.design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        self.design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        ups = self.design.userParameters
        for p in self.plan['params']:
            unit = {'mm': 'mm', 'deg': 'deg', '': ''}[p['unit']]
            ups.add(p['name'], VI(p['expr'], {'mm': 'length', 'deg': 'angle', '': 'number'}[p['unit']]), unit, p['comment'])
        t_params = time.time()
        for f in self.plan['features']:
            t1 = time.time()
            if self.fallback_from is None and f.get('fusion_supported', True) is False:
                self.fallback(f)
            extra = {}
            if self.fallback_from is None:
                if f['kind'] == 'sketch':
                    _, extra = self.make_sketch(f)
                else:
                    _, extra = getattr(self, 'do_' + f['kind'])(f)
                self.refresh_bodies()
            row = {'name': f['name'], 'kind': f['kind']}
            row.update(self.metrics())
            row.update(extra)
            row['time_s'] = time.time() - t1
            if self.fallback_from is not None:
                row['from_step'] = True
            self.report.append(row)
            print('JIG_ROW %s %.6g %d %.3fs' % (row['name'], row['volume_mm3'], row['faces'], row['time_s']))
        t_build = time.time()
        tl = self.design.timeline
        bad = unhealthy(tl)
        name = free_doc_name(folder, self.plan['doc_name'])
        saved = doc.saveAs(name, folder, 'Made by the Jig Fusion script writer (export check)', '')
        out = {
            'ok': True, 'part': self.plan['part'], 'document': name, 'folder': self.plan['folder'], 'saved': bool(saved),
            'fallback_from': self.fallback_from, 'unhealthy': bad, 'timeline_items': tl.count,
            'user_parameters': ups.count,
            'time_s': {'params': t_params - t0, 'features': t_build - t_params, 'save': time.time() - t_build,
                       'total': time.time() - t0},
            'features': self.report,
        }
        if not saved:
            raise Exception('save failed')
        return out


def free_doc_name(folder, name):
    """The name the new document is saved under: the plan's, or 'name (2)', 'name (3)'... when the
    folder already holds one of that name. The self-check reports it as 'document'."""
    existing = set(folder.dataFiles.item(i).name for i in range(folder.dataFiles.count))
    k, base = 2, name
    while name in existing:
        name = '%s (%d)' % (base, k)
        k += 1
    return name


def unhealthy(tl):
    """Timeline items that are not healthy. A group's own state is 'unknown'; its members carry the health."""
    bad = []
    items = [tl.item(i) for i in range(tl.count)]
    while items:
        it = items.pop(0)
        if it.isGroup:
            g = adsk.fusion.TimelineGroup.cast(it)
            items[:0] = [g.item(j) for j in range(g.count)]
        elif it.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            bad.append('%s: %s' % (it.name, it.errorOrWarningMessage))
    return bad


class SketchInfo(object):
    """Builds sketch entities with every size and position bound to a parameter expression."""

    def __init__(self, runner, sk, frame):
        self.r = runner
        self.sk = sk
        self.frame = frame
        root = runner.design.rootComponent
        self.ref = sk.project(root.originConstructionPoint).item(0)
        xd = sk.xDirection
        u = frame['u']
        self.u_is_x = abs(xd.x * u[0] + xd.y * u[1] + xd.z * u[2]) > 0.5
        self.points = {}  # key -> (SketchPoint, known)
        self.hole_points = []
        self.axis_lines = {}
        self.dims = sk.sketchDimensions
        self.cons = sk.geometricConstraints
        self.aligned = {}
        self.notes = []

    # coordinates
    def world(self, uv):
        o, u, v = self.frame['origin_mm'], self.frame['u'], self.frame['v']
        return [o[k] + uv[0] * u[k] + uv[1] * v[k] for k in range(3)]

    def skpt(self, uv):
        return self.sk.modelToSketchSpace(P(self.world(uv)))

    def key(self, uv):
        return (round(uv[0], 6), round(uv[1], 6))

    def val(self, c):
        return c['v']

    def uv_of(self, pt):
        return (pt[0]['v'], pt[1]['v'])

    def text_pt(self, uv, du=2.0, dv=2.0):
        return self.skpt((uv[0] + du, uv[1] + dv))

    # constraints
    def axis_line(self, world_axis):
        if world_axis not in self.axis_lines:
            root = self.r.design.rootComponent
            ax = {'X': root.xConstructionAxis, 'Y': root.yConstructionAxis, 'Z': root.zConstructionAxis}[world_axis]
            line = self.sk.project(ax).item(0)
            # On an origin plane the projection is construction already; on an offset plane it
            # is a normal curve and would split profiles.
            if not line.isConstruction:
                line.isConstruction = True
            self.axis_lines[world_axis] = line
        return self.axis_lines[world_axis]

    def world_axis(self, vec):
        for name, idx in (('X', 0), ('Y', 1), ('Z', 2)):
            if abs(vec[idx]) > 0.5:
                return name

    def dim_coord(self, sp, coord, which, uv_here):
        """Fix one coordinate (u or v) of a point relative to the model origin."""
        if abs(coord['v']) < 1e-9:
            # on the axis through the origin that runs along the other direction
            other = self.frame['v'] if which == 'u' else self.frame['u']
            self.cons.addCoincident(sp, self.axis_line(self.world_axis(other)))
            return
        horiz = (which == 'u') == self.u_is_x
        # Fusion refuses a second dimension from the origin to a point with the same x (or y) as a
        # point already dimensioned that way ("over constrained"). Align the two points instead.
        akey = ('x' if horiz else 'y', round(coord['v'], 6))
        if akey in self.aligned:
            other, other_expr = self.aligned[akey]
            if horiz:
                self.cons.addVerticalPoints(other, sp)
            else:
                self.cons.addHorizontalPoints(other, sp)
            if other_expr != coord['e']:
                self.notes.append('%s: a point at %s = %s is aligned with another point (%s) rather than '
                                  'dimensioned (%s); it will follow that point' % (self.sk.name, which, coord['v'], other_expr, coord['e']))
            return
        self.aligned[akey] = (sp, coord['e'])
        O = adsk.fusion.DimensionOrientations
        orient = O.HorizontalDimensionOrientation if horiz else O.VerticalDimensionOrientation
        tp = self.text_pt(uv_here, 1.5 if which == 'v' else 0, 1.5 if which == 'u' else 0)
        d = self.dims.addDistanceDimension(self.ref, sp, orient, tp)
        d.parameter.expression = expr_text(coord['abs'])

    def dim_point(self, sp, pt, which=('u', 'v')):
        uv = self.uv_of(pt)
        if abs(pt[0]['v']) < 1e-9 and abs(pt[1]['v']) < 1e-9 and len(which) == 2:
            self.cons.addCoincident(sp, self.ref)
            return
        for w in which:
            self.dim_coord(sp, pt[0] if w == 'u' else pt[1], w, uv)

    def point(self, pt, dims=True):
        """A sketch point at a (u, v) with expressions; reused when one is already there."""
        k = self.key(self.uv_of(pt))
        if k in self.points:
            return self.points[k][0]
        sp = self.sk.sketchPoints.add(self.skpt(self.uv_of(pt)))
        self.points[k] = (sp, dims)
        if dims:
            self.dim_point(sp, pt)
        return sp

    def adopt(self, sp, pt, dims=True):
        """Use a point a curve created (arcs and circles make their own centre point): merge it with
        a point already at that place, or register it and give it its dimensions."""
        k = self.key(self.uv_of(pt))
        if k in self.points:
            self.cons.addCoincident(sp, self.points[k][0])
            return self.points[k][0]
        self.points[k] = (sp, dims)
        if dims:
            self.dim_point(sp, pt)
        return sp

    def known(self, pt):
        k = self.key(self.uv_of(pt))
        return k in self.points and self.points[k][1]

    def register(self, sp, pt, known=True):
        self.points[self.key(self.uv_of(pt))] = (sp, known)

    def sk_angle(self, center_uv, p_uv):
        c = self.skpt(center_uv)
        p = self.skpt(p_uv)
        return math.atan2(p.y - c.y, p.x - c.x)

    def orientation_preserved(self):
        a = self.skpt((0, 0))
        b = self.skpt((1, 0))
        c = self.skpt((0, 1))
        return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x) > 0

    def make_arc(self, a_uv, b_uv, c_uv):
        """Arc counter-clockwise in (u, v) from a to b about c. Returns (arc, sp_a, sp_b)."""
        if self.orientation_preserved():
            s_uv, e_uv = a_uv, b_uv
        else:
            s_uv, e_uv = b_uv, a_uv
        t0 = self.sk_angle(c_uv, s_uv)
        t1 = self.sk_angle(c_uv, e_uv)
        sweep = t1 - t0
        while sweep <= 0:
            sweep += 2 * math.pi
        arc = self.sk.sketchCurves.sketchArcs.addByCenterStartSweep(self.skpt(c_uv), self.skpt(s_uv), sweep)
        sp_s, sp_e = arc.startSketchPoint, arc.endSketchPoint
        if s_uv == a_uv:
            return arc, sp_s, sp_e
        return arc, sp_e, sp_s

    def merge(self, sp_new, pt):
        """Make sp_new coincide with an existing point at pt if there is one; else register it."""
        k = self.key(self.uv_of(pt))
        if k in self.points:
            self.cons.addCoincident(sp_new, self.points[k][0])
            return True
        return False

    # entities
    def add(self, e):
        kind = e['kind']
        if kind == 'point':
            sp = self.sk.sketchPoints.add(self.skpt(self.uv_of(e['at'])))
            self.dim_point(sp, e['at'])
            self.hole_points.append(sp)
        elif kind == 'line':
            a = self.point(e['from'])
            b = self.point(e['to'])
            self.sk.sketchCurves.sketchLines.addByTwoPoints(a, b)
        elif kind == 'circle':
            uv = self.uv_of(e['center'])
            circ = self.sk.sketchCurves.sketchCircles.addByCenterRadius(self.skpt(uv), e['r']['v'] * CM)
            self.adopt(circ.centerSketchPoint, e['center'])
            if e.get('d'):
                d = self.dims.addDiameterDimension(circ, self.text_pt(uv, e['r']['v'], e['r']['v']))
                d.parameter.expression = expr_text(e['d']['e'])
            else:
                d = self.dims.addRadialDimension(circ, self.text_pt(uv, e['r']['v'], e['r']['v']))
                d.parameter.expression = expr_text(e['r']['e'])
        elif kind == 'arc':
            self.add_arc(e)
        elif kind == 'rect':
            self.add_rect(e)
        elif kind == 'slot':
            self.add_slot(e)
        elif kind == 'polygon':
            pts = e['points']
            sps = [self.point(p) for p in pts]
            for i in range(len(sps)):
                self.sk.sketchCurves.sketchLines.addByTwoPoints(sps[i], sps[(i + 1) % len(sps)])
        else:
            raise Exception('unknown sketch entity %r' % kind)

    def add_arc(self, e):
        """Arc DOF is 5 (centre 2, start 2, end 1 more on the circle). Points already fixed count;
        the rest get dimensions: centre 2 (1 if both ends are fixed), a free start 2, a free end 1."""
        a, b, c = e['from'], e['to'], e['center']
        uv_a, uv_b, uv_c = self.uv_of(a), self.uv_of(b), self.uv_of(c)
        kc, ka, kb = self.known(c), self.known(a), self.known(b)
        if kc and ka and kb:
            raise Exception('arc in sketch %r: its centre and both ends are already fixed' % self.sk.name)
        arc, sp_a, sp_b = self.make_arc(uv_a, uv_b, uv_c)
        c_sp = self.adopt(arc.centerSketchPoint, c, dims=False) if not kc else self.adopt(arc.centerSketchPoint, c)
        if ka:
            self.merge(sp_a, a)
        if kb:
            self.merge(sp_b, b)
        if not kc:
            if ka and kb:
                w = 'u' if abs(uv_b[0] - uv_a[0]) < abs(uv_b[1] - uv_a[1]) else 'v'
                self.dim_coord(c_sp, c[0] if w == 'u' else c[1], w, uv_c)
            else:
                self.dim_point(c_sp, c)
            self.register(c_sp, c, True)

        def one(sp, pt, uvp):
            w = 'u' if abs(uvp[0] - uv_c[0]) < abs(uvp[1] - uv_c[1]) else 'v'
            self.dim_coord(sp, pt[0] if w == 'u' else pt[1], w, uvp)
            self.register(sp, pt, True)

        if not ka and not kb:
            self.dim_point(sp_a, a)
            self.register(sp_a, a, True)
            one(sp_b, b, uv_b)
        elif not ka:
            one(sp_a, a, uv_a)
        elif not kb:
            one(sp_b, b, uv_b)

    def add_rect(self, e):
        (x0, y0), (w, h) = e['corner'], e['size']
        uv0 = (x0['v'], y0['v'])
        uv1 = (x0['v'] + w['v'], y0['v'] + h['v'])
        lines = self.sk.sketchCurves.sketchLines.addTwoPointRectangle(self.skpt(uv0), self.skpt(uv1))
        O = adsk.fusion.DimensionOrientations
        done_u = done_v = False
        for i in range(lines.count):
            ln = lines.item(i)
            s, t = ln.startSketchPoint.geometry, ln.endSketchPoint.geometry
            along_x = abs(t.x - s.x) > abs(t.y - s.y)
            if along_x:
                self.cons.addHorizontal(ln)
            else:
                self.cons.addVertical(ln)
            along_u = along_x == self.u_is_x
            if along_u and not done_u:
                d = self.dims.addDistanceDimension(ln.startSketchPoint, ln.endSketchPoint,
                                                   O.HorizontalDimensionOrientation if along_x else O.VerticalDimensionOrientation,
                                                   self.text_pt(uv0, w['v'] / 2, -2))
                d.parameter.expression = expr_text(w['e'])
                done_u = True
            elif not along_u and not done_v:
                d = self.dims.addDistanceDimension(ln.startSketchPoint, ln.endSketchPoint,
                                                   O.HorizontalDimensionOrientation if along_x else O.VerticalDimensionOrientation,
                                                   self.text_pt(uv0, -2, h['v'] / 2))
                d.parameter.expression = expr_text(h['e'])
                done_v = True
        target = self.skpt(uv0)
        corner = None
        for i in range(lines.count):
            sp = lines.item(i).startSketchPoint
            if sp.geometry.distanceTo(target) < 1e-7:
                corner = sp
        if corner is None:
            raise Exception('rectangle corner not found in sketch %r' % self.sk.name)
        self.dim_point(corner, [x0, y0])
        corners = [uv0, (uv1[0], uv0[1]), uv1, (uv0[0], uv1[1])]
        for i in range(lines.count):
            for sp in (lines.item(i).startSketchPoint, lines.item(i).endSketchPoint):
                for c in corners:
                    if sp.geometry.distanceTo(self.skpt(c)) < 1e-7:
                        self.points.setdefault(self.key(c), (sp, True))

    def add_slot(self, e):
        a, b, w = e['from'], e['to'], e['width']
        uva, uvb = self.uv_of(a), self.uv_of(b)
        L = math.hypot(uvb[0] - uva[0], uvb[1] - uva[1])
        dx, dy = (uvb[0] - uva[0]) / L, (uvb[1] - uva[1]) / L
        nx, ny = -dy, dx
        r = w['v'] / 2.0
        a_l = (uva[0] + r * nx, uva[1] + r * ny)
        a_r = (uva[0] - r * nx, uva[1] - r * ny)
        b_l = (uvb[0] + r * nx, uvb[1] + r * ny)
        b_r = (uvb[0] - r * nx, uvb[1] - r * ny)
        arc_b, sb_r, sb_l = self.make_arc(b_r, b_l, uvb)
        arc_a, sa_l, sa_r = self.make_arc(a_l, a_r, uva)
        self.dim_point(arc_a.centerSketchPoint, a)
        self.dim_point(arc_b.centerSketchPoint, b)
        l1 = self.sk.sketchCurves.sketchLines.addByTwoPoints(sa_r, sb_r)
        l2 = self.sk.sketchCurves.sketchLines.addByTwoPoints(sb_l, sa_l)
        half = (w['e'] if _is_simple(w['e']) else '(%s)' % w['e']) + ' / 2'
        for arc, uvc in ((arc_a, uva), (arc_b, uvb)):
            d = self.dims.addRadialDimension(arc, self.text_pt(uvc, -r - 1, r + 1))
            d.parameter.expression = half
        for ln in (l1, l2):
            self.cons.addTangent(ln, arc_a)
            self.cons.addTangent(ln, arc_b)


def _is_simple(text):
    return all(ch.isalnum() or ch in '_.' for ch in str(text).strip())


def open_saved(plan):
    """Open an already-made Jig document (work folder, off the never-edit list) unmodified, so a
    read-only import can read it; nothing is changed. close_saved closes it again, in its own step."""
    t0 = time.time()
    r = Runner(plan)
    proj, folder = r.guard()
    no_modified_open(r.app)
    doc, df, opened = open_doc(r.app, proj, path_of(folder), plan['doc_name'], load_target(plan))
    print('JIG_OPEN ' + json.dumps({'ok': True, 'document': df.name, 'version': df.latestVersionNumber,
                                    'opened': opened, 'time_s': time.time() - t0}, separators=(',', ':')))


def close_saved(plan):
    """Close the plan's document if it is open. It must have no unsaved changes: a read-only step
    changes nothing, so a modified one means something else touched it; it is closed unsaved anyway."""
    r = Runner(plan)
    proj, folder = r.guard()
    hits = [d for d in r.app.documents if d.dataFile is not None and d.dataFile.name == plan['doc_name']
            and d.dataFile.parentProject.id == proj.id and d.dataFile.parentFolder.id == folder.id]
    dirty = [d.isModified for d in hits]
    for d in hits:
        close_doc(d)
    print('JIG_CLOSE ' + json.dumps({'ok': not any(dirty), 'closed': len(hits), 'had_unsaved_changes': any(dirty)},
                                    separators=(',', ':')))


def live_params(plan):
    """Change user parameters in an already-made Jig document (asserted to be in the work folder and
    off the never-edit list), recompute, measure, restore."""
    t0 = time.time()
    r = Runner(plan)
    proj, folder = r.guard()
    app = r.app
    no_modified_open(app)
    t = load_target(plan)
    doc, df, _ = open_doc(app, proj, path_of(folder), plan['doc_name'], t)
    try:
        out = _live_params(r, plan, doc, df, t0)
    except BaseException:
        close_doc(doc)
        raise
    close_doc(doc, saved=True)
    out['closed'] = True
    print('JIG_LIVE_PARAMS ' + json.dumps(out, separators=(',', ':')))


def _live_params(r, plan, doc, df, t0):
    r.design = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
    ups = r.design.userParameters
    before = {}
    for name, expr in plan['set'].items():
        p = ups.itemByName(name)
        if p is None:
            raise Exception('no user parameter %r' % name)
        before[name] = p.expression
        p.expression = expr_text(expr, plan['kinds'][name])
    changed = r.metrics()
    t_changed = time.time() - t0
    bad = unhealthy(r.design.timeline)
    for name, expr in before.items():
        ups.itemByName(name).expression = expr
    restored = r.metrics()
    saved = doc.save('Jig live parameter check (parameters restored)')
    out = {'ok': True, 'document': df.name, 'set': plan['set'], 'before': before, 'changed': changed,
           'unhealthy_after_change': bad, 'restored': restored, 'saved': bool(saved),
           'time_s': {'change_and_recompute': t_changed, 'total': time.time() - t0}}
    if not saved:
        raise Exception('save failed')
    return out
