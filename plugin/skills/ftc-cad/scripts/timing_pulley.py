"""timing_pulley.py: parametric printable HTD timing pulley for printed TPU belts.

Run it from disk with a short loader (not read-only). Fill in the two absolute paths:

    import sys, importlib
    sys.path.insert(0, '<absolute path to ftc-cad/scripts>')
    import fcad; importlib.reload(fcad)
    fcad.use_team('<absolute path to jig-team.json>')
    path = '<absolute path to ftc-cad/scripts>/timing_pulley.py'
    exec(compile(open(path).read(), path, 'exec'))
    CFG.update({'name': '...'})

It creates a NEW document with the pulley axis along Z and one flange face on Z = 0 (print
orientation: axis vertical so torque shears in the layer plane, 45 degree flanges so no supports),
and saves it into CFG['folder'] in the team's work folder.

Geometry (tested on real FTC pulleys, 16T and 24T):
  OutsideDia = Teeth * Pitch / PI - 1.6 mm, round grooves centred 0.55 mm below the OD,
  groove radius = belt tooth 1.6 mm + a print clearance (0.2 mm by default: grooves modelled at exactly
  the tooth radius had to be widened after the build), flanges FlangeRim thick plus a 45 degree ramp.
  Bore: 'hex' = drive fit on an 8 mm REX shaft (7.0 mm across flats), 'round' = free spin on it.
  Bore sizes come from fits_mm in jig-team.json when the team has coupon results, else starting values.
  On a belt between two shafts, key only one pulley (hex) and let the other spin free (round):
  a toothed belt between two driven shafts over-constrains them.
"""
import math
import adsk.core, adsk.fusion
try:
    import fcad   # already imported, reloaded and given the team settings by the loader; no reload here,
except ImportError:   # because a reload would drop the use_team() settings
    raise Exception('load fcad first: sys.path.insert(0, <ftc-cad/scripts>), import fcad, fcad.use_team(<jig-team.json>), then exec this file')

CFG = {
    'name': 'TEST pulley - 16T - hex',
    'folder': 'tests',                                # one of fusion.work_subfolders
    'save': True,
    'teeth': 16, 'pitch_mm': 5.0,
    'groove_r_mm': None, 'groove_depth_mm': 0.55,    # None: 1.6 + fits_mm.groove_extra_r (0.2); groove centre this far below the OD
    'flange_dia_mm': 29.0, 'flange_rim_mm': 1.0,      # flange OD and its flat rim thickness
    'length_mm': 19.8,                                # overall length along the axis
    'bore': 'hex', 'hex_af_mm': None, 'round_bore_mm': None, 'bore_chamfer_mm': 0.4,   # None: from fits_mm
    'description': 'Printed PETG HTD pulley. Axis vertical, no supports.',
}


