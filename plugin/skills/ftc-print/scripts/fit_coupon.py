"""fit_coupon.py: a flat test print that tells a team which modelled sizes fit on THEIR printer
and filament.

Each row is one feature (a clearance hole, a hex bore, a bearing seat, a heat-set insert hole...)
modelled at a ladder of sizes around the vendor's nominal size. The modelled size is engraved next
to each hole. Print it, try the real part in each hole, and record the size that gives the fit you
want. The difference between that size and the nominal size is the fit allowance for that
printer + material + orientation. It goes in the team config (see the ftc-print SKILL.md).

Two ways to use it:

1. Outside Fusion, to see the layout and get a blank results table:

       python3 fit_coupon.py                 # lists the presets
       python3 fit_coupon.py gobilda         # layout, size and a results template
       python3 fit_coupon.py gobilda --json  # same, as JSON

2. Inside Fusion (through the Fusion MCP or Scripts and Add-Ins). Load the file and call
   build_coupon(); it makes a NEW, unsaved document, so nothing existing is touched:

       path = '<absolute path to>/fit_coupon.py'
       exec(compile(open(path).read(), path, 'exec'))
       build_coupon('gobilda', material='PETG')
       # or: build_coupon('custom', rows=[...]), see PRESETS for the row format

   Save the new document wherever the team keeps test prints, then export it.

Nominal sizes come from the ftc-parts skill (vendor drawings and standards). The ladders around
them are search ranges, not recommendations: the right answer is whatever fits on your printer.

Status: the layout code runs and is checked outside Fusion. The Fusion build has NOT yet been run
in Fusion in this generic form (it is adapted from a team's coupon script that was). Check the
first build with a screenshot and a section through one hole of each kind before printing.
"""

import json
import math
import sys

# ---------------------------------------------------------------------------
# Presets. Each row:
#   tag      short engraved label (<= 4 characters fits the label column)
#   key      the key in the team config's fits_mm this row calibrates (see SKILL.md, "Team config")
#   kind     'round' | 'hex' | 'dshaft' | 'insert' | 'horizontal'
#   nominal  vendor size in mm (diameter; across flats for hex), with its source
#   sizes    modelled sizes to print, mm
#   extra    kind-specific settings
# ---------------------------------------------------------------------------

