"""Brings the people into Unreal: bodies, skin and clothes, movements, and Will's walk taken over from Epic's mannequin.

Run in the command-line editor after build_map.py mats. Reads assets/people (get_people.py fetches it, gen_turned.py paints the
infected). PARTS picks the work: bodies, clips, turned.
"""
import glob
import json
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mats as Mt  # noqa: E402

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "people")
DIR = "/Game/Pinehollow/People"
A = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


def say(*a):
    unreal.log("MAP " + " ".join(map(str, a)))


def picture(path, nm=None):
    nm = nm or os.path.basename(path)[:-4]
    ref = f"{DIR}/Textures/{nm}"
    if not A.does_asset_exist(ref):
        t = unreal.AssetImportTask()
        for k, v in dict(filename=path, destination_path=DIR + "/Textures", destination_name=nm, automated=True, replace_existing=True, save=False).items():
            t.set_editor_property(k, v)
        TOOLS.import_asset_tasks([t])
        tx = A.load_asset(ref)
        if nm.endswith("_normal"):
            tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tx.set_editor_property("srgb", False)
            tx.set_editor_property("flip_green_channel", True)
        A.save_loaded_asset(tx)
    return ref


def masters():
    """Skin and cloth share one master: skin gets a soft red light through it, cloth does not. Hair and lashes are cut out."""
    g = Mt.Graph("M_Person")
    uv = g.node("TextureCoordinate")
    c = g.tex("Base", "/Engine/EngineResources/WhiteSquareTexture", uv)
    n = g.tex("Normal", "/Engine/EngineMaterials/DefaultNormal", uv, normal=True)
    skin = g.code("float3 c=C; float m=max(c.r,1e-3); return saturate((c.r-c.b)/m*2.2-.35)*step(c.b,c.g+.05)*Head;", 1, C=c, Head=g.scalar("Skin", 0))
    rim = g.node("Fresnel", exponent=3.0, base_reflect_fraction=.0)
    sick = g.scalar("Turned", 0)
    g.out(base_color=g.code("float3 c=C*T.rgb; c+=float3(.10,.028,.016)*F*S; float l=dot(c,float3(.3,.59,.11)); return lerp(c,lerp(c,l*float3(.86,.95,.90),.62),Turned);", 3, C=c, T=g.colour("Tint", (1, 1, 1)), F=rim, S=skin, Turned=sick),
          normal=n, roughness=g.code("return lerp(.86,.52,S);", 1, S=skin), specular=g.code("return lerp(.22,.38,S);", 1, S=skin))
    body = g.done("SKELETAL_MESH")
    g = Mt.Graph("M_Hair", two_sided=True, blend_mode=unreal.BlendMode.BLEND_MASKED, opacity_mask_clip_value=.4)
    t = g.tex("Base", "/Engine/EngineResources/WhiteSquareTexture", g.node("TextureCoordinate"))
    g.out(base_color=t, opacity_mask=(t, "A"), roughness=g.scalar("Rough", .55), specular=g.scalar("Spec", .3))
    return body, g.done("SKELETAL_MESH")


def options(skeleton, mesh, anim):
    ui = unreal.FbxImportUI()
    for k, v in dict(import_mesh=mesh, import_as_skeletal=True, import_materials=False, import_textures=False, import_animations=anim, create_physics_asset=False,
                     mesh_type_to_import=unreal.FBXImportType.FBXIT_ANIMATION if anim else unreal.FBXImportType.FBXIT_SKELETAL_MESH, automated_import_should_detect_type=False).items():
        ui.set_editor_property(k, v)
    if skeleton:
        ui.set_editor_property("skeleton", skeleton)
    d = ui.skeletal_mesh_import_data
    d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    d.set_editor_property("use_t0_as_ref_pose", True)
    if anim:
        ui.anim_sequence_import_data.set_editor_property("import_bone_tracks", True)
        ui.anim_sequence_import_data.set_editor_property("remove_redundant_keys", True)
    return ui


