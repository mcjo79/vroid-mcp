"""Shinobu - dress, collar, bow, shoes (part 2). Run after shinobu_base.py."""
import bpy
import bmesh
import math
from mathutils import Vector, Euler

# helpers (uvsphere, revolve, make_mat, assign, smooth, cone_between) come from
# the globals created by shinobu_base.py in the same exec namespace.

GREEN = (0.235, 0.560, 0.360)
WHITE = (0.975, 0.975, 0.965)


def polka_material():
    m = bpy.data.materials.new('DressGreenDots')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    coord = nt.nodes.new('ShaderNodeTexCoord')
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.voronoi_dimensions = '3D'
    vor.feature = 'F1'
    vor.inputs['Scale'].default_value = 42.0
    ramp = nt.nodes.new('ShaderNodeMapRange')
    ramp.inputs['From Min'].default_value = 0.13
    ramp.inputs['From Max'].default_value = 0.155
    ramp.inputs['To Min'].default_value = 1.0
    ramp.inputs['To Max'].default_value = 0.0
    mix = nt.nodes.new('ShaderNodeMixRGB')
    mix.inputs['Color1'].default_value = (*GREEN, 1.0)
    mix.inputs['Color2'].default_value = (*WHITE, 1.0)
    nt.links.new(coord.outputs['Object'], vor.inputs['Vector'])
    nt.links.new(vor.outputs['Distance'], ramp.inputs['Value'])
    nt.links.new(ramp.outputs['Result'], mix.inputs['Fac'])
    nt.links.new(mix.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.62
    m.diffuse_color = (*GREEN, 1.0)
    return m


def build_dress():
    dress_mat = polka_material()
    white = make_mat('DressWhite', WHITE, rough=0.45)

    profile = [
        (0.455, 0.198), (0.500, 0.186), (0.550, 0.172), (0.610, 0.156),
        (0.670, 0.140), (0.730, 0.124), (0.790, 0.113), (0.850, 0.108),
        (0.905, 0.110), (0.945, 0.108),
    ]
    dress = revolve('Dress', profile, segments=64, mat=dress_mat,
                    close_top=False, close_bottom=False)
    sol = dress.modifiers.new('Solidify', 'SOLIDIFY')
    sol.thickness = 0.006
    sol.offset = 0.0

    # shoulder straps
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(side * 0.056, 0, 0.985))
        strap = bpy.context.object
        strap.name = 'Strap_%d' % side
        strap.scale = (0.020, 0.075, 0.008)
        bpy.ops.object.transform_apply(scale=True)
        assign(strap, dress_mat)
        bev = strap.modifiers.new('Bevel', 'BEVEL')
        bev.width = 0.004
        bev.segments = 3

    # white collar band + two flaps
    bpy.ops.mesh.primitive_torus_add(location=(0, 0, 1.028),
                                     major_radius=0.056, minor_radius=0.011,
                                     major_segments=48, minor_segments=12)
    band = bpy.context.object
    band.name = 'CollarBand'
    band.scale = (1.0, 1.05, 0.7)
    bpy.ops.object.transform_apply(scale=True)
    assign(band, white)
    smooth(band)

    for side in (-1, 1):
        flap = uvsphere('CollarFlap_%d' % side, (side * 0.036, -0.062, 0.995),
                        radius=1, scale=(0.045, 0.012, 0.033), segs=32, rings=16,
                        mat=white)
        flap.rotation_euler = Euler((math.radians(18), math.radians(side * -14), 0))
        bpy.ops.object.select_all(action='DESELECT')
        flap.select_set(True)
        bpy.context.view_layer.objects.active = flap
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    # bow at the back of the waist
    for side in (-1, 1):
        loop = uvsphere('BowLoop_%d' % side, (side * 0.045, 0.118, 0.800),
                        radius=1, scale=(0.048, 0.016, 0.030), segs=28, rings=14,
                        mat=white)
        loop.rotation_euler = Euler((0, 0, math.radians(side * -22)))
        bpy.ops.object.select_all(action='DESELECT')
        loop.select_set(True)
        bpy.context.view_layer.objects.active = loop
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    uvsphere('BowKnot', (0, 0.126, 0.800), radius=1,
             scale=(0.016, 0.012, 0.018), segs=24, rings=12, mat=white)

    # hem frill: a ring of small white bumps
    for i in range(36):
        a = 2 * math.pi * i / 36
        r = 0.196
        uvsphere('Frill_%d' % i, (r * math.cos(a), r * math.sin(a), 0.452),
                 radius=1, scale=(0.010, 0.010, 0.013), segs=12, rings=8,
                 mat=white)


def build_shoes():
    leather = make_mat('ShoeLeather', (0.055, 0.030, 0.030), rough=0.38, spec=0.6)
    for side in (-1, 1):
        shoe = uvsphere('Shoe_%d' % side, (side * 0.058, -0.030, 0.042),
                        radius=1, scale=(0.036, 0.082, 0.036), segs=32, rings=18,
                        mat=leather)
        # flatten the sole
        me = shoe.data
        bm = bmesh.new()
        bm.from_mesh(me)
        for v in bm.verts:
            if v.co.z < 0.020:
                v.co.z = 0.020
        bm.to_mesh(me)
        bm.free()
        # strap over the instep
        bpy.ops.mesh.primitive_cube_add(size=1, location=(side * 0.058, -0.010, 0.062))
        strap = bpy.context.object
        strap.name = 'ShoeStrap_%d' % side
        strap.scale = (0.040, 0.012, 0.007)
        bpy.ops.object.transform_apply(scale=True)
        assign(strap, leather)
        # small heel
        bpy.ops.mesh.primitive_cube_add(size=1, location=(side * 0.058, 0.012, 0.022))
        heel = bpy.context.object
        heel.name = 'Heel_%d' % side
        heel.scale = (0.030, 0.020, 0.020)
        bpy.ops.object.transform_apply(scale=True)
        assign(heel, leather)


def main():
    build_dress()
    build_shoes()
    print('DRESS_OK objects=%d' % len(bpy.context.scene.objects))


main()