PRESETS = {
    'gobilda': {
        'title': 'goBILDA fits: M3 and M4 clearance, 8 mm REX hex, 8 mm round, 14 mm bearing seat',
        'rows': [
            {'tag': 'M3', 'key': 'm3_clear', 'kind': 'round', 'nominal': 3.0,
             'source': 'M3 screw; ISO 273 clearance fine/medium/coarse 3.2/3.4/3.6 (ftc-parts standards.md)',
             'sizes': [3.1, 3.2, 3.3, 3.4, 3.5, 3.6]},
            {'tag': 'M4', 'key': 'm4_clear', 'kind': 'round', 'nominal': 4.0,
             'source': 'M4 screw; ISO 273 clearance fine/medium/coarse 4.3/4.5/4.8 (ftc-parts standards.md)',
             'sizes': [4.2, 4.3, 4.4, 4.5, 4.6, 4.7]},
            {'tag': 'REX', 'key': 'rex8_hex_drive_af', 'kind': 'hex', 'nominal': 7.0,
             'source': 'goBILDA 8 mm REX, 7 mm across flats (ftc-parts gobilda.md)',
             'sizes': [7.0, 7.1, 7.2, 7.3, 7.4]},
            {'tag': '8R', 'key': 'rex8_round_free', 'kind': 'round', 'nominal': 8.0,
             'source': 'goBILDA 8 mm round shaft / REX tips ground to 8 mm (ftc-parts gobilda.md)',
             'sizes': [8.0, 8.1, 8.2, 8.3, 8.4, 8.5]},
            {'tag': 'BRG', 'key': 'bearing14_press', 'kind': 'round', 'nominal': 14.0,
             'source': 'goBILDA 1611/1601 flanged bearing, 14 mm OD (ftc-parts gobilda.md)',
             'sizes': [13.9, 13.95, 14.0, 14.05, 14.1, 14.15]},
        ],
    },
    'rev': {
        'title': 'REV fits: M3 clearance, 5 mm hex, 9 mm bearing seat',
        'rows': [
            {'tag': 'M3', 'key': 'm3_clear', 'kind': 'round', 'nominal': 3.0,
             'source': 'M3 screw; ISO 273 clearance fine/medium/coarse 3.2/3.4/3.6 (ftc-parts standards.md)',
             'sizes': [3.1, 3.2, 3.3, 3.4, 3.5, 3.6]},
            {'tag': 'HEX5', 'key': 'rev5_hex_drive_af', 'kind': 'hex', 'nominal': 5.0,
             'source': 'REV 5 mm hex; mating REV bearing bore is 5.0 across flats (ftc-parts rev.md)',
             'sizes': [5.0, 5.1, 5.2, 5.3, 5.4]},
            {'tag': '5R', 'key': 'rev5_round_free', 'kind': 'round', 'nominal': 5.77,
             'source': 'round bore over a 5 mm hex: corner size not published by REV; 5.77 is the '
                       'sharp-corner geometric value (5 / cos 30 deg), so measure your shaft',
             'sizes': [5.8, 5.9, 6.0, 6.1, 6.2]},
            {'tag': 'BRG9', 'key': 'bearing9_press', 'kind': 'round', 'nominal': 9.0,
             'source': 'REV bearing seat 9 mm hole (ftc-parts rev.md); check your bearing OD',
             'sizes': [8.9, 8.95, 9.0, 9.05, 9.1, 9.15]},
        ],
    },
    'inserts': {
        'title': 'Heat-set insert holes (M3, M4) in bosses, plus 6 mm D-shaft',
        'rows': [
            {'tag': 'M3i', 'key': 'insert_m3_hole', 'kind': 'insert', 'nominal': 4.0,
             'source': 'CNC Kitchen / ruthex M3x5.7 hole 4.0 mm, min wall 1.6 (ftc-parts standards.md)',
             'sizes': [3.9, 4.0, 4.1, 4.2, 4.3, 4.4],
             'extra': {'insert_len': 5.7, 'wall': 2.4}},
            {'tag': 'M4i', 'key': 'insert_m4_hole', 'kind': 'insert', 'nominal': 5.6,
             'source': 'CNC Kitchen / ruthex M4x8.1 hole 5.6 mm, min wall 2.1 (ftc-parts standards.md)',
             'sizes': [5.5, 5.6, 5.7, 5.8, 5.9, 6.0],
             'extra': {'insert_len': 8.1, 'wall': 2.8}},
            {'tag': 'D6', 'key': 'd6_drive', 'kind': 'dshaft', 'nominal': 6.0,
             'source': 'goBILDA 6 mm D-shaft, 5.5 mm flat to round (ftc-parts gobilda.md)',
             'sizes': [6.0, 6.1, 6.2, 6.3],
             'extra': {'flat_depth': 0.5}},
        ],
    },
    'horizontal': {
        'title': 'Horizontal holes (axis parallel to the bed), teardrop, in a standing rib',
        'rows': [
            {'tag': 'M4h', 'key': 'm4_clear_horiz', 'kind': 'horizontal', 'nominal': 4.0,
             'source': 'M4 screw, hole printed sideways', 'sizes': [4.2, 4.3, 4.4, 4.5, 4.6, 4.7],
             'extra': {'teardrop': True}},
            {'tag': '8Rh', 'key': 'rex8_round_free_horiz', 'kind': 'horizontal', 'nominal': 8.0,
             'source': '8 mm shaft, hole printed sideways', 'sizes': [8.0, 8.1, 8.2, 8.3, 8.4, 8.5],
             'extra': {'teardrop': True}},
        ],
    },
}

GEOM = {
    'thickness_mm': 4.0,     # plate; bearing seats are tested 4 mm deep
    'engrave_mm': 0.6,
    'text_h_mm': 2.6,
    'margin_mm': 4.0,
    'label_col_mm': 13.0,
    'hole_gap_mm': 5.0,      # web between neighbouring holes in a row
    'row_gap_mm': 9.0,       # room above each hole for its engraved size
    'rib_depth_mm': 6.0,     # horizontal-hole rib, thickness along the hole axis
    'rib_cover_mm': 3.0,     # material above and below a horizontal hole
    'chamfer_mm': 0.5,       # bottom outside edges, against elephant's foot
}


def fmt(s):
    t = ('%.2f' % s).rstrip('0').rstrip('.')
    return t