def run(_context: str):
    c = dict(CFG)
    if c['groove_r_mm'] is None:
        c['groove_r_mm'] = 1.6 + fcad.fit('groove_extra_r', 0.2)
    if c['bore'] == 'hex' and c['hex_af_mm'] is None:
        c['hex_af_mm'] = fcad.fit('rex8_hex_drive_af', 7.2)
    if c['bore'] != 'hex' and c['round_bore_mm'] is None:
        c['round_bore_mm'] = fcad.fit('rex8_round_free', 8.3)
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
    hexb = c['bore'] == 'hex'
    up.add('Teeth', S(str(c['teeth'])), '', 'Number of grooves')
    up.add('Pitch', S('%g mm' % c['pitch_mm']), 'mm', 'Belt pitch (HTD 5 mm)')
    up.add('OutsideDia', S('Teeth * Pitch / PI - 1.6 mm'), 'mm', 'Belt track diameter (pitch diameter - 1.6)')
    up.add('GrooveRadius', S('%g mm' % c['groove_r_mm']), 'mm', 'Groove radius (belt tooth 1.45-1.6 plus print clearance)')
    up.add('GrooveDepth', S('%g mm' % c['groove_depth_mm']), 'mm', 'Groove centre below the OD')
    up.add('FlangeDia', S('%g mm' % c['flange_dia_mm']), 'mm', 'Flange outside diameter')
    up.add('FlangeRim', S('%g mm' % c['flange_rim_mm']), 'mm', 'Flat rim thickness of each flange')
    up.add('TotalLength', S('%g mm' % c['length_mm']), 'mm', 'Overall length along the axis')
    up.add('Ramp', S('(FlangeDia - OutsideDia) / 2'), 'mm', '45 degree flange ramp height')
    if hexb:
        up.add('BoreSize', S('%g mm' % c['hex_af_mm']), 'mm', 'Hex bore across flats (drive fit on 8 mm REX, 7.0 AF); tune from the fit coupon')
    else:
        up.add('BoreSize', S('%g mm' % c['round_bore_mm']), 'mm', 'Round bore diameter (free spin on 8 mm shaft); tune from the fit coupon')
    up.add('BoreChamfer', S('%g mm' % c['bore_chamfer_mm']), 'mm', 'Chamfer on both bore mouths')

    OD = c['teeth'] * c['pitch_mm'] / math.pi - 1.6
    Rf = c['flange_dia_mm'] / 20.0; Ro = OD / 20.0
    L = c['length_mm'] / 10.0; rim = c['flange_rim_mm'] / 10.0
    if Rf <= Ro:
        raise Exception('flange diameter %.2f must be larger than the OD %.2f' % (c['flange_dia_mm'], OD))
    ext = root.features.extrudeFeatures
    xy = root.xYConstructionPlane
    POS = adsk.fusion.ExtentDirections.PositiveExtentDirection
    H = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation

    # 1. blank: cylinder at flange diameter, full length
    sk = root.sketches.add(xy); sk.name = 'Blank'
    cb = sk.sketchCurves.sketchCircles.addByCenterRadius(sk.originPoint, Rf)
    sk.sketchDimensions.addDiameterDimension(cb, P(Rf, Rf, 0)).parameter.expression = 'FlangeDia'
    ei = ext.createInput(sk.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(S('TotalLength')), POS)
    blank = ext.add(ei); blank.name = 'Extrude blank'
    body = blank.bodies.item(0); body.name = 'Pulley'

    # 2. cut the belt track between the flange rims (annulus OD..FlangeDia+)
    pin = root.constructionPlanes.createInput(); pin.setByOffset(xy, S('FlangeRim'))
    pl = root.constructionPlanes.add(pin); pl.name = 'Track cut start'
    sk = root.sketches.add(pl); sk.name = 'Track cut'
    o = sk.originPoint
    c1 = sk.sketchCurves.sketchCircles.addByCenterRadius(o, Ro)
    c2 = sk.sketchCurves.sketchCircles.addByCenterRadius(o, Rf + 0.2)
    sk.sketchDimensions.addDiameterDimension(c1, P(Ro, 0.2, 0)).parameter.expression = 'OutsideDia'
    sk.sketchDimensions.addDiameterDimension(c2, P(Rf, 0.4, 0)).parameter.expression = 'FlangeDia + 4 mm'
    prof = [p for p in sk.profiles if p.profileLoops.count == 2][0]
    ei = ext.createInput(prof, adsk.fusion.FeatureOperations.CutFeatureOperation)
    ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(S('TotalLength - 2 * FlangeRim')), POS)
    ei.participantBodies = [body]
    tcut = ext.add(ei); tcut.name = 'Cut track'

    # 3. 45 degree ramps: equal chamfer on the two inside corners (adds material)
    edges = adsk.core.ObjectCollection.create()
    for e in body.edges:
        g = e.geometry
        if isinstance(g, adsk.core.Circle3D) and abs(g.radius - Ro) < 1e-4 and (abs(g.center.z - rim) < 1e-4 or abs(g.center.z - (L - rim)) < 1e-4):
            edges.add(e)
    if edges.count != 2:
        raise Exception('ramp edge count %d != 2' % edges.count)
    chi = root.features.chamferFeatures.createInput2()
    chi.chamferEdgeSets.addEqualDistanceChamferEdgeSet(edges, S('Ramp'), False)
    ch = root.features.chamferFeatures.add(chi); ch.name = 'Flange ramps 45 deg'

    # 4. one groove, patterned, over the flat track only
    pin = root.constructionPlanes.createInput(); pin.setByOffset(xy, S('FlangeRim + Ramp'))
    gpl = root.constructionPlanes.add(pin); gpl.name = 'Track start'
    sk = root.sketches.add(gpl); sk.name = 'Groove'
    o = sk.originPoint
    rg = Ro - c['groove_depth_mm'] / 10.0
    gc = sk.sketchCurves.sketchCircles.addByCenterRadius(P(rg, 0, 0), c['groove_r_mm'] / 10.0)
    sk.geometricConstraints.addHorizontalPoints(o, gc.centerSketchPoint)
    sk.sketchDimensions.addDistanceDimension(o, gc.centerSketchPoint, H, P(rg / 2, -0.4, 0)).parameter.expression = 'OutsideDia / 2 - GrooveDepth'
    sk.sketchDimensions.addRadialDimension(gc, P(rg, 0.3, 0)).parameter.expression = 'GrooveRadius'
    gprofs = [p for p in sk.profiles]
    ei = ext.createInput(gprofs[0] if len(gprofs) == 1 else _coll(gprofs), adsk.fusion.FeatureOperations.CutFeatureOperation)
    ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(S('TotalLength - 2 * (FlangeRim + Ramp)')), POS)
    ei.participantBodies = [body]
    gcut = ext.add(ei); gcut.name = 'Cut groove'
    coll = adsk.core.ObjectCollection.create(); coll.add(gcut)
    pats = root.features.circularPatternFeatures
    pi = pats.createInput(coll, root.zConstructionAxis)
    pi.quantity = S('Teeth'); pi.totalAngle = S('360 deg'); pi.isSymmetric = False
    pf = pats.add(pi); pf.name = 'Pattern grooves'

    # 5. bore
    sk = root.sketches.add(xy); sk.name = 'Bore'
    o = sk.originPoint
    if hexb:
        lines = sk.sketchCurves.sketchLines.addScribedPolygon(o, 6, 0.0, c['hex_af_mm'] / 20.0, False)
        if lines is None or lines.count != 6:
            raise Exception('hex polygon failed')
        sk.sketchDimensions.addOffsetDimension(lines.item(0), lines.item(3), P(0, 0.6, 0)).parameter.expression = 'BoreSize'
    else:
        bc = sk.sketchCurves.sketchCircles.addByCenterRadius(o, c['round_bore_mm'] / 20.0)
        sk.sketchDimensions.addDiameterDimension(bc, P(0.3, 0.3, 0)).parameter.expression = 'BoreSize'
    bprof = [p for p in sk.profiles if p.profileLoops.count == 1 and p.areaProperties().area < 1.0]
    if len(bprof) != 1:
        raise Exception('bore profile count %d' % len(bprof))
    ei = ext.createInput(bprof[0], adsk.fusion.FeatureOperations.CutFeatureOperation)
    ei.setOneSideExtent(adsk.fusion.ThroughAllExtentDefinition.create(), POS)
    ei.participantBodies = [body]
    bcut = ext.add(ei); bcut.name = 'Cut bore'

    # 6. chamfer both bore mouths
    edges = adsk.core.ObjectCollection.create()
    for f in bcut.sideFaces:
        for e in f.edges:
            bb = e.boundingBox
            if (abs(bb.minPoint.z) < 1e-6 and abs(bb.maxPoint.z) < 1e-6) or (abs(bb.minPoint.z - L) < 1e-6 and abs(bb.maxPoint.z - L) < 1e-6):
                if not any(x == e for x in edges):
                    edges.add(e)
    if edges.count:
        chi = root.features.chamferFeatures.createInput2()
        chi.chamferEdgeSets.addEqualDistanceChamferEdgeSet(edges, S('BoreChamfer'), False)
        root.features.chamferFeatures.add(chi).name = 'Bore chamfers'

    if root.bRepBodies.count != 1:
        raise Exception('expected 1 body, got %d' % root.bRepBodies.count)
    b = root.bRepBodies.item(0)
    bb = b.boundingBox
    print('built %r: OD %.3f mm, volume %.2f cm3, box %s -> %s mm' % (b.name, OD, b.volume, fcad.mm(bb.minPoint), fcad.mm(bb.maxPoint)))


def _coll(items):
    c = adsk.core.ObjectCollection.create()
    for i in items:
        c.add(i)
    return c
