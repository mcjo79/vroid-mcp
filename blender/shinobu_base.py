"""Shinobu Oshino - base build (body, head, face) - Blender 4.2 bpy.

Character faces -Y. Units: metres. Height target ~1.32 m (child proportions).
Run:  exec(open(r'D:\\divers\\vroid\\blender\\shinobu_base.py').read())
"""
import bpy
import bmesh
import math
from mathutils import Vector, Euler

# ---------------------------------------------------------------- scene reset
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.curves,
                 bpy.data.lights, bpy.data.cameras):
        for block in list(coll):
            if block.users == 0:
                coll.remove(block)


def make_mat(name, rgb, rough=0.55, spec=0.3, emission=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (*rgb, 1.0)
    bsdf.inputs['Roughness'].default_value = rough
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = spec
    if emission:
        bsdf.inputs['Emission Color'].default_value = (*emission, 1.0)
        bsdf.inputs['Emission Strength'].default_value = 1.0
    m.diffuse_color = (*rgb, 1.0)
    return m


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def smooth(obj, angle=60):
    for p in obj.data.polygons:
        p.use_smooth = True


# ---------------------------------------------------------------- primitives
def uvsphere(name, loc, radius=1.0, scale=(1, 1, 1), segs=32, rings=16, mat=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings,
                                         radius=radius, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    smooth(o)
    if mat:
        assign(o, mat)
    return o


def cone_between(name, p1, p2, r1, r2, verts=24, mat=None):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    length = d.length
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2,
                                    depth=length, location=(0, 0, 0))
    o = bpy.context.object
    o.name = name
    # cone axis is +Z; align to d
    quat = Vector((0, 0, 1)).rotation_difference(d.normalized())
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = quat
    o.location = p1 + d / 2
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    smooth(o)
    if mat:
        assign(o, mat)
    return o


def revolve(name, profile, segments=48, mat=None, close_top=True, close_bottom=True):
    """profile: list of (z, radius) from bottom to top. Builds a surface of revolution."""
    verts, faces = [], []
    n = len(profile)
    for i, (z, r) in enumerate(profile):
        for s in range(segments):
            a = 2 * math.pi * s / segments
            verts.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(n - 1):
        for s in range(segments):
            a = i * segments + s
            b = i * segments + (s + 1) % segments
            c = (i + 1) * segments + (s + 1) % segments
            d = (i + 1) * segments + s
            faces.append((a, b, c, d))
    if close_bottom:
        faces.append(tuple(range(segments - 1, -1, -1)))
    if close_top:
        base = (n - 1) * segments
        faces.append(tuple(base + s for s in range(segments)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    smooth(o)
    if mat:
        assign(o, mat)
    return o


# ---------------------------------------------------------------- head
def eye_material(path):
    m = bpy.data.materials.new('EyeMat')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    img = bpy.data.images.load(path, check_existing=True)
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    tex.interpolation = 'Cubic'
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.22
    m.diffuse_color = (0.9, 0.75, 0.3, 1.0)
    return m


def build_eye_disc(name, x, z, side, mat, rx=0.0275, ry=0.0175, y0=-0.0882,
                   segs=96, tilt=8.0):
    """Almond eye; the outline matches the eye_almond.png texture formula."""
    def outline(a):
        s = math.sin(a)
        return (math.cos(a), s * (0.55 + 0.45 * abs(s)))

    # local coords, then rotate in the XZ plane (outer corner up) and place
    ang = math.radians(tilt) * side
    ca, sa = math.cos(ang), math.sin(ang)
    verts = [(x, y0 + 0.0045, z)]
    uvs = [(0.5, 0.5)]
    for i in range(segs):
        a = 2 * math.pi * i / segs
        ox, oy = outline(a)
        lx, lz = rx * ox, ry * oy
        px = lx * ca - lz * sa
        pz = lx * sa + lz * ca
        verts.append((x + px * side, y0 + 0.0045, z + pz))
        uvs.append((0.5 + 0.5 * ox * side, 0.5 + 0.5 * oy))
    faces = [(0, i + 1, (i + 1) % segs + 1) for i in range(segs)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    uv = me.uv_layers.new(name='UVMap')
    for loop in me.loops:
        uv.data[loop.index].uv = uvs[loop.vertex_index]
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat)
    return o


def build_head(skin, white, iris_gold, pupil_dark, mouth_mat, brow_mat, lash_mat, eye_mat):
    hz = 1.180                      # head centre
    head = uvsphere('Head', (0, 0, hz), radius=1.0,
                    scale=(0.093, 0.100, 0.116), segs=48, rings=32, mat=skin)

    # jaw taper + slightly flat face front
    me = head.data
    bm = bmesh.new()
    bm.from_mesh(me)
    for v in bm.verts:
        rel = (v.co.z - hz) / 0.108          # -1 bottom .. 1 top
        if rel < 0:
            t = min(1.0, -rel)
            f = 1.0 - 0.55 * (t ** 1.6)      # narrow the jaw
            v.co.x *= f
            v.co.y *= f
            if v.co.y < 0:                   # flatten the face plane a bit
                v.co.y *= 0.94
        else:
            f = 1.0 - 0.10 * (rel ** 3)
            v.co.x *= f
    bm.to_mesh(me)
    bm.free()

    # eyes: textured anime eye discs (replaces the sphere stack)
    for side in (-1, 1):
        ex = side * 0.040
        build_eye_disc('Eye_%d' % side, ex, hz - 0.012, side, eye_mat)

        # eyebrow
        uvsphere('Brow_%d' % side, (ex, -0.0862, hz + 0.046), radius=1,
                 scale=(0.021, 0.0022, 0.0022), segs=24, rings=12, mat=brow_mat)
        for p in bpy.context.object.data.polygons:
            p.use_smooth = True

        # pointy ear
        ear = uvsphere('Ear_%d' % side, (side * 0.082, 0.004, hz - 0.002),
                       radius=1, scale=(0.010, 0.019, 0.030), segs=24, rings=14, mat=skin)
        bm = bmesh.new()
        bm.from_mesh(ear.data)
        for v in bm.verts:
            rel = (v.co.z - (hz - 0.002)) / 0.030
            if rel > 0.2:
                v.co.y += 0.020 * (rel - 0.2)      # sweep the ear tip back
                v.co.x += side * 0.006 * (rel - 0.2)
        bm.to_mesh(ear.data)
        bm.free()
        smooth(ear)

    # nose
    uvsphere('Nose', (0, -0.0885, hz - 0.019), radius=1,
             scale=(0.0075, 0.0065, 0.0075), segs=20, rings=12, mat=skin)
    # mouth: tiny dark ellipse
    uvsphere('Mouth', (0, -0.0845, hz - 0.045), radius=1,
             scale=(0.011, 0.0035, 0.0035), segs=24, rings=12, mat=mouth_mat)
    return head


# ---------------------------------------------------------------- body
def build_body(skin):
    neck = cone_between('Neck', (0, 0, 1.035), (0, 0, 1.105), 0.030, 0.026, mat=skin)

    torso_profile = [
        (0.700, 0.100), (0.740, 0.098), (0.780, 0.088), (0.820, 0.080),
        (0.860, 0.082), (0.900, 0.092), (0.950, 0.098), (1.000, 0.104),
        (1.035, 0.100), (1.060, 0.070),
    ]
    torso = revolve('Torso', torso_profile, segments=48, mat=skin)

    for side in (-1, 1):
        sh = (side * 0.098, 0, 1.020)
        el = (side * 0.150, 0.004, 0.800)
        wr = (side * 0.178, 0.010, 0.615)
        cone_between('UpperArm_%d' % side, sh, el, 0.030, 0.024, mat=skin)
        cone_between('Forearm_%d' % side, el, wr, 0.024, 0.019, mat=skin)
        uvsphere('Elbow_%d' % side, el, radius=1, scale=(0.024, 0.024, 0.024),
                 segs=20, rings=12, mat=skin)
        uvsphere('Hand_%d' % side, (side * 0.183, 0.012, 0.585), radius=1,
                 scale=(0.020, 0.026, 0.042), segs=24, rings=14, mat=skin)

        hip = (side * 0.052, 0, 0.700)
        knee = (side * 0.055, 0.002, 0.385)
        ankle = (side * 0.058, 0.006, 0.070)
        cone_between('Thigh_%d' % side, hip, knee, 0.052, 0.036, mat=skin)
        cone_between('Shin_%d' % side, knee, ankle, 0.036, 0.026, mat=skin)
        uvsphere('Knee_%d' % side, knee, radius=1, scale=(0.036, 0.036, 0.036),
                 segs=20, rings=12, mat=skin)
        uvsphere('Foot_%d' % side, (side * 0.058, -0.028, 0.036), radius=1,
                 scale=(0.032, 0.072, 0.034), segs=24, rings=14, mat=skin)
    return torso


def build_lights_camera():
    bpy.ops.object.light_add(type='AREA', location=(1.6, -2.2, 2.0))
    key = bpy.context.object
    key.data.energy = 90
    key.data.size = 2.0
    key.rotation_euler = Euler((math.radians(60), 0, math.radians(35)))

    bpy.ops.object.light_add(type='AREA', location=(-1.8, -1.6, 1.4))
    fill = bpy.context.object
    fill.data.energy = 35
    fill.data.size = 2.5
    fill.rotation_euler = Euler((math.radians(70), 0, math.radians(-40)))

    bpy.ops.object.light_add(type='AREA', location=(0, 2.4, 1.8))
    rim = bpy.context.object
    rim.data.energy = 55
    rim.data.size = 2.0
    rim.rotation_euler = Euler((math.radians(-110), 0, 0))

    bpy.ops.object.camera_add(location=(0, -2.6, 0.95))
    cam = bpy.context.object
    cam.data.lens = 60
    cam.rotation_euler = Euler((math.radians(88), 0, 0))
    bpy.context.scene.camera = cam

    world = bpy.data.worlds.new('World')
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.86, 0.87, 0.90, 1.0)
    bg.inputs['Strength'].default_value = 0.35
    bpy.context.scene.world = world

    sc = bpy.context.scene
    try:
        sc.render.engine = 'BLENDER_EEVEE_NEXT'
    except TypeError:
        pass
    try:
        sc.view_settings.view_transform = 'Standard'
        sc.view_settings.look = 'None'
    except Exception:
        pass


def main():
    clear_scene()
    skin = make_mat('Skin', (0.988, 0.878, 0.800), rough=0.62)
    white = make_mat('White', (0.98, 0.98, 0.98), rough=0.45)
    iris_gold = make_mat('IrisGold', (0.850, 0.560, 0.090), rough=0.25)
    pupil_dark = make_mat('Pupil', (0.055, 0.030, 0.015), rough=0.20)
    mouth_mat = make_mat('Mouth', (0.620, 0.330, 0.300), rough=0.45)
    brow_mat = make_mat('Brow', (0.790, 0.600, 0.240), rough=0.55)
    lash_mat = make_mat('Lash', (0.120, 0.075, 0.060), rough=0.40)
    eye_mat = eye_material(r'D:\divers\vroid\blender\eye_almond.png')

    build_head(skin, white, iris_gold, pupil_dark, mouth_mat, brow_mat, lash_mat, eye_mat)
    build_body(skin)
    build_lights_camera()
    print('BASE_OK objects=%d' % len(bpy.context.scene.objects))


main()



