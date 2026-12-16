# Read-only Fusion check for the motor bracket baseline case.
# Run through the Fusion MCP with readOnly: true after the build. Prints PASS/FAIL per check.
# Expected numbers: bench/format-trial/key/answers.json (closed form) and the part brief.
import adsk.core, adsk.fusion

NAME = 'Bench motor bracket'
VOLUME_MM3 = 8946.301
BBOX_MM = [-28, -20, 0, 28, 20, 24]
TOL = 0.01  # mm
HOLES = [(x, y) for x in (-16, -8, 0, 8, 16) for y in (-8, 0, 8)]
SLOT_ENDS = [(x, y) for x in (-12, 12) for y in (-15, 15)]
INSIDE = [(26, 0, 20), (-26, 0, 20), (0, -12, 2), (20, 18, 2)]
OUTSIDE = [(0, 0, 2), (0, 15, 2), (0, -15, 2), (6, 15, 2), (26, 10, 20), (27.5, 19.5, 2), (0, 0, 6)]


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (': ' + detail if detail else ''))
    return ok


def run(_context: str):
    app = adsk.core.Application.get()
    doc = next((d for d in app.documents if d.name.split(' v')[0] == NAME), None)
    if not check('document open', doc is not None):
        print('OVERALL FAIL')
        return
    des = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
    root = des.rootComponent
    solids = [b for b in root.bRepBodies if b.isSolid]
    for occ in root.allOccurrences:
        solids += [b for b in occ.bRepBodies if b.isSolid]
    all_ok = check('one solid body named Bracket', len(solids) == 1 and solids[0].name == 'Bracket',
                   '%s' % [b.name for b in solids])
    if not solids:
        print('OVERALL FAIL')
        return
    b = solids[0]
    bb = b.boundingBox
    got = [bb.minPoint.x * 10, bb.minPoint.y * 10, bb.minPoint.z * 10, bb.maxPoint.x * 10, bb.maxPoint.y * 10,
           bb.maxPoint.z * 10]
    all_ok &= check('bounding box -28..28 x -20..20 x 0..24', all(abs(g - w) < TOL for g, w in zip(got, BBOX_MM)),
                    ', '.join('%.4f' % v for v in got))
    vol = b.physicalProperties.volume * 1000.0
    all_ok &= check('volume within 0.1%% of %.3f mm3' % VOLUME_MM3, abs(vol - VOLUME_MM3) / VOLUME_MM3 < 1e-3,
                    '%.3f' % vol)
    cyl = []
    for f in b.faces:
        g = f.geometry
        if isinstance(g, adsk.core.Cylinder):
            cyl.append((round(g.radius * 10, 3), g.origin.x * 10, g.origin.y * 10, abs(g.axis.z)))
    for x, y in HOLES:
        hit = any(abs(r - 2.2) < 0.005 and abs(cx - x) < TOL and abs(cy - y) < TOL and az > 0.999999
                  for r, cx, cy, az in cyl)
        all_ok &= check('hole d4.4 at (%g, %g)' % (x, y), hit)
    for x, y in SLOT_ENDS:
        hit = any(abs(r - 2.2) < 0.005 and abs(cx - x) < TOL and abs(cy - y) < TOL and az > 0.999999
                  for r, cx, cy, az in cyl)
        all_ok &= check('slot end r2.2 at (%g, %g)' % (x, y), hit)
    corners = [c for c in cyl if abs(c[0] - 4.0) < 0.005 and c[3] > 0.999999]
    all_ok &= check('four R4 vertical corner fillets', len(corners) == 4, '%d' % len(corners))
    for p in INSIDE:
        c = b.pointContainment(adsk.core.Point3D.create(p[0] / 10, p[1] / 10, p[2] / 10))
        all_ok &= check('inside at %s' % (p,), c == adsk.fusion.PointContainment.PointInsidePointContainment, str(c))
    for p in OUTSIDE:
        c = b.pointContainment(adsk.core.Point3D.create(p[0] / 10, p[1] / 10, p[2] / 10))
        all_ok &= check('outside at %s' % (p,), c == adsk.fusion.PointContainment.PointOutsidePointContainment, str(c))
    ups = des.userParameters
    driving = [ups.item(i) for i in range(ups.count) if ups.item(i).dependentParameters.count > 0]
    all_ok &= check('at least 5 user parameters with comments, each driving geometry',
                    ups.count >= 5 and all(ups.item(i).comment for i in range(ups.count)) and len(driving) >= 5,
                    '%d parameters, %d drive geometry' % (ups.count, len(driving)))
    bad = [t.name for t in des.timeline if t.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState]
    all_ok &= check('timeline healthy', not bad, '%s' % bad)
    df = doc.dataFile
    all_ok &= check('saved in a folder named parts', df is not None and df.parentFolder.name == 'parts'
                    and not doc.isModified)
    print('OVERALL ' + ('PASS' if all_ok else 'FAIL'))