def _row_feature_width(row):
    big = max(row['sizes'])
    if row['kind'] == 'hex':
        big = big / math.cos(math.radians(30))          # across corners
    if row['kind'] == 'insert':
        big = big + 2 * row.get('extra', {}).get('wall', 2.5)
    return big


def layout(preset='gobilda', rows=None, geom=None):
    """Pure-Python layout. Returns a dict with the plate size and every feature's position (mm).
    The XY plane is the bed; Z up. Rows run top to bottom in the order given."""
    g = dict(GEOM)
    if geom:
        g.update(geom)
    if rows is None:
        rows = PRESETS[preset]['rows']
    T = g['thickness_mm']
    placed = []
    widths = []
    heights = []
    for row in rows:
        fw = _row_feature_width(row)
        pitch = fw + g['hole_gap_mm']
        widths.append(g['label_col_mm'] + pitch * len(row['sizes']))
        if row['kind'] == 'horizontal':
            heights.append(g['rib_depth_mm'] + g['row_gap_mm'])
        else:
            heights.append(fw + g['row_gap_mm'])
    W = 2 * g['margin_mm'] + max(widths)
    H = 2 * g['margin_mm'] + sum(heights)
    y_top = H - g['margin_mm']
    for row, rh in zip(rows, heights):
        fw = _row_feature_width(row)
        pitch = fw + g['hole_gap_mm']
        y_row = y_top - rh
        # hole centre sits low in the band; the size label goes above it
        if row['kind'] == 'horizontal':
            yc = y_row + g['rib_depth_mm'] / 2.0
        else:
            yc = y_row + fw / 2.0 + 1.0
        label_y = y_row + rh - g['text_h_mm'] / 2.0 - 1.5
        holes = []
        for i, s in enumerate(row['sizes']):
            x = g['margin_mm'] + g['label_col_mm'] + (i + 0.5) * pitch
            h = {'x': x, 'y': yc, 'size': s, 'label': fmt(s), 'label_x': x, 'label_y': label_y}
            if row['kind'] == 'insert':
                ex = row.get('extra', {})
                h['boss_d'] = s + 2 * ex.get('wall', 2.5)
                h['boss_top'] = max(T, ex.get('insert_len', T) + 1.0)
            if row['kind'] == 'horizontal':
                h['z'] = T + g['rib_cover_mm'] + s / 2.0
            holes.append(h)
        r = {'tag': row['tag'], 'key': row['key'], 'kind': row['kind'], 'nominal': row['nominal'],
             'source': row.get('source', ''), 'extra': row.get('extra', {}), 'holes': holes,
             'tag_x': g['margin_mm'] + g['label_col_mm'] / 2.0, 'tag_y': yc}
        if row['kind'] == 'horizontal':
            x0 = g['margin_mm'] + g['label_col_mm']
            x1 = x0 + pitch * len(row['sizes'])
            # a teardrop's point stands r*sqrt(2) above the centre; keep rib_cover above that too
            big = max(row['sizes']) / 2.0
            roof = big * math.sqrt(2) if row.get('extra', {}).get('teardrop', True) else big
            r['rib'] = {'x0': x0, 'x1': x1, 'y0': y_row, 'y1': y_row + g['rib_depth_mm'],
                        'top': T + g['rib_cover_mm'] + big + roof + g['rib_cover_mm']}
            r['tag_y'] = y_row + rh - g['text_h_mm'] / 2.0 - 1.5
        placed.append(r)
        y_top = y_row
    return {'W': W, 'H': H, 'T': T, 'geom': g, 'rows': placed}


def estimate_volume_cm3(L):
    """Rough solid volume (plate + bosses + ribs - holes), for a print-time estimate."""
    v = L['W'] * L['H'] * L['T']
    for r in L['rows']:
        for h in r['holes']:
            if r['kind'] == 'insert':
                v += math.pi / 4 * h['boss_d'] ** 2 * (h['boss_top'] - L['T'])
                v -= math.pi / 4 * h['size'] ** 2 * h['boss_top']
            elif r['kind'] == 'horizontal':
                v -= math.pi / 4 * h['size'] ** 2 * L['geom']['rib_depth_mm']
            elif r['kind'] == 'hex':
                v -= 2 * math.sqrt(3) * (h['size'] / 2) ** 2 * L['T']
            else:
                v -= math.pi / 4 * h['size'] ** 2 * L['T']
        if 'rib' in r:
            rb = r['rib']
            v += (rb['x1'] - rb['x0']) * (rb['y1'] - rb['y0']) * (rb['top'] - L['T'])
    return v / 1000.0


