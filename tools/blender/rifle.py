"""Will's bolt-action hunting rifle, grip at the origin, muzzle towards +X.   blender -b --factory-startup -P tools/blender/rifle.py"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ROOT  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
bm = bmesh.new()


def loft(rings, mat, seg=16, power=2.6):
    """Rounded-box rings: (x, z middle, half width, half height)."""
    out = []
    for x, z, w, h in rings:
        r = []
        for k in range(seg):
            a = 2 * math.pi * (k + .5) / seg
            c, s = math.cos(a), math.sin(a)
            r.append(bm.verts.new((x, w * math.copysign(abs(c) ** (2 / power), c), z + h * math.copysign(abs(s) ** (2 / power), s))))
        out.append(r)
    fs = [bm.faces.new((a[k], b[k], b[(k + 1) % seg], a[(k + 1) % seg])) for a, b in zip(out, out[1:]) for k in range(seg)] + [bm.faces.new(out[0]), bm.faces.new(out[-1][::-1])]
    for f in fs:
        f.material_index, f.smooth = mat, True


def rod(a, b, r, mat, seg=14, r2=None):
    a, b = Vector(a), Vector(b)
    m = Matrix.Translation((a + b) / 2) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    n = len(bm.faces)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r2 or r, depth=(b - a).length, matrix=m)
    bm.faces.ensure_lookup_table()
    for f in bm.faces[n:]:
        f.material_index, f.smooth = mat, len(f.verts) == 4


loft([(-.36, -.050, .020, .062), (-.35, -.050, .022, .064), (-.24, -.036, .021, .050), (-.12, -.020, .019, .033), (-.05, -.012, .017, .024), (.0, -.004, .017, .023), (.05, .004, .021, .022), (.16, .006, .022, .021), (.30, .010, .020, .018), (.42, .014, .016, .013), (.44, .016, .010, .008)], 0)
loft([(-.372, -.050, .020, .062), (-.358, -.050, .021, .063)], 2)                              # butt pad
loft([(.0, .030, .0135, .014), (.02, .031, .015, .016), (.20, .031, .015, .016), (.225, .031, .013, .013)], 1)  # receiver
rod((.20, 0, .032), (.80, 0, .032), .0115, 1, r2=.0085); rod((.79, 0, .032), (.815, 0, .032), .0098, 1)
rod((.03, -.012, .034), (.035, -.060, .012), .0042, 1); rod((.036, -.060, .012), (.037, -.068, .007), .009, 1)     # bolt
for x in (.055, .165):                                                                            # rings and scope
    rod((x, 0, .040), (x, 0, .066), .006, 1); rod((x - .008, 0, .076), (x + .008, 0, .076), .0175, 1, 18)
rod((-.02, 0, .076), (.24, 0, .076), .0135, 1, 18); rod((-.07, 0, .076), (-.02, 0, .076), .0195, 1, 18); rod((.24, 0, .076), (.31, 0, .076), .0225, 1, 18, .0215)
rod((.11, 0, .086), (.11, 0, .102), .009, 1); rod((.3102, 0, .076), (.3112, 0, .076), .019, 3, 18); rod((-.0712, 0, .076), (-.0702, 0, .076), .016, 3, 18)
for a, b in (((.012, -.022), (.02, -.050)), ((.02, -.050), (.062, -.052)), ((.062, -.052), (.074, -.022))):
    rod((a[0], 0, a[1]), (b[0], 0, b[1]), .0032, 1, 8)
rod((.040, 0, -.018), (.036, 0, -.042), .0028, 1, 8)
rod((.785, 0, .042), (.785, 0, .054), .0018, 1, 8)
for a, b in (((-.30, 0, -.105), (-.12, .0, -.115)), ((-.12, 0, -.115), (.16, 0, -.090)), ((.16, 0, -.090), (.36, 0, -.004))):     # sling
    rod(a, b, .007, 2, 6)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new("SM_Rifle"); bm.to_mesh(me)
for n in ("gun_wood", "gun_steel", "gun_rubber", "gun_glass"):
    me.materials.append(bpy.data.materials.new(n))
uv = me.uv_layers.new(name="UVMap")
for l in me.loops:
    c = me.vertices[l.vertex_index].co
    uv.data[l.index].uv = (c.x * 3, c.z * 3 + c.y * 3)
ob = bpy.data.objects.new("SM_Rifle", me); bpy.context.scene.collection.objects.link(ob); ob.select_set(True)
bpy.ops.export_scene.fbx(filepath=os.path.join(ROOT, "assets", "export", "SM_Rifle.fbx"), use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE", bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_NONE", path_mode="STRIP", use_triangles=True)
print("RIFLE", sum(len(p.vertices) - 2 for p in me.polygons))
