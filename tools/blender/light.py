"""Late-afternoon light, haze and the review cameras."""
import math

import bpy

from core import Nodes, rgb


def haze_layer(density):
    """A box of thin air over the valley. A world volume would swallow the sunlight."""
    ob = bpy.data.objects.get("Haze")
    if ob is None:
        me = bpy.data.meshes.new("Haze")
        r, h = 9500, 1500
        v = [(x, y, z) for z in (-60, h) for x, y in ((-r, -r), (r, -r), (r, r), (-r, r))]
        me.from_pydata(v, [], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        ob = bpy.data.objects.new("Haze", me)
        ob.display_type = "WIRE"
        ob.visible_shadow = False
        bpy.context.scene.collection.objects.link(ob)
        m = bpy.data.materials.new("haze")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out, v = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeVolumePrincipled")
        v.inputs["Color"].default_value = rgb("cfd8e2")
        v.inputs["Anisotropy"].default_value = 0.35
        nt.links.new(v.outputs[0], out.inputs["Volume"])
        me.materials.append(m)
    ob.hide_render = not density
    vol = next(n for n in ob.data.materials[0].node_tree.nodes if n.type == "PRINCIPLED_VOLUME")
    vol.inputs["Density"].default_value = density


def setup(haze=0.00003, sun_height=22, sun_dir=238):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    ee = sc.eevee
    ee.use_raytracing = False
    ee.use_fast_gi = True
    ee.use_shadows = True
    ee.taa_render_samples = 16
    ee.shadow_pool_size = "1024"
    ee.shadow_resolution_scale = 0.6
    ee.volumetric_start, ee.volumetric_end = 1.0, 12000.0
    ee.volumetric_tile_size = "8"
    ee.volumetric_samples = 64
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError as e:
        print("view:", e)
    sc.view_settings.exposure = 0.55
    w = sc.world or bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out, bg, sky = nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(sun_height)
    sky.sun_rotation = math.radians(sun_dir)
    sky.aerosol_density = 1.6
    bg.inputs[1].default_value = 0.055
    nt.links.new(sky.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    haze_layer(haze)
    for ob in [o for o in bpy.data.objects if o.type == "LIGHT" and o.name.startswith(("Light", "Sun"))]:
        bpy.data.objects.remove(ob)
    ld = bpy.data.lights.new("Sun", "SUN")
    ld.energy, ld.angle, ld.color = 7.5, math.radians(0.6), (1.0, 0.80, 0.58)
    ld.shadow_maximum_resolution = 0.03        # metres; finer than this overflows small graphics cards
    ld.use_shadow_jitter = False
    sun = bpy.data.objects.new("Sun", ld)
    # the sky's sun_rotation is a compass bearing: 0 is north (+Y), 90 is east (+X)
    a, e = math.radians(sun_dir), math.radians(sun_height)
    from mathutils import Vector
    d = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    sun.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(sun)


def camera(pos, target, lens=32, res=(1280, 720)):
    from mathutils import Vector
    sc = bpy.context.scene
    cam = bpy.data.objects.get("ReviewCam")
    if cam is None:
        cam = bpy.data.objects.new("ReviewCam", bpy.data.cameras.new("ReviewCam"))
        sc.collection.objects.link(cam)
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = lens, 0.2, 30000
    cam.location = pos
    cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    return cam


def shot(path, pos, target, lens=32, res=(1280, 720)):
    camera(pos, target, lens, res)
    sc = bpy.context.scene
    sc.render.filepath = path
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 88
    bpy.ops.render.render(write_still=True)
    return path
