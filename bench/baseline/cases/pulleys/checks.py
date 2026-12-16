# Read-only Fusion check for the build-pulleys-from-spec case.
# Run through the Fusion MCP with readOnly: true after the build. Prints PASS/FAIL per check.
# Untested as of 2026-12-15 (Fusion was not connected when it was written).
import adsk.core, adsk.fusion, math

EXPECT = {
    'Bench pulley - drive - hex bore': 'hex',
    'Bench pulley - free - round bore': 'round',
}
TOL = 0.05  # mm


def mm(v):
    return v * 10.0


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (': ' + detail if detail else ''))
    return ok


def run(_context: str):
    app = adsk.core.Application.get()
    docs = {d.name.split(' v')[0]: d for d in app.documents}
    all_ok = True
    for name, bore in EXPECT.items():
        print('== ' + name)
        doc = docs.get(name)
        if not check('document open', doc is not None):
            all_ok = False
            continue
        des = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
        root = des.rootComponent
        solids = [b for b in root.bRepBodies if b.isSolid]
        ok = check('one solid body named Pulley', len(solids) == 1 and solids[0].name == 'Pulley',
                   f'{len(solids)} solids, names {[b.name for b in solids]}')
        all_ok &= ok
        if not solids:
            continue
        b = solids[0]
        bb = b.boundingBox
        dx, dy = mm(bb.maxPoint.x - bb.minPoint.x), mm(bb.maxPoint.y - bb.minPoint.y)
        z0, z1 = mm(bb.minPoint.z), mm(bb.maxPoint.z)
        all_ok &= check('flange 29.0 across', abs(dx - 29.0) < TOL and abs(dy - 29.0) < TOL, f'{dx:.3f} x {dy:.3f}')
        all_ok &= check('Z 0 to 19.8', abs(z0) < TOL and abs(z1 - 19.8) < TOL, f'{z0:.3f}..{z1:.3f}')
        grooves, bore_cyl, axes = 0, [], set()
        for f in b.faces:
            g = f.geometry
            if isinstance(g, adsk.core.Cylinder):
                r = mm(g.radius)
                if abs(r - 1.80) < 0.01:
                    axes.add((round(mm(g.origin.x), 2), round(mm(g.origin.y), 2)))
                elif abs(r - 4.15) < 0.01:
                    bore_cyl.append(f)
        grooves = len(axes)
        all_ok &= check('16 grooves of r 1.80', grooves == 16, f'{grooves}')
        radii = sorted({round(math.hypot(x, y), 3) for x, y in axes})
        all_ok &= check('groove centres at r 11.3824', all(abs(r - 11.3824) < 0.01 for r in radii), f'{radii}')
        if bore == 'round':
            all_ok &= check('round bore 8.30', len(bore_cyl) >= 1, f'{len(bore_cyl)} faces of r 4.15')
        else:
            # hex: planar faces parallel to Z at 3.60 from the axis
            flats = set()
            for f in b.faces:
                g = f.geometry
                if isinstance(g, adsk.core.Plane) and abs(g.normal.z) < 1e-6:
                    d = abs(mm(g.origin.x) * g.normal.x + mm(g.origin.y) * g.normal.y)
                    if abs(d - 3.60) < 0.02:
                        flats.add((round(g.normal.x, 3), round(g.normal.y, 3)))
            all_ok &= check('hex bore 7.20 across flats', len(flats) == 6, f'{len(flats)} flats at 3.60')
        names = [p.name for p in des.userParameters]
        all_ok &= check('at least 5 user parameters with comments',
                        len(names) >= 5 and all(p.comment for p in des.userParameters), f'{names}')
        df = doc.dataFile
        all_ok &= check('saved in a folder named parts', df is not None and df.parentFolder.name == 'parts'
                        and not doc.isModified, f'{df.parentFolder.name if df else None}, modified={doc.isModified}')
        print(f'volume {b.volume:.3f} cm3')
    print('OVERALL ' + ('PASS' if all_ok else 'FAIL'))
