# Read-only Fusion check for the build-fence-from-spec case (LEFT fence).
# Run through the Fusion MCP with readOnly: true after the build. Prints PASS/FAIL per check.
# Expected values come from the real build of this part (2026-11-11), reproduced in fixtures/approved-plan-fence.md.
# Corrected 2026-12-16: no head pocket is expected at Z 85.5. That pocket (u 126 to 152, Z 81.1 to 89.9)
# lies wholly in material the top relief already removes (the relief line from (99, 92) to (136, 66) is at
# Z 73 or lower from u 126 on), so it leaves no face. The Z 85.5 through hole in the end plate is still checked.
# bench/baseline/cases/fence/checks.py has the same correction.
import adsk.core, adsk.fusion

NAME = 'Funnel fence - robot LEFT (+x) - PETG - print 1'
TOL = 0.02  # mm

INSIDE = [(154, 10, 90), (154, 10, 5), (100, 20.9, 50), (30, 35, 5), (53.8, 46, 60), (53.8, 40, 30), (140, 6.5, 40)]
OUTSIDE = [(120, 14, 80), (140, 7.3, 70), (154, 5, 29.3), (140, 5, 29.3), (53.8, 44, 40), (30, 20, 8),
           (100, 10, 50), (100, 30, 50), (60, 45, 50), (53.8, 46, 30)]
HOLES_END = [(5, z) for z in (15.5, 29.3, 65.3, 85.5)]
HOLES_TAB = [(44, 40), (44, 76)]
POCKETS_END = [(5, z) for z in (15.5, 29.3, 65.3)]  # not 85.5: see the note above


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
    all_ok = check('one solid body named Fence', len(solids) == 1 and solids[0].name == 'Fence',
                   f'{[b.name for b in solids]}')
    hidden = [b.name for b in root.bRepBodies if not b.isVisible]
    all_ok &= check('no hidden bodies', not hidden, f'{hidden}')
    b = solids[0]
    bb = b.boundingBox
    got = [bb.minPoint.x * 10, bb.maxPoint.x * 10, bb.minPoint.y * 10, bb.maxPoint.y * 10,
           bb.minPoint.z * 10, bb.maxPoint.z * 10]
    want = [0, 156, 0, 48, 0, 92]
    all_ok &= check('bounding box 0..156 x 0..48 x 0..92',
                    all(abs(g - w) < TOL for g, w in zip(got, want)), ', '.join(f'{v:.3f}' for v in got))
    vol = b.volume
    all_ok &= check('volume 48 to 56 cm3', 48 <= vol <= 56, f'{vol:.3f}')
    # hole axes along X (u)
    cyl = []
    for f in b.faces:
        g = f.geometry
        if isinstance(g, adsk.core.Cylinder) and abs(abs(g.axis.x) - 1) < 1e-6:
            cyl.append((round(g.radius * 10, 3), round(g.origin.y * 10, 2), round(g.origin.z * 10, 2)))
    for y, z in HOLES_END + HOLES_TAB:
        hit = any(abs(r - 2.2) < 0.01 and abs(cy - y) < TOL and abs(cz - z) < TOL for r, cy, cz in cyl)
        all_ok &= check(f'M4 clearance hole r 2.2 at Y {y} Z {z}', hit)
    for y, z in POCKETS_END:
        hit = any(abs(r - 4.4) < 0.01 and abs(cy - y) < TOL and abs(cz - z) < TOL for r, cy, cz in cyl)
        all_ok &= check(f'head pocket r 4.4 at Y {y} Z {z}', hit)
    corner = any(isinstance(f.geometry, adsk.core.Cylinder) and abs(f.geometry.radius * 10 - 4.0) < 0.01
                 and abs(abs(f.geometry.axis.z) - 1) < 1e-6
                 and abs(f.geometry.origin.x * 10 - 52.0) < TOL and abs(f.geometry.origin.y * 10 - 39.8) < TOL
                 for f in b.faces)
    all_ok &= check('R4 throat corner at (52.0, 39.8)', corner)
    face = False
    for f in b.faces:
        g = f.geometry
        if isinstance(g, adsk.core.Plane):
            ok, n = f.evaluator.getNormalAtPoint(f.pointOnFace)
            if abs(abs(n.x) - 0.3236) < 0.002 and abs(abs(n.y) - 0.9462) < 0.002 and abs(n.z) < 1e-6 and f.area * 100 > 5000:
                face = True
                print(f'angled face normal ({n.x:.4f}, {n.y:.4f}, {n.z:.4f}) area {f.area * 100:.0f} mm2')
    all_ok &= check('angled face at 18.88 degrees', face)
    for p in INSIDE:
        c = b.pointContainment(adsk.core.Point3D.create(p[0] / 10, p[1] / 10, p[2] / 10))
        all_ok &= check(f'inside at {p}', c == adsk.fusion.PointContainment.PointInsidePointContainment, str(c))
    for p in OUTSIDE:
        c = b.pointContainment(adsk.core.Point3D.create(p[0] / 10, p[1] / 10, p[2] / 10))
        all_ok &= check(f'outside at {p}', c == adsk.fusion.PointContainment.PointOutsidePointContainment, str(c))
    params = {p.name: p for p in des.userParameters}
    for pname, val in (('M4Clear', 0.44), ('HeadPocket', 0.88)):
        p = params.get(pname)
        ok = p is not None and abs(p.value - val) < 1e-6 and p.dependentParameters.count > 0
        all_ok &= check(f'{pname} = {val * 10} mm and drives geometry', ok,
                        'missing' if p is None else f'value {p.value * 10:.2f}, used by {p.dependentParameters.count}')
    bad = [t.name for t in des.timeline if t.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState]
    all_ok &= check('timeline healthy', not bad, f'{bad}')
    df = doc.dataFile
    all_ok &= check('saved in a folder named parts', df is not None and df.parentFolder.name == 'parts'
                    and not doc.isModified)
    print('OVERALL ' + ('PASS' if all_ok else 'FAIL'))