def bring(path, name, ui):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=path, destination_path=DIR, destination_name=name, automated=True, replace_existing=True, save=False, options=ui).items():
        t.set_editor_property(k, v)
    TOOLS.import_asset_tasks([t])
    a = A.load_asset(f"{DIR}/{name}")
    if not a:
        raise RuntimeError("could not import " + name)
    return a


def main():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    for d in (DIR, DIR + "/Textures", DIR + "/Materials"):
        if not A.does_directory_exist(d):
            A.make_directory(d)
    skin, hair = masters()
    files = sorted(f for f in glob.glob(os.path.join(SRC, "*__*.fbx")))
    files.sort(key=lambda f: "Delivery_Male_01" not in f)          # Will comes first: his bones become everybody's skeleton
    skeleton = None
    for f in files:
        who = os.path.basename(f).split("__")[0]
        m = bring(f, "SK_" + who, options(skeleton, True, False))
        skeleton = skeleton or m.skeleton
        pics = {}
        for p in glob.glob(os.path.join(SRC, who + "__*.png")):
            key = "_".join(os.path.basename(p)[:-4].split("__")[1].split("_")[1:])       # body_color, head_normal, opacity_color
            pics[key] = picture(p)
        slots = list(m.materials)
        for i, s in enumerate(slots):
            nm = str(s.material_slot_name).lower()
            part = "glasses_opacity" if "glass" in nm else "opacity" if "opac" in nm else "head" if "head" in nm else "body"
            if part + "_color" not in pics:
                part = "body"
            mi = f"{DIR}/Materials/MI_{who}_{part}"
            inst = A.load_asset(mi) if A.does_asset_exist(mi) else TOOLS.create_asset(mi.split("/")[-1], DIR + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            Mt.E.set_material_instance_parent(inst, hair if "opacity" in part else skin)
            Mt.E.set_material_instance_texture_parameter_value(inst, "Base", A.load_asset(pics[part + "_color"]))
            if part + "_normal" in pics and "opacity" not in part:
                Mt.E.set_material_instance_texture_parameter_value(inst, "Normal", A.load_asset(pics[part + "_normal"]))
                Mt.E.set_material_instance_scalar_parameter_value(inst, "Skin", 1.0)
            A.save_loaded_asset(inst)
            s.set_editor_property("material_interface", inst)
            slots[i] = s
        m.set_editor_property("materials", slots)
        A.save_loaded_asset(m)
        b = m.get_bounds()
        say(who, [str(s.material_slot_name) for s in slots], "height", round(b.box_extent.z * 2), "bottom", round(b.origin.z - b.box_extent.z))
    A.save_loaded_asset(skeleton)
    return skeleton


def clips():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    skeleton = A.load_asset(DIR + "/SK_Delivery_Male_01").skeleton
    for f in sorted(glob.glob(os.path.join(SRC, "anim_*.fbx"))):
        nm = "A_" + os.path.basename(f)[5:-4]
        if A.does_asset_exist(f"{DIR}/{nm}"):
            continue
        a = bring(f, nm, options(skeleton, False, True))
        A.save_loaded_asset(a)
        say(nm, type(a).__name__, round(a.get_editor_property("sequence_length"), 2) if hasattr(a, "sequence_length") else "")


# ------------------------------------------------------------------ the infected
def turned_master():
    """Skin that died a year ago. The alpha of the picture says how wet a spot is. The face is also really hollowed out, by moving its points."""
    g = Mt.Graph("M_Turned")
    uv = g.node("TextureCoordinate")
    c = g.tex("Base", "/Engine/EngineResources/WhiteSquareTexture", uv)
    head = g.scalar("Head", 0)
    g.out(base_color=c, normal=g.tex("Normal", "/Engine/EngineMaterials/DefaultNormal", uv, normal=True), roughness=g.code("return lerp(.80,.24,W);", 1, W=(c, "A")), specular=g.code("return lerp(.25,.55,W);", 1, W=(c, "A")),
          world_position_offset=g.code("""float2 q=float2(abs(U.x-.5),U.y);
#define B(x,y,r,s) exp(-dot((q-float2(x,y))/float2(r,s),(q-float2(x,y))/float2(r,s)))
float d=-1.05*B(.088,.388,.030,.045)-.50*B(.067,.283,.036,.022)-.65*B(.135,.235,.030,.045)-.30*B(0,.335,.018,.022)-.55*B(.06,.49,.05,.035)+.22*B(.095,.325,.030,.014);
return N*d*Head;""", 3, U=uv, N=g.node("VertexNormalWS"), Head=head))
    return g.done("SKELETAL_MESH")


def turned():
    m = turned_master()
    for f in sorted(glob.glob(os.path.join(SRC, "turned", "*_head_color.png"))):
        who = os.path.basename(f)[:-15]
        src, dst = f"{DIR}/SK_{who}", f"{DIR}/SK_{who}_T"
        b = A.load_asset(dst) if A.does_asset_exist(dst) else A.duplicate_asset(src, dst)
        slots = list(b.materials)
        for i, s in enumerate(slots):
            nm = str(s.material_slot_name).lower()
            if "opac" in nm or "glass" in nm:
                continue
            part = "head" if "head" in nm else "body"
            mi = f"{DIR}/Materials/MI_{who}_{part}_T"
            inst = A.load_asset(mi) if A.does_asset_exist(mi) else TOOLS.create_asset(mi.split("/")[-1], DIR + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            Mt.E.set_material_instance_parent(inst, m)
            for k, w in (("Base", "color"), ("Normal", "normal")):
                Mt.E.set_material_instance_texture_parameter_value(inst, k, A.load_asset(picture(os.path.join(SRC, "turned", f"{who}_{part}_{w}.png"), f"T_{who}_{part}_{w}")))
            Mt.E.set_material_instance_scalar_parameter_value(inst, "Head", 1.0 if part == "head" else 0.0)
            A.save_loaded_asset(inst)
            s.set_editor_property("material_interface", inst)
            slots[i] = s
        b.set_editor_property("materials", slots)
        A.save_loaded_asset(b)
    say("turned bodies ready")
    shambles()


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz


def qrot(q, v):
    x, y, z, _ = qmul(qmul(q, (*v, 0.0)), (-q[0], -q[1], -q[2], q[3]))
    return x, y, z


def turn(axis, deg):
    a = math.radians(deg) / 2
    return axis[0] * math.sin(a), axis[1] * math.sin(a), axis[2] * math.sin(a), math.cos(a)


def unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def aim(now, want, w):
    """The turn that takes direction `now` towards `want`, w = how far."""
    now, want = unit(now), unit(want)
    c = max(-1.0, min(1.0, sum(p * q for p, q in zip(now, want))))
    return turn(unit(cross(now, want)), math.degrees(math.acos(c)) * w)


def slerpish(a, b, t):
    s = 1 if sum(p * q for p, q in zip(a, b)) >= 0 else -1
    v = [p + (q * s - p) * t for p, q in zip(a, b)]
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def twitch(p, seed):
    """Endless noise that ends where it began: mostly still, now and then a jerk."""
    v = sum(math.sin(2 * math.pi * (k * p + ((seed * k * 7919) % 97) / 97)) for k in (3, 5, 8, 13)) / 4
    return v * abs(v) * 2.2


# clip: source, cut (first, last frame) or None, spine bend, head roll, head bend, jaw, and per arm the wanted directions (forward, outward, up) of upper arm, forearm and hand with their strength
HANG = ((.10, .28, -.95), (.38, .16, -.90), (.30, .05, -.95), .75)
REACH = ((.80, .22, -.30), (.97, -.02, .12), (.62, -.05, -.78), .88)
LIMP = ((.35, .30, -.86), (.86, -.10, -.10), (.35, -.15, -.93), .82)
SHAMBLE = dict(z_walk_1=("m_walk_drunk", None, 24, 24, 4, 17, REACH, HANG), z_walk_2=("f_walk_injured", None, 30, -20, 12, 12, HANG, LIMP), z_walk_3=("m_walk_drunk", None, 18, -28, -8, 21, LIMP, REACH),
               z_run=("m_run_injured", None, 30, 12, -16, 24, REACH, REACH), z_idle_1=("m_idle_drunk_01", (60, 420), 22, 26, 14, 14, HANG, HANG), z_idle_2=("f_idle_drunk_01", (40, 400), 30, -24, 18, 18, LIMP, HANG),
               z_sit=("m_sit_chair_breathe_01", (1, 300), 16, 28, 22, 15, None, None))


def parents(X, pose, bones):
    """Unreal does not tell Python who hangs on whom, so find for every bone the earlier one that carries it to where it is."""
    five = lambda t: ((t.translation.x, t.translation.y, t.translation.z), (t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w))
    W = {b: five(X.get_bone_pose(pose, b, unreal.AnimPoseSpaces.WORLD)) for b in bones}
    out = {bones[0]: None}
    for i, b in enumerate(bones[1:], 1):
        p, q = five(X.get_bone_pose(pose, b, unreal.AnimPoseSpaces.LOCAL))
        def off(c):
            v, w = qrot(W[c][1], p), qmul(W[c][1], q)
            return sum(abs(W[c][0][k] + v[k] - W[b][0][k]) for k in range(3)) + 50 * (1 - abs(sum(m * n for m, n in zip(w, W[b][1]))))
        out[b] = min(bones[:i], key=off)
        assert off(out[b]) < .5, (b, out[b], off(out[b]))
    return out


def shambles():
    X = unreal.AnimPoseExtensions
    opt = unreal.AnimPoseEvaluationOptions()
    for seed, (name, (src, cut, spine, roll, nod, jaw, right, left)) in enumerate(SHAMBLE.items(), 1):
        path = f"{DIR}/A_{name}"
        if A.does_asset_exist(path):
            A.delete_asset(path)
        a = A.duplicate_asset(f"{DIR}/A_{src}", path)
        frames = unreal.AnimationLibrary.get_num_frames(a)
        lo, hi = cut or (0, frames)
        hi = min(hi, frames)
        n, blend = hi - lo, 24 if cut else 0
        pose0 = X.get_anim_pose_at_frame(a, lo, opt)
        bones = [str(b) for b in X.get_bone_names(pose0)]
        kin = parents(X, pose0, bones)
        read = {}
        for i in range(lo, hi + 1):
            ps = X.get_anim_pose_at_frame(a, i, opt)
            read[i - lo] = {b: X.get_bone_pose(ps, b, unreal.AnimPoseSpaces.LOCAL) for b in bones}
        F = (0.0, 1.0, 0.0)                                                    # the way these bodies look
        U = (0.0, 0.0, 1.0)
        R = cross(U, F)
        if seed == 1:
            say("bones", len(bones), kin.get("Bip01-Head"), kin.get("Bip01-MJaw"))
        keys = {b: ([], [], []) for b in bones}
        mean = lambda f, o, u, s: tuple(F[k] * f + R[k] * o * s + U[k] * u for k in range(3))
        for i in range(n + 1):
            L, k = read[i], i / n
            w = max(0.0, (i - (n - blend)) / blend) if blend else 0.0
            pos, rot, W = {}, {}, {}
            for b in bones:
                t = L[b].translation
                q = L[b].rotation
                p, q = (t.x, t.y, t.z), (q.x, q.y, q.z, q.w)
                if w > 0:                                                      # the end melts into the frames just before the start, so a cut clip loops
                    e = read[max(0, i - n + 0)] if i - n >= 0 else read[0]
                    q = slerpish(q, (e[b].rotation.x, e[b].rotation.y, e[b].rotation.z, e[b].rotation.w), w * w * (3 - 2 * w))
                    p = tuple(c + (d - c) * w for c, d in zip(p, (e[b].translation.x, e[b].translation.y, e[b].translation.z)))
                pos[b], rot[b] = p, q
            up = lambda b: W[kin[b]] if kin[b] in W else ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0))
            def seat(b):
                (pp, pq) = up(b)
                v = qrot(pq, pos[b])
                W[b] = (tuple(c + d for c, d in zip(pp, v)), qmul(pq, rot[b]))
            def bend(b, q):
                P, was = W[b]
                now = qmul(q, was)
                _, pq = up(b)
                rot[b] = qmul((-pq[0], -pq[1], -pq[2], pq[3]), now)
                W[b] = (P, now)
            wave = lambda c, ph=0.0: math.sin(2 * math.pi * (c * k + ph))
            slow = 1 if n < 90 else round(n / 70)
            for b in bones:                                                    # parents come first in this list
                seat(b)
                if b in ("Bip01-Spine", "Bip01-Spine1", "Bip01-Spine2"):
                    bend(b, qmul(turn(R, spine / 3 + 1.5 * wave(slow)), turn(F, 2.2 * wave(slow, .2) + roll * .10)))
                elif b == "Bip01-Neck":
                    bend(b, qmul(turn(F, roll * .45 + 3 * wave(slow, .35)), turn(R, nod * .5)))
                elif b == "Bip01-Head":
                    bend(b, qmul(turn(F, roll * .55 + 9 * twitch(k, seed)), qmul(turn(R, nod * .5 - spine * .55 + 6 * twitch(k, seed + 3)), turn(U, 8 * twitch(k, seed + 7)))))
                elif b == "Bip01-MJaw":
                    bend(b, turn(R, jaw + 5 * wave(slow, .6) + 7 * twitch(k, seed + 11)))
                for side, s, arm in (("R", 1, right), ("L", -1, left)):
                    if not arm:
                        continue
                    links = {f"Bip01-{side}-UpperArm": (f"Bip01-{side}-Forearm", 0), f"Bip01-{side}-Forearm": (f"Bip01-{side}-Hand", 1), f"Bip01-{side}-Hand": (f"Bip01-{side}-Finger2", 2)}
                    if b in links and links[b][0] in bones:
                        child, j = links[b]
                        f, o, u = arm[j]
                        want = mean(f, o + .07 * wave(slow, .1 * j + .3 * (s > 0)), u + .06 * wave(slow, .25 + .15 * j) + .10 * twitch(k, seed + 13 + s), s)
                        bend(b, aim(qrot(W[b][1], pos[child]), want, arm[3]))
                    elif b.startswith(f"Bip01-{side}-Finger") and b[-2:] not in ("er", "r0") and not b.startswith(f"Bip01-{side}-Finger0"):
                        tip = [c for c in bones if kin[c] == b]
                        if tip:                                                # curl every finger joint towards the palm: the sense that brings its tip nearer to the wrist
                            axis = qrot(W[b][1], (0.0, 0.0, 1.0))
                            wrist = W[f"Bip01-{side}-Hand"][0]
                            v = qrot(W[b][1], pos[tip[0]])
                            far = [sum((W[b][0][c] + qrot(turn(axis, g), v)[c] - wrist[c]) ** 2 for c in range(3)) for g in (20, -20)]
                            bend(b, turn(axis, (20 if far[0] < far[1] else -20) * (1.25 + .5 * twitch(k, seed + 17))))
            for b in bones:
                keys[b][0].append(unreal.Vector(*pos[b]))
                keys[b][1].append(unreal.Quat(*rot[b]))
                keys[b][2].append(L[b].scale3d)
        c = a.controller
        c.open_bracket("shamble", False)
        if n != frames:
            c.set_number_of_frames(unreal.FrameNumber(n), False)
        for b in bones:
            c.set_bone_track_keys(b, *keys[b], False)
        c.close_bracket(False)
        A.save_loaded_asset(a)
        say(name, n, "frames")


