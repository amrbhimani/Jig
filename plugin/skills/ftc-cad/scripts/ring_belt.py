"""ring_belt.py: parametric printed TPU timing belt, modelled as a ROUND RING (its free print shape).

Run it from disk with a short loader (not read-only). Fill in the two absolute paths:

    import sys, importlib
    sys.path.insert(0, '<absolute path to ftc-cad/scripts>')
    import fcad; importlib.reload(fcad)
    fcad.use_team('<absolute path to jig-team.json>')
    path = '<absolute path to ftc-cad/scripts>/ring_belt.py'
    exec(compile(open(path).read(), path, 'exec'))
    CFG.update({'name': '...'})

It creates a NEW document, builds the belt flat on Z = 0 (width along Z, printed on edge so bending
round a pulley never peels layers apart), and saves it into CFG['folder'], a subfolder of the team's
work folder. It never touches an existing document.

Why a ring: a printed belt must be printed in its relaxed free shape. A belt modelled in its installed
racetrack shape cannot be printed as a working belt; that mistake cost a print attempt.

Geometry (HTD 5 mm by default, tested on two real FTC belts, 59 and 72 teeth):
  pitch length = Teeth * PitchInstalled / (1 + StretchPercent/100)   (printed slightly short)
  backing band centred on the pitch circle, round teeth inside, tapered fins with a half-round tip outside.
Everything is driven by user parameters: change Teeth, FinCount, FinLength... and the model rebuilds.

StretchPercent: 0.5 by default. Belts printed 2% short on fixed centres were so tight the motor would not
turn: a toothed belt drives through its teeth and needs only enough tension not to skip. Never above 1%
without a strip test (see references/printed-belts.md).
"""
import math
import adsk.core, adsk.fusion
try:
    import fcad   # already imported, reloaded and given the team settings by the loader; no reload here,
except ImportError:   # because a reload would drop the use_team() settings
    raise Exception('load fcad first: sys.path.insert(0, <ftc-cad/scripts>), import fcad, fcad.use_team(<jig-team.json>), then exec this file')

CFG = {
    'name': 'TEST ring belt - 59 teeth',
    'folder': 'tests',                # one of fusion.work_subfolders in jig-team.json
    'save': True,
    'teeth': 59, 'pitch_mm': 5.0, 'stretch_pct': 0.5,   # 2% was too tight to run; max 1% without a strip test
    'width_mm': 12.0, 'backing_mm': 1.6,
    'tooth_r_mm': 1.45, 'tooth_offset_mm': 1.35,   # tooth centre this far inside the pitch circle
    'fins': 8, 'fin_len_mm': 53.0, 'fin_root_mm': 4.5, 'fin_tip_mm': 2.2,   # fins = 0 for a plain belt
    'fin_fillet_mm': 0.0,             # root fillet where each fin meets the back; 0 = none
    # FinLength is measured from the back surface and is NOT shrunk by StretchPercent:
    # the stretch only lengthens the belt along its loop, the fins keep their height.
    'description': 'Printed TPU 95A ring belt. Free print shape, printed 0.5% short.',
}


def run(_context: str):
    c = CFG
    target = fcad.work_folder(c['folder'])
    for f in target.dataFiles:
        if f.name == c['name']:
            raise Exception('a document named %r already exists in %s; change CFG name' % (c['name'], target.name))
    app = fcad.app()
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    if app.activeDocument != doc or doc.dataFile is not None:
        raise Exception('the new document is not active')
    fcad.guard_write(new_doc=True)
    build(doc, c)
    if c['save']:
        if app.activeDocument != doc:
            raise Exception('active document changed before save')
        doc.saveAs(c['name'], target, c['description'], '')
        print('saved %r in %s/%s' % (c['name'], '/'.join(fcad.team().work_folder), target.name))