def results_template(preset, L, printer='<printer>', material='<material + brand>'):
    """The block to fill in after printing. Copy the numbers into `fits_mm` in the team config
    (jig-team.json): each key holds the MODELLED size that gave the wanted fit, in mm. For a material
    other than the team default, put them under fits_mm.by_material["<material>"] instead."""
    fits = {r['key']: None for r in L['rows']}
    fits['source'] = 'coupon %s, %s, %s, <nozzle> nozzle, <layer> layers, <YYYY-MM-DD>' % (preset, material, printer)
    tried = {r['key']: {'nominal_mm': r['nominal'], 'tried': [h['size'] for h in r['holes']],
                        'notes': '<what fit how, e.g. "4.4 slides, 4.3 needs a screwdriver">'}
             for r in L['rows']}
    return {'fits_mm': fits, 'worksheet': tried}


# ---------------------------------------------------------------------------
# Fusion build. Everything below needs Fusion's adsk modules.
# ---------------------------------------------------------------------------

def build_coupon(preset='gobilda', rows=None, geom=None, material='PETG', name=None):
    """Make a new, unsaved Fusion document with the coupon. Returns the body."""
    import adsk.core
    import adsk.fusion
    L = layout(preset, rows, geom)
    app = adsk.core.Application.get()
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    if app.activeDocument != doc or doc.dataFile is not None:
        raise Exception('the new document is not the active, unsaved one; stopping')
    des = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
    des.designType = adsk.fusion.DesignTypes.ParametricDesignType
    des.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    root = des.rootComponent
    title = name or 'Fit coupon %s - %s - print 1' % (preset, material)
    root.name = title
    body = _build(root, L)
    body.name = title
    print('built %r: %.0f x %.0f mm plate, about %.1f cm3. Not saved: save it where your team keeps '
          'test prints.' % (title, L['W'], L['H'], estimate_volume_cm3(L)))
    return body