def moves():
    """Clips nobody gives away for these bodies, worked out from the ones we have: legs by two-bone reach, arms by wanted directions.
    Directions are (forward, outward, up) of the body, which tips over with the hips when somebody swims."""
    X = unreal.AnimPoseExtensions
    opt = unreal.AnimPoseEvaluationOptions()
    F0, U0 = (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    R0 = cross(U0, F0)
    S = lambda c: math.sin(2 * math.pi * c)
    C = lambda c: math.cos(2 * math.pi * c)
    ease = lambda t: t * t * (3 - 2 * t)

    def crouched(k):                                                   # hips low, back leaning, hands ready
        return dict(drop=(0, 0, -30), feet=True, spine=30, nod=-26, arms={s: ((.35, .30, -.80), (.85, -.10, -.15), .55) for s in "RL"})

    def air(k):
        t = .06 * S(k)
        return dict(spine=10 + 3 * S(k), nod=-6, legs=dict(R=((.72, .06, -.66), (-.35 + t, .02, -.92)), L=((-.18, .06, -.95), (-.72 + t, .03, -.62))),
                    arms=dict(R=((.25, .72, -.45 + t), (.75, .30, .15), .9), L=((-.10, .80, -.40 - t), (.45, .70, .10), .9)))

    def swim(k):                                                       # front crawl: one stroke of each arm, six kicks
        a, d = {}, {}
        for s, ph in (("R", 0.0), ("L", .5)):
            t = (k + ph) % 1.0
            w = 2 * math.pi * t                                        # 0 reaching ahead of the head, then down through the water, back, and over
            under = t < .55
            f, u = math.sin(w), math.cos(w)                            # body frame: up is towards the head, forward is towards the lake bed
            out = .16 if under else .42
            upper = (f * (1 if under else .85), out, u)
            bent = .35 * max(0.0, math.sin(w)) if under else -.75
            fore = (f + bent * .2, out * (.2 if under else .9), u + (.25 * math.sin(w) if under else .55))
            a[s] = (upper, fore, 1.0)
            q = 3 * k + (0 if s == "R" else .5)
            d[s] = ((.17 * S(q), .05, -1), (.17 * S(q - .12) - .16, .03, -1))
        return dict(tilt=78, roll=14 * S(k), drop=(0, 0, 22), spine=-8, nod=-38, arms=a, legs=d, toes=True)

    def tread(k):
        a = {s: ((.42 + .10 * S(k + p), .62, -.42), (.72 * abs(C(k / 1 + p)) + .15, .75 * S(k + p) * .6 + .1, -.16), .95) for s, p in (("R", 0), ("L", .5))}
        d = {s: ((.50 + .22 * S(k + p), .30, -.80), (-.20 + .30 * S(k + p + .25), .10 + .22 * C(k + p), -.92)) for s, p in (("R", 0), ("L", .5))}
        return dict(tilt=8, drop=(0, 0, 14 + 2.5 * S(2 * k)), spine=4, nod=-6, arms=a, legs=d, toes=True)

    def cower(k):
        j = .03 * S(9 * k)
        return dict(spine=22, nod=24, arms={s: ((.62, .42, .52 + j), (-.10 + j, -.62, .74), .95) for s in "RL"})

    def aim_(k):                                                      # the hunting rifle at the shoulder
        return dict(spine=7, nod=4, arms=dict(R=((.42, .62, -.52), (.50, -.62, .50), 1.0), L=((.86, -.12, -.30), (.78, -.42, .34), 1.0)))

    hold = {}
    # name: source clip, first frame, frames, pose maker
    MOVES = dict(m_crouch_still=("m_idle_neutral_02", 0, 150, crouched), m_crouch_walk=("m_walk_neutral", 0, None, crouched), m_air=("m_idle_neutral_02", 0, 40, air), m_swim=("m_idle_neutral_02", 0, 42, swim),
                 m_tread=("m_idle_neutral_02", 0, 48, tread), m_cower=("m_crouch_idle", 0, 90, cower), m_aim=("m_idle_neutral_02", 0, 120, aim_), m_aim_walk=("m_walk_neutral", 0, None, aim_), f_cower=("f_crouch_idle", 0, 90, cower))
    for name, (src, first, n, fn) in MOVES.items():
        path = f"{DIR}/A_{name}"
        if A.does_asset_exist(path):
            A.delete_asset(path)
        a = A.duplicate_asset(f"{DIR}/A_{src}", path)
        frames = unreal.AnimationLibrary.get_num_frames(a)
        n = min(n or frames, frames)
        still = fn in (air, swim, tread)                               # these start from one standing pose
        pose0 = X.get_anim_pose_at_frame(a, first, opt)
        bones = [str(b) for b in X.get_bone_names(pose0)]
        kin = parents(X, pose0, bones)
        keys = {b: ([], [], []) for b in bones}
        five = lambda t: ((t.translation.x, t.translation.y, t.translation.z), (t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w))
        read = {}
        for i in range(n + 1):
            k = i / n
            at = first if still else first + i
            if at not in read:
                ps = X.get_anim_pose_at_frame(a, min(at, frames), opt)
                read[at] = {b: X.get_bone_pose(ps, b, unreal.AnimPoseSpaces.LOCAL) for b in bones}
            loc = {b: five(read[at][b]) for b in bones}
            if not still and fn is not crouched or name == "m_crouch_still":      # melt the end into the start
                w = ease(max(0.0, (k - .75) / .25))
                if w and first in read:
                    o = {b: five(read[first][b]) for b in bones}
                    loc = {b: (tuple(c + (d - c) * w for c, d in zip(loc[b][0], o[b][0])), slerpish(loc[b][1], o[b][1], w)) for b in bones}
            P = fn(k)
            W0, W, rot, pos = {}, {}, {b: loc[b][1] for b in bones}, {b: loc[b][0] for b in bones}
            base = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0))
            for b in bones:                                            # where everything would have been
                pp, pq = W0.get(kin[b], base)
                W0[b] = (tuple(c + d for c, d in zip(pp, qrot(pq, pos[b]))), qmul(pq, rot[b]))
            tilt = qmul(turn(R0, P.get("tilt", 0)), turn(U0, P.get("roll", 0)))
            if qrot(turn(R0, 10), U0)[1] < 0:                          # tipping must bring the head forward
                tilt = qmul(turn(R0, -P.get("tilt", 0)), turn(U0, P.get("roll", 0)))
            fwd = 1 if qrot(turn(R0, 10), U0)[1] > 0 else -1
            F, R, U = (qrot(tilt, v) for v in (F0, R0, U0))
            to = lambda d, s: unit(tuple(F[c] * d[0] + R[c] * d[1] * s + U[c] * d[2] for c in range(3)))

            def bend(b, q):
                here, was = W[b]
                now = qmul(q, was)
                pq = W.get(kin[b], base)[1]
                rot[b] = qmul((-pq[0], -pq[1], -pq[2], pq[3]), now)
                W[b] = (here, now)
            for b in bones:
                pp, pq = W.get(kin[b], base)
                W[b] = (tuple(c + d for c, d in zip(pp, qrot(pq, pos[b]))), qmul(pq, rot[b]))
                if b == "Bip01-Pelvis":
                    here = tuple(c + d for c, d in zip(W[b][0], P.get("drop", (0, 0, 0))))
                    pos[b] = qrot((-pq[0], -pq[1], -pq[2], pq[3]), tuple(c - d for c, d in zip(here, pp)))
                    W[b] = (here, W[b][1])
                    bend(b, tilt)
                elif b in ("Bip01-Spine", "Bip01-Spine1", "Bip01-Spine2"):
                    bend(b, turn(R, fwd * P.get("spine", 0) / 3))
                elif b in ("Bip01-Neck", "Bip01-Head"):
                    bend(b, turn(R, fwd * P.get("nod", 0) / 2))
                for side, s in (("R", 1), ("L", -1)):
                    arm, leg = P.get("arms", {}).get(side), P.get("legs", {}).get(side)
                    if arm and b == f"Bip01-{side}-UpperArm":
                        bend(b, aim(qrot(W[b][1], pos[f"Bip01-{side}-Forearm"]), to(arm[0], s), arm[2]))
                    elif arm and b == f"Bip01-{side}-Forearm":
                        bend(b, aim(qrot(W[b][1], pos[f"Bip01-{side}-Hand"]), to(arm[1], s), arm[2]))
                    elif leg and b == f"Bip01-{side}-Thigh":
                        bend(b, aim(qrot(W[b][1], pos[f"Bip01-{side}-Calf"]), to(leg[0], s), 1.0))
                    elif leg and b == f"Bip01-{side}-Calf":
                        bend(b, aim(qrot(W[b][1], pos[f"Bip01-{side}-Foot"]), to(leg[1], s), 1.0))
                    elif P.get("toes") and b == f"Bip01-{side}-Foot":  # pointed like a swimmer's
                        bend(b, turn(R, -fwd * -38))
                    elif P.get("feet") and b in (f"Bip01-{side}-Thigh", f"Bip01-{side}-Calf", f"Bip01-{side}-Foot"):
                        T = W0[f"Bip01-{side}-Foot"][0]
                        if b.endswith("Foot"):                         # the sole stays as it was
                            now = W0[b][1]
                            rot[b] = qmul((-pq[0], -pq[1], -pq[2], pq[3]), now)
                            W[b] = (W[b][0], now)
                        elif b.endswith("Calf"):
                            bend(b, aim(qrot(W[b][1], pos[f"Bip01-{side}-Foot"]), unit(tuple(c - d for c, d in zip(T, W[b][0]))), 1.0))
                        else:
                            l1, l2 = (math.sqrt(sum(c * c for c in pos[f"Bip01-{side}-{e}"])) for e in ("Calf", "Foot"))
                            v = tuple(c - d for c, d in zip(T, W[b][0]))
                            far = min(math.sqrt(sum(c * c for c in v)), (l1 + l2) * .999)
                            v = unit(v)
                            x = (l1 * l1 - l2 * l2 + far * far) / (2 * far)
                            h = math.sqrt(max(0.0, l1 * l1 - x * x))
                            hint = unit(tuple(f + .22 * s * r for f, r in zip(F0, R0)))
                            along = sum(p * q for p, q in zip(hint, v))
                            side_ = unit(tuple(p - along * q for p, q in zip(hint, v)))
                            bend(b, aim(qrot(W[b][1], pos[f"Bip01-{side}-Calf"]), unit(tuple(x * p + h * q for p, q in zip(v, side_))), 1.0))
            if i == 0 and name in ("m_aim", "m_crouch_still"):         # where the rifle sits: in the hand when aiming, across the back otherwise
                bone = "Bip01-R-Hand" if name == "m_aim" else "Bip01-Spine2"
                now = (W if name == "m_aim" else W0)[bone]
                seat, q = now
                if name == "m_aim":
                    palm = qrot(q, pos["Bip01-R-Finger2"])
                    ax, up_, seat = F0, U0, tuple(c + d * .75 for c, d in zip(seat, palm))
                else:
                    ax, up_ = unit(tuple(u * .92 - r * .42 for u, r in zip(U0, R0))), tuple(-c for c in F0)
                    seat = tuple(c - f * 17 - a * 26 for c, f, a in zip(seat, F0, ax))
                iq = (-q[0], -q[1], -q[2], q[3])
                v, X_, Z_ = qrot(iq, tuple(c - d for c, d in zip(seat, now[0]))), qrot(iq, ax), qrot(iq, up_)
                ro = unreal.MathLibrary.make_rot_from_xz(unreal.Vector(*X_), unreal.Vector(*Z_))
                hold[name] = dict(bone=bone, at=list(v), rot=[ro.roll, ro.pitch, ro.yaw])
                json.dump(hold, open(os.path.join(SRC, "..", "export", "rifle.json"), "w"))
            for b in bones:
                keys[b][0].append(unreal.Vector(*pos[b]))
                keys[b][1].append(unreal.Quat(*rot[b]))
                keys[b][2].append(read[at][b].scale3d)
        c = a.controller
        c.open_bracket("moves", False)
        if n != frames:
            c.set_number_of_frames(unreal.FrameNumber(n), False)
        for b in bones:
            c.set_bone_track_keys(b, *keys[b], False)
        c.close_bracket(False)
        A.save_loaded_asset(a)
        say(name, n, "frames")


for part in os.environ.get("PARTS", "bodies,clips,turned").split(","):
    {"bodies": main, "clips": clips, "turned": turned, "shambles": shambles, "moves": moves}[part]()
    say("OK", part)
say("DONE people")