def build(doc, c):
    des = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
    des.designType = adsk.fusion.DesignTypes.ParametricDesignType
    des.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    root = des.rootComponent
    up = des.userParameters
    S = adsk.core.ValueInput.createByString
    P = adsk.core.Point3D.create
    up.add('Teeth', S(str(c['teeth'])), '', 'Number of belt teeth')
    up.add('PitchInstalled', S('%g mm' % c['pitch_mm']), 'mm', 'Tooth pitch when installed (HTD 5 mm)')
    up.add('StretchPercent', S('%g' % c['stretch_pct']), '', 'Printed this % short. 0.5 by default; 2 was too tight to run')
    up.add('PitchRadius', S('Teeth * PitchInstalled / (1 + StretchPercent / 100) / (2 * PI)'), 'mm', 'Pitch circle radius of the printed ring')
    up.add('BeltWidth', S('%g mm' % c['width_mm']), 'mm', 'Belt width, along Z (print height)')
    up.add('Backing', S('%g mm' % c['backing_mm']), 'mm', 'Backing band thickness, centred on the pitch circle')
    up.add('ToothRadius', S('%g mm' % c['tooth_r_mm']), 'mm', 'Round tooth radius')
    up.add('ToothOffset', S('%g mm' % c['tooth_offset_mm']), 'mm', 'Tooth centre inside the pitch circle by this much')
    nf = int(c['fins'])
    if nf > 0:
        up.add('FinCount', S(str(nf)), '', 'Number of fins')
        up.add('FinLength', S('%g mm' % c['fin_len_mm']), 'mm', 'Fin tip distance beyond the back surface')
        up.add('FinRoot', S('%g mm' % c['fin_root_mm']), 'mm', 'Fin thickness at the root')
        up.add('FinTip', S('%g mm' % c['fin_tip_mm']), 'mm', 'Fin tip thickness (half-round tip)')

    k = 1 + c['stretch_pct'] / 100.0
    Rp = c['teeth'] * c['pitch_mm'] / k / (2 * math.pi) / 10.0     # cm, for initial geometry
    hb = c['backing_mm'] / 20.0
    ext = root.features.extrudeFeatures
    xy = root.xYConstructionPlane
    H = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
    Vt = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation
    dist = adsk.fusion.DistanceExtentDefinition.create(S('BeltWidth'))
    POS = adsk.fusion.ExtentDirections.PositiveExtentDirection

    # backing band: two concentric circles on the origin
    sk = root.sketches.add(xy); sk.name = 'Backing band'
    o = sk.originPoint
    ci = sk.sketchCurves.sketchCircles.addByCenterRadius(o, Rp - hb)
    co = sk.sketchCurves.sketchCircles.addByCenterRadius(o, Rp + hb)
    sk.sketchDimensions.addDiameterDimension(ci, P(0, Rp * 0.5, 0)).parameter.expression = '2 * (PitchRadius - Backing / 2)'
    sk.sketchDimensions.addDiameterDimension(co, P(0, Rp * 1.2, 0)).parameter.expression = '2 * (PitchRadius + Backing / 2)'
    prof = [p for p in sk.profiles if p.profileLoops.count == 2]
    if len(prof) != 1:
        raise Exception('band profile not found')
    ei = ext.createInput(prof[0], adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    ei.setOneSideExtent(dist, POS)
    band = ext.add(ei); band.name = 'Extrude backing band'
    body = band.bodies.item(0); body.name = 'Belt ring'

    # one tooth, patterned
    sk = root.sketches.add(xy); sk.name = 'Tooth'
    o = sk.originPoint
    tc = sk.sketchCurves.sketchCircles.addByCenterRadius(P(Rp - c['tooth_offset_mm'] / 10.0, 0, 0), c['tooth_r_mm'] / 10.0)
    sk.geometricConstraints.addHorizontalPoints(o, tc.centerSketchPoint)
    sk.sketchDimensions.addDistanceDimension(o, tc.centerSketchPoint, H, P(Rp * 0.5, -0.5, 0)).parameter.expression = 'PitchRadius - ToothOffset'
    sk.sketchDimensions.addDiameterDimension(tc, P(Rp, 0.5, 0)).parameter.expression = '2 * ToothRadius'
    ei = ext.createInput(sk.profiles.item(0), adsk.fusion.FeatureOperations.JoinFeatureOperation)
    ei.setOneSideExtent(dist, POS); ei.participantBodies = [body]
    tooth = ext.add(ei); tooth.name = 'Extrude tooth'
    _pattern(root, tooth, 'Teeth', 'Pattern teeth')

    # one fin, patterned
    if nf > 0:
        TR = c['fin_root_mm'] / 10.0; TT = c['fin_tip_mm'] / 10.0
        cx = Rp + hb + c['fin_len_mm'] / 10.0 - TT / 2
        sk = root.sketches.add(xy); sk.name = 'Fin'
        o = sk.originPoint
        L = sk.sketchCurves.sketchLines
        GC = sk.geometricConstraints; D = sk.sketchDimensions
        axis = L.addByTwoPoints(o, P(cx + TT, 0, 0)); axis.isConstruction = True
        GC.addHorizontal(axis)
        arc = sk.sketchCurves.sketchArcs.addByCenterStartSweep(P(cx, 0, 0), P(cx, -TT / 2, 0), math.pi)
        l1 = L.addByTwoPoints(P(Rp, -TR / 2, 0), arc.startSketchPoint)
        l2 = L.addByTwoPoints(arc.endSketchPoint, P(Rp, TR / 2, 0))
        L.addByTwoPoints(l2.endSketchPoint, l1.startSketchPoint)
        GC.addCoincident(arc.centerSketchPoint, axis)
        GC.addVerticalPoints(arc.startSketchPoint, arc.centerSketchPoint)
        GC.addVerticalPoints(arc.endSketchPoint, arc.centerSketchPoint)
        GC.addSymmetry(l1.startSketchPoint, l2.endSketchPoint, axis)
        D.addRadialDimension(arc, P(cx + TT, 0.3, 0)).parameter.expression = 'FinTip / 2'
        D.addDistanceDimension(o, arc.centerSketchPoint, H, P(cx / 2, -1.0, 0)).parameter.expression = 'PitchRadius + Backing / 2 + FinLength - FinTip / 2'
        D.addDistanceDimension(o, l1.startSketchPoint, H, P(Rp / 2, -1.5, 0)).parameter.expression = 'PitchRadius'
        D.addDistanceDimension(l1.startSketchPoint, l2.endSketchPoint, Vt, P(Rp - 0.3, 0, 0)).parameter.expression = 'FinRoot'
        profs = [p for p in sk.profiles]
        if len(profs) != 1:
            raise Exception('fin profile count %d' % len(profs))
        ei = ext.createInput(profs[0], adsk.fusion.FeatureOperations.JoinFeatureOperation)
        ei.setOneSideExtent(dist, POS); ei.participantBodies = [body]
        fin = ext.add(ei); fin.name = 'Extrude fin'
        feats = [fin]
        if c.get('fin_fillet_mm', 0) > 0:
            up.add('FinRootFillet', S('%g mm' % c['fin_fillet_mm']), 'mm', 'Fillet where each fin meets the back')
            rb = Rp + hb
            edges = adsk.core.ObjectCollection.create()
            for e in body.edges:
                if not isinstance(e.geometry, adsk.core.Line3D):
                    continue
                p1 = e.startVertex.geometry; p2 = e.endVertex.geometry
                if abs(p1.x - p2.x) > 1e-5 or abs(p1.y - p2.y) > 1e-5:
                    continue          # not along Z
                if abs(math.hypot(p1.x, p1.y) - rb) < 1e-4 and abs(p1.y) < TR and p1.x > 0:
                    edges.add(e)
            if edges.count != 2:
                raise Exception('fin root edges found %d, expected 2' % edges.count)
            fi = root.features.filletFeatures.createInput()
            fi.edgeSetInputs.addConstantRadiusEdgeSet(edges, S('FinRootFillet'), True)
            fil = root.features.filletFeatures.add(fi); fil.name = 'Fin root fillet'
            feats.append(fil)
        _pattern(root, feats, 'FinCount', 'Pattern fins')

    if root.bRepBodies.count != 1:
        raise Exception('expected 1 body, got %d' % root.bRepBodies.count)
    b = root.bRepBodies.item(0)
    bb = b.boundingBox
    print('built %r: volume %.2f cm3, box %s -> %s mm' % (b.name, b.volume, fcad.mm(bb.minPoint), fcad.mm(bb.maxPoint)))


def _pattern(root, feature, qty_param, name):
    coll = adsk.core.ObjectCollection.create()
    for f in (feature if isinstance(feature, (list, tuple)) else [feature]):
        coll.add(f)
    pats = root.features.circularPatternFeatures
    pi = pats.createInput(coll, root.zConstructionAxis)
    pi.quantity = adsk.core.ValueInput.createByString(qty_param)
    pi.totalAngle = adsk.core.ValueInput.createByString('360 deg')
    pi.isSymmetric = False
    pf = pats.add(pi); pf.name = name
    return pf