def _build(root, L):
    import adsk.core
    import adsk.fusion
    g = L['geom']
    T = L['T']
    S = adsk.core.ValueInput.createByString
    cm = lambda v: v / 10.0
    P = lambda x, y, z=0.0: adsk.core.Point3D.create(cm(x), cm(y), cm(z))
    ext = root.features.extrudeFeatures
    xy = root.xYConstructionPlane
    POS = adsk.fusion.ExtentDirections.PositiveExtentDirection
    NEG = adsk.fusion.ExtentDirections.NegativeExtentDirection
    NEW = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    JOIN = adsk.fusion.FeatureOperations.JoinFeatureOperation
    CUT = adsk.fusion.FeatureOperations.CutFeatureOperation

    def plane_at(z, name):
        pin = root.constructionPlanes.createInput()
        pin.setByOffset(xy, S('%g mm' % z))
        pl = root.constructionPlanes.add(pin)
        pl.name = name
        return pl

    def extrude_all(sk, op, dist_mm=None, direction=POS, through=False, bodies=None, name=''):
        coll = adsk.core.ObjectCollection.create()
        for pr in sk.profiles:
            coll.add(pr)
        if coll.count == 0:
            raise Exception('sketch %s has no profiles' % sk.name)
        ei = ext.createInput(coll, op)
        if through:
            ei.setAllExtent(direction)
        else:
            ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(S('%g mm' % dist_mm)), direction)
        if bodies:
            ei.participantBodies = bodies
        f = ext.add(ei)
        if name:
            f.name = name
        return f, coll.count

    # plate
    sk = root.sketches.add(xy); sk.name = 'Plate'
    sk.sketchCurves.sketchLines.addTwoPointRectangle(P(0, 0), P(L['W'], L['H']))
    f, _ = extrude_all(sk, NEW, T, name='Plate')
    body = f.bodies.item(0)

    # insert bosses and horizontal-hole ribs (joined before any hole is cut)
    top = plane_at(T, 'Plate top')
    bosses = [(h, r) for r in L['rows'] if r['kind'] == 'insert' for h in r['holes']]
    for h, r in bosses:
        sk = root.sketches.add(top); sk.name = 'Boss %s %s' % (r['tag'], h['label'])
        sk.sketchCurves.sketchCircles.addByCenterRadius(sk.modelToSketchSpace(P(h['x'], h['y'], T)), cm(h['boss_d'] / 2))
        extrude_all(sk, JOIN, h['boss_top'] - T, bodies=[body], name=sk.name)
    for r in L['rows']:
        if 'rib' not in r:
            continue
        rb = r['rib']
        sk = root.sketches.add(top); sk.name = 'Rib %s' % r['tag']
        sk.sketchCurves.sketchLines.addTwoPointRectangle(
            sk.modelToSketchSpace(P(rb['x0'], rb['y0'], T)), sk.modelToSketchSpace(P(rb['x1'], rb['y1'], T)))
        extrude_all(sk, JOIN, rb['top'] - T, bodies=[body], name=sk.name)

    # vertical holes: one sketch, every profile is a hole
    sk = root.sketches.add(xy); sk.name = 'Vertical holes'
    sk.isComputeDeferred = True
    n_vertical = 0
    for r in L['rows']:
        for h in r['holes']:
            x, y, s = h['x'], h['y'], h['size']
            if r['kind'] in ('round', 'insert'):
                sk.sketchCurves.sketchCircles.addByCenterRadius(P(x, y), cm(s / 2))
            elif r['kind'] == 'hex':
                # circumscribed: radius is the apothem = across flats / 2
                sk.sketchCurves.sketchLines.addScribedPolygon(P(x, y), 6, 0.0, cm(s / 2), False)
            elif r['kind'] == 'dshaft':
                rad = s / 2.0
                a = rad - r['extra'].get('flat_depth', 0.5)   # flat's distance from the centre
                c = math.sqrt(rad * rad - a * a)
                p1, p2 = P(x - c, y + a), P(x + c, y + a)
                sk.sketchCurves.sketchArcs.addByThreePoints(p1, P(x, y - rad), p2)
                sk.sketchCurves.sketchLines.addByTwoPoints(p1, p2)
            else:
                continue
            n_vertical += 1
    sk.isComputeDeferred = False
    if n_vertical:
        _, n = extrude_all(sk, CUT, direction=POS, through=True, bodies=[body], name='Cut vertical holes')
        if n != n_vertical:
            raise Exception('vertical hole profiles %d != holes %d: check the sketch' % (n, n_vertical))

    # horizontal holes (axis along Y), teardrop point up, on a plane through the rib's middle
    for r in L['rows']:
        if r['kind'] != 'horizontal':
            continue
        rb = r['rib']
        pin = root.constructionPlanes.createInput()
        pin.setByOffset(root.xZConstructionPlane, S('%g mm' % ((rb['y0'] + rb['y1']) / 2)))
        pl = root.constructionPlanes.add(pin); pl.name = 'Rib %s mid' % r['tag']
        ymid = (rb['y0'] + rb['y1']) / 2
        sk = root.sketches.add(pl); sk.name = 'Horizontal holes %s' % r['tag']
        sk.isComputeDeferred = True
        M = lambda x, z: sk.modelToSketchSpace(P(x, ymid, z))
        for h in r['holes']:
            rad = h['size'] / 2.0
            sk.sketchCurves.sketchCircles.addByCenterRadius(M(h['x'], h['z']), cm(rad))
            if r['extra'].get('teardrop', True):
                k = rad * math.sin(math.radians(45))
                apex = M(h['x'], h['z'] + rad * math.sqrt(2))
                sk.sketchCurves.sketchLines.addByTwoPoints(M(h['x'] - k, h['z'] + k), apex)
                sk.sketchCurves.sketchLines.addByTwoPoints(M(h['x'] + k, h['z'] + k), apex)
        sk.isComputeDeferred = False
        # every profile in this sketch lies inside a hole outline (circle or teardrop roof)
        coll = adsk.core.ObjectCollection.create()
        for pr in sk.profiles:
            coll.add(pr)
        ei = ext.createInput(coll, CUT)
        ei.setAllExtent(adsk.fusion.ExtentDirections.SymmetricExtentDirection)
        ei.participantBodies = [body]
        ext.add(ei).name = 'Cut horizontal holes %s' % r['tag']

    # engraved labels on the plate top
    sk = root.sketches.add(top); sk.name = 'Labels'
    texts = sk.sketchTexts
    th = cm(g['text_h_mm'])

    def add_text(s, x, y, w):
        a = sk.modelToSketchSpace(P(x - w / 2, y - g['text_h_mm'] * 0.75, T))
        b = sk.modelToSketchSpace(P(x + w / 2, y + g['text_h_mm'] * 0.75, T))
        ti = texts.createInput2(s, th)
        ti.setAsMultiLine(a, b, adsk.core.HorizontalAlignments.CenterHorizontalAlignment,
                          adsk.core.VerticalAlignments.MiddleVerticalAlignment, 0)
        return texts.add(ti)

    labels = []
    for r in L['rows']:
        pitch = (r['holes'][1]['x'] - r['holes'][0]['x']) if len(r['holes']) > 1 else 10.0
        for h in r['holes']:
            labels.append(add_text(h['label'], h['label_x'], h['label_y'], pitch - 1))
        labels.append(add_text(r['tag'], r['tag_x'], r['tag_y'], g['label_col_mm'] - 1))
    for t in labels:
        ei = ext.createInput(t, CUT)
        ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(S('%g mm' % g['engrave_mm'])), NEG)
        ei.participantBodies = [body]
        ext.add(ei)

    # chamfer the four bottom outside edges (hides elephant's foot)
    edges = adsk.core.ObjectCollection.create()
    W, H = cm(L['W']), cm(L['H'])
    for e in body.edges:
        bb = e.boundingBox
        if abs(bb.minPoint.z) > 1e-6 or abs(bb.maxPoint.z) > 1e-6:
            continue
        if not isinstance(e.geometry, adsk.core.Line3D):
            continue
        p1, p2 = e.startVertex.geometry, e.endVertex.geometry
        on_x = abs(p1.y - p2.y) < 1e-6 and (abs(p1.y) < 1e-6 or abs(p1.y - H) < 1e-6)
        on_y = abs(p1.x - p2.x) < 1e-6 and (abs(p1.x) < 1e-6 or abs(p1.x - W) < 1e-6)
        if on_x or on_y:
            edges.add(e)
    if edges.count == 4 and g['chamfer_mm'] > 0:
        chi = root.features.chamferFeatures.createInput2()
        chi.chamferEdgeSets.addEqualDistanceChamferEdgeSet(edges, S('%g mm' % g['chamfer_mm']), False)
        root.features.chamferFeatures.add(chi).name = 'Bottom edge chamfer'
    else:
        print('note: bottom edge chamfer skipped, found %d outside bottom edges' % edges.count)
    return body


