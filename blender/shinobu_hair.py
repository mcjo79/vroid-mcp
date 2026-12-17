"""Shinobu - hair v2: wide continuous sheets instead of thin cards.

Each sheet is a grid (cols across, rows along a spline) with an arched cross
section, a solidify for thickness and a subdivision for smoothness.
"""
import bpy
import bmesh
import math
from mathutils import Vector

BLONDE = (0.870, 0.640, 0.170)


def catmull(pts, n):
    p = [Vector(x) for x in pts]
    p = [p[0] + (p[0] - p[1])] + p + [p[-1] + (p[-1] - p[-2])]
    out = []
    segs = len(p) - 3
    for i in range(n):
        t = i / (n - 1) * segs
        k = min(int(t), segs - 1)
        u = t - k
        p0, p1, p2, p3 = p[k], p[k + 1], p[k + 2], p[k + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * u +
                          (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u +
                          (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u))
    return out


def width_profile(n, wmax, wtop=0.35, tip=0.06, power=1.5):
    """wtop and tip are fractions of wmax."""
    out = []
    for i in range(n):
        u = i / (n - 1)
        if u < 0.25:
            f = wtop + (1.0 - wtop) * (u / 0.25)
        elif u < 0.72:
            f = 1.0
        else:
            v = (u - 0.72) / 0.28
            f = (1 - v) ** power * (1 - tip) + tip
        out.append(wmax * f)
    return out


def sheet(name, ctrl, widths, normal, mat, cols=5, bulge=0.014,
          thick=0.005, segs=26, subsurf=1):
    pts = catmull(ctrl, segs)
    n = len(pts)
    nrm = Vector(normal).normalized()
    verts, faces = [], []
    for i, p in enumerate(pts):
        t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        if t.length < 1e-6:
            t = Vector((0, 0, -1))
        t.normalize()
        side = t.cross(nrm)
        if side.length < 1e-6:
            side = Vector((1, 0, 0))
        side.normalize()
        w = widths[i] * 0.5
        for c in range(cols):
            u = c / (cols - 1) * 2 - 1            # -1 .. 1
            arch = bulge * (1 - u * u)            # arched cross section
            verts.append(p + side * (u * w) + nrm * arch)
    for i in range(n - 1):
        for c in range(cols - 1):
            a = i * cols + c
            b = (i + 1) * cols + c
            faces.append((a, a + 1, b + 1, b))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    for poly in o.data.polygons:
        poly.use_smooth = True
    o.data.materials.append(mat)
    sol = o.modifiers.new('Solidify', 'SOLIDIFY')
    sol.thickness = thick
    sol.offset = 0.0
    if subsurf:
        sub = o.modifiers.new('Subsurf', 'SUBSURF')
        sub.levels = subsurf
        sub.render_levels = subsurf
    return o


def build_shell(mat):
    profile = [
        (0.470, 0.198), (0.540, 0.190), (0.620, 0.180), (0.700, 0.170),
        (0.780, 0.160), (0.860, 0.150), (0.940, 0.142), (1.020, 0.134),
        (1.100, 0.127), (1.180, 0.120), (1.245, 0.106), (1.288, 0.060),
    ]
    shell = revolve('HairShell', profile, segments=48, mat=mat,
                    close_top=True, close_bottom=False)
    shell.location = (0, 0.024, 0)
    bm = bmesh.new()
    bm.from_mesh(shell.data)
    kill = [v for v in bm.verts if v.co.y < -0.030 and v.co.z < 1.235]
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    bm.to_mesh(shell.data)
    bm.free()
    return shell


def build_sheets(mat):
    out = []

    # ---- back mass: three wide sheets, flaring into pointed wings --------
    back = [
        # (x0, width, out_factor, tip_z)
        (0.000, 0.190, 1.00, 0.430),
        (0.070, 0.175, 1.12, 0.455),
        (0.130, 0.150, 1.28, 0.480),
    ]
    for i, (x0, wmax, of, tip_z) in enumerate(back):
        for side in (-1, 1):
            if x0 == 0.0 and side > 0:
                continue
            x = x0 * side
            ctrl = [
                (x * 0.30, 0.035, 1.292),
                (x * 0.80, 0.090, 1.235),
                (x * 1.00, 0.115, 1.140),
                (x * 1.05, 0.128, 1.000),
                (x * 1.10, 0.138, 0.860),
                (x * 1.25, 0.150, 0.720),
                (x * 1.65 * of, 0.165, 0.590),
                (x * 2.05 * of, 0.160, tip_z + 0.035),
                (x * 2.35 * of, 0.140, tip_z),
            ]
            n = 30
            out.append(sheet('Back_%d_%d' % (i, side), ctrl,
                             width_profile(n, wmax, wtop=0.10, tip=0.004, power=2.0),
                             (0, 1, 0), mat, cols=7, bulge=0.020,
                             thick=0.006, segs=n, subsurf=1))

    # ---- bangs: individual pointed locks, tips above the eyebrows -------
    for k in range(9):
        u = -1.0 + 2.0 * k / 8.0                 # -1 left .. +1 right
        x0 = 0.062 * u
        x1 = 0.074 * u
        # roots follow the hairline; tips sit just above the brows (z ~1.236)
        z_tip = 1.228 - 0.006 * abs(u) - (0.006 if k % 2 else 0.0)
        y0 = -0.074 + 0.050 * abs(u)
        y1 = -0.098 + 0.020 * abs(u)
        w = 0.042 + 0.008 * (1 - abs(u))
        ctrl = [
            (x0, y0, 1.286 - 0.012 * abs(u)),
            ((x0 + x1) * 0.5, (y0 + y1) * 0.5 - 0.010, 1.262 - 0.008 * abs(u)),
            (x1, y1, z_tip + 0.012),
            (x1 * 1.03, y1 - 0.004, z_tip),
        ]
        n = 16
        out.append(sheet('Bang_%02d' % k, ctrl,
                         width_profile(n, w, wtop=0.45, tip=0.010, power=1.6),
                         (0, -1, 0.10), mat, cols=5, bulge=0.006,
                         thick=0.004, segs=n, subsurf=1))

    # ---- long side locks framing the face -------------------------------
    for side in (-1, 1):
        ctrl = [
            (side * 0.080, -0.020, 1.250),
            (side * 0.098, -0.036, 1.140),
            (side * 0.104, -0.048, 1.010),
            (side * 0.108, -0.055, 0.890),
            (side * 0.112, -0.058, 0.790),
            (side * 0.116, -0.052, 0.715),
        ]
        n = 24
        out.append(sheet('SideLock_%d' % side, ctrl,
                         width_profile(n, 0.075, wtop=0.60, tip=0.006, power=1.7),
                         (0, -1, 0), mat, cols=5, bulge=0.010,
                         thick=0.005, segs=n, subsurf=1))

    # ---- crown tuft -----------------------------------------------------
    ctrl = [(0.004, 0.020, 1.292), (0.008, 0.004, 1.320), (0.020, 0.006, 1.338)]
    out.append(sheet('Tuft', ctrl, width_profile(12, 0.022, 0.5, 0.002, 1.0),
                     (1, 0, 0), mat, cols=3, bulge=0.003,
                     thick=0.002, segs=12, subsurf=0))
    return out


def main():
    mat = make_mat('HairBlonde', BLONDE, rough=0.40, spec=0.45)
    made = [build_shell(mat)] + build_sheets(mat)
    print('HAIR2_OK parts=%d' % len(made))


main()