def run(_context):
    """Entry point when run from Fusion's Scripts and Add-Ins dialog: builds the goBILDA preset."""
    build_coupon('gobilda')


# ---------------------------------------------------------------------------
# Command line: layout check and results template, no Fusion needed.
# ---------------------------------------------------------------------------

def _main(argv):
    if not argv or argv[0] not in PRESETS:
        print('presets:')
        for k, v in PRESETS.items():
            print('  %-11s %s' % (k, v['title']))
        print('usage: python3 fit_coupon.py <preset> [--json]')
        return 0 if not argv else 2
    preset = argv[0]
    L = layout(preset)
    if '--json' in argv:
        print(json.dumps({'layout': L, 'results_template': results_template(preset, L)}, indent=1))
        return 0
    print('%s: %s' % (preset, PRESETS[preset]['title']))
    print('plate %.1f x %.1f x %.1f mm, about %.1f cm3 of plastic' % (L['W'], L['H'], L['T'], estimate_volume_cm3(L)))
    for r in L['rows']:
        print('  %-5s %-10s nominal %-5s tries %s' % (r['tag'], r['kind'], fmt(r['nominal']),
                                                    ', '.join(h['label'] for h in r['holes'])))
        print('        source: %s' % r['source'])
    # sanity: nothing off the plate, no hole web under 1 mm
    for r in L['rows']:
        hs = r['holes']
        for a, b in zip(hs, hs[1:]):
            web = (b['x'] - a['x']) - _row_feature_width({'kind': r['kind'], 'sizes': [b['size']],
                                                          'extra': r['extra']})
            assert web >= 1.0, 'web under 1 mm in row %s' % r['tag']
        for h in hs:
            assert 0 < h['x'] < L['W'] and 0 < h['y'] < L['H'], 'hole off the plate in row %s' % r['tag']
    print('\nfill in after printing, then copy into the team config:')
    print(json.dumps(results_template(preset, L), indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(_main(sys.argv[1:]))
