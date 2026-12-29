"""Master materials for Pinehollow, and one instance for every recipe Blender exported.

Few masters, many instances: every house colour is an instance, so nothing has to compile twice.
"""
import json
import os

import unreal

ROOT = "/Game/Pinehollow"
MAT, TEX = ROOT + "/Materials", ROOT + "/Textures"
E = unreal.MaterialEditingLibrary
A = unreal.EditorAssetLibrary
P = unreal.MaterialProperty
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


class Graph:
    """Thin helper so a master reads top to bottom."""

    def __init__(self, name, **props):
        path = f"{MAT}/{name}"
        if A.does_asset_exist(path):
            self.m = A.load_asset(path)
            for _ in range(9):                                      # one call leaves some behind, and two grass outputs break the ground
                if not E.get_num_material_expressions(self.m):
                    break
                E.delete_all_material_expressions(self.m)
            assert not E.get_num_material_expressions(self.m), name
        else:
            self.m = TOOLS.create_asset(name, MAT, unreal.Material, unreal.MaterialFactoryNew())
        for k, v in props.items():
            self.m.set_editor_property(k, v)
        self.y = 0

    def node(self, kind, **props):
        self.y += 90
        n = E.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def link(self, a, b, pin=""):
        a, out = a if isinstance(a, tuple) else (a, "")
        assert E.connect_material_expressions(a, out, b, pin), (a.get_name(), out, b.get_name(), pin)

    def scalar(self, name, v):
        return self.node("ScalarParameter", parameter_name=name, default_value=v)

    def colour(self, name, c):
        return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*c, 1) if len(c) == 3 else unreal.LinearColor(*c))

    def tex(self, name, path, uv=None, normal=False, mask=False):
        n = self.node("TextureSampleParameter2D", parameter_name=name, texture=unreal.load_asset(path))
        n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR if mask else unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
        n.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        if uv:
            self.link(uv, n, "UVs")
        return n

    def code(self, body, out=3, more=None, **pins):
        """Custom HLSL with named inputs. more: extra results, name -> how many numbers."""
        n = self.node("Custom", code=body, output_type=getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{out}"))
        rows = []
        for k in pins:
            c = unreal.CustomInput()
            c.set_editor_property("input_name", k)
            rows.append(c)
        n.set_editor_property("inputs", rows)
        if more:
            extra = []
            for k, c in more.items():
                o = unreal.CustomOutput()
                o.set_editor_property("output_name", k)
                o.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{c}"))
                extra.append(o)
            n.set_editor_property("additional_outputs", extra)
        for k, v in pins.items():
            self.link(v, n, k)
        return n

    def out(self, **pins):
        for k, v in pins.items():
            a, o = v if isinstance(v, tuple) else (v, "")
            assert E.connect_material_property(a, o, getattr(P, "MP_" + k.upper())), k

    def done(self, *usage):
        for u in usage:
            E.set_material_usage(self.m, getattr(unreal.MaterialUsage, "MATUSAGE_" + u))
        E.recompile_material(self.m)
        A.save_loaded_asset(self.m)
        return self.m


HUE = """float a=(R-.5)*Hue*6.2832, s=sin(a), c=cos(a); float3 k=float3(.57735,.57735,.57735);
C=C*c+cross(k,C)*s+k*dot(k,C)*(1-c);"""
# how many centimetres of world one step of UV covers, straight from the screen: works on any mesh, moving or not
FRAME = """float3 dx=ddx(P), dy=ddy(P); float2 ux=ddx(UV), uy=ddy(UV); float det=ux.x*uy.y-ux.y*uy.x; det=abs(det)<1e-12?1e-12:det;
float3 T=(dx*uy.y-dy*ux.y)/det, B=(dy*ux.x-dx*uy.x)/det; float3 d=normalize(P); float dn=max(dot(d,-N),.12);
"""
WIND = """float h=saturate(L.z/900.0); float2 w=float2(1,.35);
float t=T*1.1+dot(P.xy,float2(.0009,.0013))+R*6.28;
float bend=(sin(t)+.45*sin(t*2.3+1.1))*h*h*Sway;
float leaf=sin(T*5.2+dot(P,float3(.021,.017,.013)))*Flutter*saturate(L.z/120.0);
return float3(w*(bend+leaf),leaf*.6);"""


def underwater():
    pc = A.load_asset(f"{MAT}/MPC_World")
    # ---- the view under water: green-blue distance, rays from above, a slow wobble
    g = Graph("M_Under", material_domain=unreal.MaterialDomain.MD_POST_PROCESS)
    st = g.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    sd = g.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_SCENE_DEPTH)
    uv, tm = g.node("ScreenPosition"), g.node("Time")
    wob = g.code("return UV+float2(sin(UV.y*19+T*1.3),cos(UV.x*17+T*1.1))*.0022;", 2, UV=uv, T=tm)
    g.link(wob, st, "UVs")
    wp = g.node("WorldPosition")
    tex = unreal.load_asset("/Water/Textures/Caustics/Caustics_Animated_01_HDR_Volume")
    assert isinstance(tex, unreal.VolumeTexture)
    caustics = g.node("TextureSample", texture=tex, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
                      sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    g.link(g.code("return float3((P.xy+.25*P.z)/1600,T*.12);", 3, P=wp, T=tm), caustics, "UVs")
    normal = g.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_WORLD_NORMAL)
    g.out(emissive_color=g.code("""float d=min(D.r,6000)/100; float3 a=exp(-d*float3(.34,.105,.085)); float day=1-.93*N;
float up=saturate(V.z*.5+.5); float3 deep=lerp(float3(.004,.030,.036),float3(.035,.20,.21),up*up)*day;
float q=atan2(V.y,V.x); float ray=pow(saturate(.5+.5*sin(q*23+T*.35)*sin(q*41-T*.22)),3)*saturate(V.z+.35)*day*.10;
float light=saturate(1.25*A.r)*saturate(W.z)*day*day*exp(-d*.065);
return (S.rgb+light*(S.rgb+.24)*float3(.75,1.1,1.05))*a+deep*(1-a)+ray*float3(.45,.95,.85);""", 3,
                                A=caustics, W=(normal, "Color"), S=(st, "Color"), D=(sd, "Color"), V=g.code("return -C;", 3, C=g.node("CameraVectorWS")), T=tm, N=g.node("CollectionParameter", collection=pc, parameter_name="Night")))
    g.done()


def masters():
    noise, ripples = f"{TEX}/noise", f"{TEX}/ripples"
    white, flat_n = "/Engine/EngineResources/WhiteSquareTexture", "/Engine/EngineMaterials/DefaultNormal"
    made = {}
    mpc = f"{MAT}/MPC_World"                                        # what the whole world shares: how dark it is outside
    pc = A.load_asset(mpc) if A.does_asset_exist(mpc) else TOOLS.create_asset("MPC_World", MAT, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    if not pc.get_editor_property("vector_parameters"):               # where somebody moves in the water (x, y, height) and how strongly
        q = unreal.CollectionVectorParameter()
        q.set_editor_property("parameter_name", "Ripple")
        q.set_editor_property("default_value", unreal.LinearColor(0, 0, -99999, 0))
        pc.set_editor_property("vector_parameters", [q])
        A.save_loaded_asset(pc)
    if not pc.get_editor_property("scalar_parameters"):
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", "Night")
        p.set_editor_property("default_value", 0.0)
        pc.set_editor_property("scalar_parameters", [p])
        A.save_loaded_asset(pc)
    dark = lambda g: g.node("CollectionParameter", collection=pc, parameter_name="Night")

    # rooms: nothing of the blue sky reaches in, the daylight through the windows and the lamps does
    def room(g, colour):
        inn = g.scalar("Indoor", 0)
        g.out(ambient_occlusion=g.code("return lerp(1,.06,I);", 1, I=inn))
        return g.code("return C.rgb*I*lerp(float3(.70,.64,.55),float3(.24,.17,.10),N);", 3, C=colour, I=inn, N=dark(g))

    # ---- walls, roofs, wood, stone, concrete: a tiling picture in metres, tinted, with large soft wear
    g = Graph("M_Surface")
    uv = g.code("return UV*S;", 2, UV=g.node("TextureCoordinate"), S=g.scalar("Tiling", .5))
    wp = g.node("WorldPosition")
    far = g.tex("Noise", noise, g.code("return P.xy*.00021+P.z*float2(.0003,.0002);", 2, P=wp), mask=True)
    base = g.tex("Base", white, uv)
    col = g.code("return B*T.rgb*lerp(1,lerp(.62,1.14,saturate(N*1.7-.35)),Wear);", 3, B=base, T=g.colour("Tint", (1, 1, 1)), N=(far, "R"), Wear=g.scalar("Wear", .7))
    g.out(base_color=col, emissive_color=room(g, col))
    nor = g.tex("Normal", flat_n, uv, normal=True)
    g.out(normal=g.code("return normalize(float3(N.xy*K,N.z));", 3, N=nor, K=g.scalar("NormalStrength", 1)))
    rough = g.tex("Rough", noise, uv, mask=True)
    g.out(roughness=g.code("return saturate(R*K);", 1, R=(rough, "R"), K=g.scalar("RoughMul", .8)), metallic=g.scalar("Metal", 0))
    made["surface"] = g.done("INSTANCED_STATIC_MESHES")

    # ---- plain paint, metal, plastic. Car paint is the same thing with a low roughness
    g = Graph("M_Flat")
    wp = g.node("WorldPosition")
    n = g.tex("Noise", noise, g.code("float3 a=abs(N); return (a.z>.6?P.xy:a.x>a.y?P.yz:P.xz)*.0013;", 2, P=wp, N=g.node("VertexNormalWS")), mask=True)
    col = g.code("return C.rgb*lerp(1-W*2.0,1,saturate(N*1.6-.2));", 3, C=g.colour("Colour", (.5, .5, .5)), N=(n, "G"), W=g.scalar("Wear", .12))
    g.out(base_color=col, metallic=g.scalar("Metal", 0), roughness=g.code("return saturate(R+(N-.5)*.18);", 1, R=g.scalar("Rough", .6), N=(n, "B")))
    g.out(emissive_color=g.code("return C.rgb*E+R;", 3, C=g.colour("Glow", (0, 0, 0)), E=g.code("return E*lerp(.35,1,N);", 1, E=g.scalar("GlowPower", 0), N=dark(g)), R=room(g, col)))
    made["flat"] = g.done("INSTANCED_STATIC_MESHES", "SKELETAL_MESH")

    # ---- the same, with colour, roughness and metal read from the corners of the mesh: one draw for all the plain parts
    g = Graph("M_Paint")
    wp, v = g.node("WorldPosition"), g.node("VertexColor")
    n = g.tex("Noise", noise, g.code("float3 a=abs(N); return (a.z>.6?P.xy:a.x>a.y?P.yz:P.xz)*.0013;", 2, P=wp, N=g.node("VertexNormalWS")), mask=True)
    col = g.code("return C*C*lerp(.90,1,saturate(N*1.6-.2));", 3, C=v, N=(n, "G"))
    g.out(base_color=col, emissive_color=room(g, col), metallic=g.code("return step(.5,A);", 1, A=(v, "A")),
          roughness=g.code("return saturate(frac(A*2)+(N-.5)*.18);", 1, A=(v, "A"), N=(n, "B")))
    made["paint"] = g.done("INSTANCED_STATIC_MESHES", "SKELETAL_MESH")

    # ---- the sky dome: Unreal's own atmosphere, painted clouds that drift and thin out, and stars at night
    g = Graph("M_Sky", shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True, is_sky=True)
    view, sun = g.node("CameraVectorWS"), g.node("SkyAtmosphereLightDirection")
    uv = "float3 d=-V; float k=1/(max(d.z,0)+.16); float2 u=d.xy*k; "
    a = g.tex("CloudA", noise, g.code(uv + "return u*.085+T*float2(.00042,.00016);", 2, V=view, T=g.node("Time")), mask=True)
    b = g.tex("CloudB", noise, g.code(uv + "return u*.31+T*float2(.0011,.0002);", 2, V=view, T=g.node("Time")), mask=True)
    c = g.tex("CloudS", noise, g.code(uv + "return (u+S.xy*.13)*.085+T*float2(.00042,.00016);", 2, V=view, S=sun, T=g.node("Time")), mask=True)
    star = g.tex("Stars", noise, g.code(uv + "return u*2.7;", 2, V=view), mask=True)
    g.out(emissive_color=g.code("""float3 d=-V; float up=saturate(d.z*7); float day=1-Night;
float n=A.r*.62+B.g*.24+B.b*.14, m=C.r*.62+B.g*.24+B.b*.14; float t=smoothstep(1-Cover,1-Cover+.30,n)*up; float thick=smoothstep(1-Cover,1-Cover+.45,m);
float glow=pow(saturate(dot(d,S)),24)*.9; float3 sunc=lerp(float3(1.0,.42,.18),float3(1,.95,.88),saturate(S.z*3));
float3 lit=sunc*(exp(-thick*1.7)*1.05+.10+glow*(1-thick)); float3 cl=Sky*.55+lit*Bright*day+float3(.0016,.0020,.0032);
float st=pow(saturate((N.r*N.g*N.b-.30)*9),4)*(1-day)*up; return lerp(Sky+Disk+st*.35*float3(.8,.9,1.1),cl,t*.94);""", 3, V=view, S=sun, A=a, B=b, C=c, N=star, Night=dark(g), Sky=g.node("SkyAtmosphereViewLuminance"), Disk=g.node("SkyAtmosphereLightDiskLuminance"),
                                 Cover=g.scalar("Cover", .47), Bright=g.scalar("Bright", 5.5)))
    made["sky"] = g.done()

    # ---- scanned rocks, logs, stumps
    g = Graph("M_Scan")
    uv = g.node("TextureCoordinate")
    g.out(base_color=g.code("return B*T.rgb;", 3, B=g.tex("Base", white, uv), T=g.colour("Tint", (1, 1, 1))), normal=g.tex("Normal", flat_n, uv, normal=True))
    arm = g.tex("Rough", noise, uv, mask=True)
    g.out(roughness=(g.code("return lerp(A.r,A.g,U);", 1, A=arm, U=g.scalar("IsARM", 1)), ""))
    made["scan"] = g.done("INSTANCED_STATIC_MESHES")

    # ---- leaves: cut-out cards, darker inside the crown, light passing through, moving in the wind
    leafy = dict(two_sided=True, blend_mode=unreal.BlendMode.BLEND_MASKED, shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)

    def plant(g, c, sway, flutter, blades=False):
        rnd = g.node("PerInstanceRandom")
        c = g.code("float3 C=X;" + HUE + "return C*(1+(frac(R*7.13)-.5)*Val);", 3, X=c, R=rnd, Hue=g.scalar("Hue", .05), Val=g.scalar("Val", .4))
        g.out(base_color=c, subsurface_color=g.code("return C*T*2.2;", 3, C=c, T=g.scalar("Through", .35)), roughness=g.scalar("Rough", .8), specular=g.scalar("Spec", .12))
        if blades:                                                      # blades have no picture and so no tangents: light them by the way they lean in the world
            g.m.set_editor_property("tangent_space_normal", False)
            g.out(normal=g.node("VertexNormalWS"))
        else:
            g.out(normal=g.code("return float3(0,0,S);", 3, S=g.node("TwoSidedSign")))
        g.out(world_position_offset=g.code(WIND, 3, L=g.node("LocalPosition"), P=g.node("WorldPosition"), T=g.node("Time"), R=rnd, Sway=g.scalar("Sway", sway), Flutter=g.scalar("Flutter", flutter)))

    g = Graph("M_Leaves", opacity_mask_clip_value=.35, **leafy)
    t = g.tex("Base", white, g.node("TextureCoordinate"))
    plant(g, g.code("return B*T.rgb*V.r;", 3, B=t, T=g.colour("Tint", (1, 1, 1)), V=g.node("VertexColor")), 22, 2.2)
    g.out(opacity_mask=(t, "A"))
    made["cards"] = g.done("INSTANCED_STATIC_MESHES")

    g = Graph("M_Blades", **{**leafy, "blend_mode": unreal.BlendMode.BLEND_OPAQUE})
    plant(g, g.code("return lerp(D.rgb,L.rgb,saturate(UV.x));", 3, D=g.colour("Dark", (.03, .06, .01)), L=g.colour("Light", (.2, .3, .05)), UV=g.node("TextureCoordinate")), 60, 1.6, True)
    made["foliage"] = g.done("INSTANCED_STATIC_MESHES")

    # ---- house windows: real glass over a room drawn in perspective behind each pane
    g = Graph("M_Window")
    room = g.code(FRAME + """float2 W=float2(length(T),length(B))*.01; float up=B.z>0?1:-1;                 // the pane in metres
float3 e=float3(dot(d,T)/length(T),up*dot(d,B)/length(B),dn); float y0=up>0?UV.y:1-UV.y;
float2 id=floor(O.xy/260.0)+floor(O.z/280.0)*7.0; float r=frac(sin(dot(id,float2(12.9898,78.233)))*43758.5453);
float3 S=Shop>.5?float3(3,3.1,5.5):float3(3.6,2.5,3.8); float px=Shop>.5?frac(UV.x)*3:1.8+(UV.x-.5)*W.x;
float3 o=float3(px,(Shop>.5?.55:.85)+y0*W.y,0); float3 far=(step(0,e)*S-o)/(abs(e)>1e-4?e:1e-4); float t=min(min(far.x,far.y),far.z); float3 h=o+e*t;
float3 wall=lerp(float3(.42,.37,.30),float3(.28,.33,.34),r), c=wall; float soft=saturate(1.2-fwidth(h.x+h.y+h.z)*2);
if(Shop<.5){
 if(t==far.y) c=e.y<0?float3(.20,.12,.065)*(.8+.3*step(.06,frac(h.x*7))):float3(.55,.53,.49);
 else if(t==far.z){ if(h.y<.12) c=float3(.6,.58,.54); if(h.x>.25&&h.x<1.15&&h.y<2.05) c=float3(.36,.25,.16)*(abs(h.x-.7)<.40&&h.y<2.0?1:.6);
  float2 q=abs(h.xy-float2(2.35,1.6)); if(q.x<.42&&q.y<.3) c=q.x>.38||q.y>.26?float3(.07,.045,.03):lerp(float3(.20,.30,.36),float3(.55,.42,.24),saturate(frac(r*5)+h.y-1.6)); }
 else if(h.z>1.5&&h.z<2.7&&h.y<2.0){ float2 q=frac(float2(h.z*2.2,h.y*2.9)); float k=frac(sin(dot(floor(float2(h.z*24,h.y*2.9)),float2(12.9,78.2)))*43758.5); c=q.y<.10?float3(.14,.085,.05):q.y<.55+.35*k?lerp(float3(.30,.10,.07),float3(.10,.16,.24),k)*(.6+k):float3(.05,.035,.025); }
 float tl=(2.1-o.z)/e.z; float3 l=o+e*tl; if(tl<t){ if(abs(l.x-1.0)<.75&&l.y<.82) c=l.y>.42&&l.y<.46?float3(.02,.02,.02):float3(.17,.20,.22)*(.8+.25*l.y);
  float2 q=l.xy-float2(2.55,1.25); if(abs(q.x)<.14+.06*(-q.y/.16)&&abs(q.y)<.16) c=float3(1.1,.86,.55); else if(abs(q.x)<.012&&l.y<1.1) c=float3(.06,.05,.04); }
 c*=lerp(1.0,.36,saturate(h.z/S.z));
 float fold=.78+.22*sin(UV.x*W.x*62); float cur=smoothstep(.33,.345,abs(UV.x-.5)+y0*.05*0+(1-y0)*.05); c=lerp(c,float3(.62,.57,.47)*fold*lerp(.8,1,r),cur*.9);
} else {
 if(t==far.y){ if(e.y<0){ float2 q=floor(h.xz/.5); c=lerp(float3(.22,.21,.19),lerp(float3(.30,.28,.25),float3(.15,.14,.13),frac((q.x+q.y)*.5)*2),soft); } else { float2 q=frac(float2(h.x/1.5,h.z/1.3)); c=(abs(q.x-.5)<.30&&abs(q.y-.5)<.12)?float3(1.9,1.8,1.6):float3(.45,.44,.41); } }
 else { float2 a=t==far.z?h.xy:h.zy; float ry=a.y/.44; float2 cell=float2(floor(a.x/.13),floor(ry)); float3 k=frac(sin(dot(cell+r*31,float2(12.99,78.2)))*float3(43758.5,22578.1,19642.3));
  float fy=frac(ry); float3 goods=lerp(dot(k,.333),k,.7)*.6+.05; c=fy<.62-.3*k.y?goods:float3(.06,.055,.05); c=lerp(float3(.22,.20,.18),c,soft); if(fy>.93) c=float3(.30,.22,.14); if(a.y>2.2) c=wall*1.1; }
 float tc=(1.9-o.z)/e.z; float3 l=o+e*tc; if(tc<t&&l.y<1.0&&l.x>.35&&l.x<2.3) c=l.y>.95?float3(.42,.33,.22):float3(.19,.125,.075)*(.8+.2*step(.04,frac(l.x/.49)));
 c*=lerp(1.05,.55,saturate(h.z/S.z)); }
float F=.04+.96*pow(1-dn,5); return float4(c*(1-F),F);""", 4, UV=g.node("TextureCoordinate"), P=g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE), N=g.node("VertexNormalWS"),
                  O=g.node("ObjectPositionWS"), Shop=g.scalar("Shop", 0))
    lit = g.scalar("Lit", 0)
    g.out(base_color=g.code("return R.rgb*.06;", 3, R=room), roughness=g.scalar("Rough", .03), specular=g.scalar("Spec", 1.0))
    g.out(emissive_color=g.code("return R.rgb*lerp(1.15+Lit*.35,.015+Lit*float3(4.2,2.7,1.35),Night);", 3, R=room, Lit=lit, Night=dark(g)))
    made["window"] = g.done("INSTANCED_STATIC_MESHES")

    # ---- see-through glass for vehicles, shop fronts and Will's own house
    g = Graph("M_Glass", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    fr = g.node("Fresnel", exponent=4.0, base_reflect_fraction=.05)
    g.out(base_color=g.colour("Tint", (.02, .03, .032)), roughness=g.scalar("Rough", .04), specular=g.scalar("Spec", 1), opacity=g.code("return lerp(O,.92,F);", 1, O=g.scalar("Opacity", .34), F=fr))
    made["glass"] = g.done("INSTANCED_STATIC_MESHES", "SKELETAL_MESH")

    # ---- headlamps, tail lamps, grilles, plates, mirrors. The corner colour says which; bowls, bulbs and mesh are worked out behind the surface
    g = Graph("M_Detail", tangent_space_normal=False)
    lit = g.scalar("Lit", 0)
    pl = g.tex("Plates", f"{TEX}/car_plates", g.code("float2 c=float2(fmod(Cell,4),floor(Cell/4)); float2 q=float2(UV.x/.31+.5,(UV.y-1)/.11+.5); return (saturate(q)*.98+.01+c)*.25;", 2, UV=g.node("TextureCoordinate"),
                                                      Cell=g.code("return floor(frac(R+Own)*15.99);", 1, R=g.node("PerInstanceRandom"), Own=g.scalar("Plate", 0))))
    c = g.code(FRAME + """float k=floor(K.r*8); float2 q=float2(UV.x,UV.y-1); float3 tx=T/length(T), ty=B/length(B); float2 dq=float2(dot(d,tx),dot(d,ty))/dn;
float3 C=0, nn=N, E=0; float M=0, Ro=.08; float F=pow(1-dn,4); float fw=length(fwidth(q));
if(k<.5||k>3.5&&k<4.5){                                                                      // headlamp: chrome bowls round a projector, behind a clear lens
 float R=.050, D=.062, st=.118; float2 ce=float2((floor(q.x/st)+.5)*st,0); float who=fmod(abs(floor(q.x/st)),2); float t=D*.7;
 for(int i=0;i<5;i++){ float2 a=(q+dq*t-ce)/R; t=max(D*(1-dot(a,a)),.004); }
 float2 a=q+dq*t-ce; float ra=length(a)/R; float ang=atan2(a.y,a.x);
 if(ra<1){ float2 g2=a/R*(2*D/R); g2+=float2(-a.y,a.x)/max(length(a),1e-4)*.16*sin(ang*22)*smoothstep(.45,.6,ra); nn=normalize(N-g2.x*tx-g2.y*ty); C=float3(.92,.94,.96); M=1; Ro=.07;
  if(who<.5){ float2 b=q+dq*.016-ce; float rb=length(b)/.031; if(rb<1){ nn=normalize(N*sqrt(1-rb*rb*.8)+(b.x*tx+b.y*ty)/.031*.85); C=float3(.035,.045,.06); M=0; Ro=.02; E=Lit*float3(1,.95,.86)*26; } else if(rb<1.18){ C=float3(.75,.77,.8); } }
  else if(ra<.24){ nn=N; C=.9; M=0; E=Lit*float3(1,.93,.80)*40; } E+=Lit*float3(1,.95,.86)*9*exp(-ra*2.2); }
 else { C=float3(.030,.031,.034)*(1+.7*step(.5,frac(q.y/.006))*saturate(1-fw/.004)); Ro=.35; float rim=saturate(1-abs(ra-1.05)/.05); C=lerp(C,.75,rim*.8); M=rim; E=rim*float3(.85,.92,1)*Lit*6; } }
else if(k<1.5){ C=float3(.62,.20,.02)*(.55+.6*frac(q.y/.008)); nn=normalize(N+ty*.5*(frac(q.y/.008)-.5)); Ro=.10; }
else if(k<2.5){                                                                             // tail lamp: rows of small lights in a deep red shell
 float2 a=q+dq*.022; float2 c2=(frac(a/.021)-.5)*.021; float rr=length(c2)/.0085; float vis=saturate(1.3-fw/.012); float dotv=smoothstep(1,.75,rr)*vis;
 float bar=step(frac(a.y/.084+.25),.5); C=lerp(float3(.13,.004,.005),float3(.42,.012,.010),bar); C=lerp(C,float3(.80,.06,.045),dotv*bar);
 nn=normalize(N+(c2.x*tx+c2.y*ty)*60*dotv+ty*.25*(frac(a.y/.042)-.5)); Ro=.09; E=float3(1,.035,.02)*(Lit*1.6+Brake*9)*lerp(.35,1.6,dotv)*lerp(.25,1,bar); }
else if(k<3.5){                                                                             // grille: a honeycomb with the radiator dark behind it
 float2 s2=float2(.030,.0173); float2 a1=abs(frac(q/s2)-.5)*s2, a2=abs(frac(q/s2+.5)-.5)*s2; float e1=max(a1.x*.5+a1.y*.866,a1.x), e2=max(a2.x*.5+a2.y*.866,a2.x); float e=min(e1,e2);
 float w=smoothstep(.0056,.0062,e); float2 bq=q+dq*.055; float fin=.5+.5*step(.5,frac(bq.x/.007)); float far=saturate(fw/.006-.4);
 C=lerp(float3(.010,.010,.011)*fin,float3(.055,.057,.06),w); C=lerp(C,float3(.026,.027,.028),far); M=0; Ro=lerp(.7,.22,w); }
else if(k<5.5){ C=PL.rgb; Ro=.32; }
else { C=.93; M=1; Ro=.02; }
if(k<2.5){ nn=normalize(lerp(nn,N,F)); Ro=lerp(Ro,.03,F); M*=1-F*.6; }
Norm=nn; Rou=Ro; Met=M; Emi=E; return C;""", 3, dict(Norm=3, Rou=1, Met=1, Emi=3), UV=g.node("TextureCoordinate"), P=g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE),
               N=g.node("VertexNormalWS"), K=g.node("VertexColor"), PL=pl, Lit=lit, Brake=g.scalar("Brake", 0))
    g.out(base_color=c, normal=(c, "Norm"), roughness=(c, "Rou"), metallic=(c, "Met"), emissive_color=(c, "Emi"), specular=g.scalar("Spec", .9))
    made["detail"] = g.done("INSTANCED_STATIC_MESHES", "SKELETAL_MESH")

    # ---- car paint: colour under a hard clear coat, darker at grazing angles, dust along the sills
    g = Graph("M_CarPaint")
    wp = g.node("WorldPosition")
    n = g.tex("Noise", noise, g.code("return P.xy*.0011+P.z*float2(.0013,.0009);", 2, P=g.node("LocalPosition")), mask=True)
    dirt = g.code("return saturate((62-L.z)/45)*saturate(N.r*1.8-.25)*Dirt;", 1, L=g.node("LocalPosition"), N=n, Dirt=g.scalar("Dirt", .55))
    g.out(base_color=g.code("return lerp(C.rgb*lerp(.72,1.06,F),float3(.16,.135,.10),D);", 3, C=g.colour("Colour", (.5, .05, .04)), F=g.code("return saturate(dot(N,V));", 1, N=g.node("VertexNormalWS"), V=g.node("CameraVectorWS")), D=dirt),
          metallic=g.code("return M*(1-D);", 1, M=g.scalar("Metal", .30), D=dirt), roughness=g.code("return lerp(R+N.b*.05,.8,D);", 1, R=g.scalar("Rough", .10), N=n, D=dirt), specular=g.scalar("Spec", .85))
    made["carpaint"] = g.done("INSTANCED_STATIC_MESHES", "SKELETAL_MESH")

    # ---- roads: worn asphalt with painted lines. UV is metres across and along
    g = Graph("M_Road")
    wp = g.node("WorldPosition")
    uv = g.code("return P.xy*.0033;", 2, P=wp)
    n = g.tex("Noise", noise, g.code("return P.xy*.0004;", 2, P=wp), mask=True)
    line = g.code("""float a=abs(UV.x), w=saturate((N.b-.33)*3.2+.35); float e=fwidth(UV.x)+.004;
float3 c=B*T.rgb*lerp(.66,1.22,saturate(N.r*1.5-.25)); c*=1-.16*saturate(1-abs(a-W*.24)/.55); c=lerp(c,c*.55,step(.72,N.g)*.5);
float d=0; if(Style>1.5){d=1-smoothstep(.055,.055+e,abs(a-.16)); c=lerp(c,float3(.55,.33,.045),d*w);} else if(Style>.5){d=(1-smoothstep(.065,.065+e,a))*step(frac(UV.y/9),.36); c=lerp(c,float3(.64,.60,.42),d*w);}
if(Edge>.5){float k=1-smoothstep(.055,.055+e,abs(a-(W*.5-.55))); c=lerp(c,float3(.66,.64,.57),k*w);} return c;""", 3,
                  UV=g.node("TextureCoordinate"), B=g.tex("Base", white, uv), T=g.colour("Tint", (1, 1, 1)), N=n, W=g.scalar("Width", 10), Style=g.scalar("Style", 0), Edge=g.scalar("Edge", 0))
    g.out(base_color=line, normal=g.tex("Normal", flat_n, uv, normal=True), roughness=g.code("return lerp(.92,.72,saturate(N*2-.6));", 1, N=(n, "G")))
    made["road"] = g.done()

    # ---- lake and river: clear at the edge, dark in the deep, two moving ripple layers
    g = Graph("M_Water", shading_model=unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER, two_sided=True, refraction_method=unreal.RefractionMode.RM_INDEX_OF_REFRACTION)
    wp, tm = g.node("WorldPosition"), g.node("Time")
    a = g.tex("RipA", ripples, g.code("return P.xy*.00042+T*D.xy*.011;", 2, P=wp, T=tm, D=g.colour("Flow", (1, .3, 0))), normal=True)
    b = g.tex("RipB", ripples, g.code("return P.yx*.0013-T*D.yx*.017;", 2, P=wp, T=tm, D=g.colour("Flow", (1, .3, 0))), normal=True)
    rp = g.node("CollectionParameter", collection=pc, parameter_name="Ripple")
    ring = g.code("""float2 d=P.xy-R.xy; float r=length(d)+1; float near=saturate(1-abs(P.z-R.z)/60);
float a=R.w*near*(exp(-r/230)*sin(r*.060-T*8.0)+.55*exp(-r/520)*sin(r*.027-T*4.6)); return d/r*a;""", 2, P=wp, R=rp, T=tm)
    g.out(refraction=g.scalar("Bend", 1.33))
    g.out(normal=g.code("float3 n=A+B; return normalize(float3(n.xy*K+W*1.1,1.6));", 3, A=a, B=b, K=g.scalar("Chop", .35), W=ring), roughness=g.scalar("Rough", .05), specular=g.scalar("Spec", .55))
    foam = g.tex("Noise", noise, g.code("return float2(UV.x*.05,UV.y*.011-T*.09);", 2, UV=g.node("TextureCoordinate"), T=tm), mask=True)
    g.out(base_color=g.code("return lerp(float3(.004,.018,.020),float3(.62,.68,.67),saturate((N-.60)*6)*F);", 3, N=(foam, "G"), F=g.scalar("Foam", 0)), metallic=g.scalar("Metal", 0))
    w = g.node("SingleLayerWaterMaterialOutput")
    g.link(g.colour("Scatter", (.0006, .0022, .0020)), w, "ScatteringCoefficients")
    g.link(g.colour("Absorb", (.0062, .0019, .0014)), w, "AbsorptionCoefficients")
    g.link(g.scalar("Phase", .2), w, "PhaseG")
    made["water"] = g.done()

    underwater()

    # ---- animals: the coat is painted on the points, the hair is a fine streak that lies along the body
    g = Graph("M_Animal")
    lp = g.node("VertexInterpolator")                                  # the unposed point exists only per vertex
    g.link(g.node("PreSkinnedPosition"), lp, "")
    n = g.tex("Noise", noise, g.code("return float2(P.x*.006,(P.y+P.z)*.034)*Fine;", 2, P=lp, Fine=g.scalar("Fine", 1)), mask=True)
    far = g.code("return saturate(1-D/900);", 1, D=g.node("PixelDepth"))
    f = g.code("return saturate(dot(N,V));", 1, N=g.node("VertexNormalWS"), V=g.node("CameraVectorWS"))
    g.out(base_color=g.code("return C.rgb*Tint.rgb*lerp(1,lerp(.62,1.30,N.g),.35+.65*W)*lerp(1.22,.96,F);", 3, C=g.node("VertexColor"), Tint=g.colour("Tint", (1, 1, 1)), N=n, W=far, F=f),
          normal=g.code("return normalize(float3((N.r-.5)*.9*W,(N.g-.5)*1.5*W,1));", 3, N=n, W=far), roughness=g.scalar("Rough", .82), specular=g.scalar("Spec", .22))
    made["animal"] = g.done("SKELETAL_MESH")

    # ---- the ground: masks painted by Blender decide grass, forest floor, soil, sand and rock; cliffs use side projection
    g = Graph("M_Ground")
    wp = g.node("WorldPosition")
    muv = g.code("return P.xy/500000.0+.5;", 2, P=wp)
    mask = g.tex("Mask", f"{TEX}/mask", muv, mask=True)
    mask.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS)
    big = g.tex("NoiseBig", noise, g.code("return P.xy*.000021;", 2, P=wp), mask=True)
    mid = g.tex("NoiseMid", noise, g.code("return P.xy*.00031;", 2, P=wp), mask=True)
    T = lambda nm, key, m: (g.tex(nm, f"{TEX}/{key}_diff_1k", m), g.tex(nm + "N", f"{TEX}/{key}_nor_1k", m, normal=True))
    near = g.code("return P.xy*.0048;", 2, P=wp)
    grass, forest = T("Grass", "leafy_grass", near), T("Forest", "forrest_ground_03", g.code("return P.xy*.0038;", 2, P=wp))
    soil, sand = g.tex("Soil", f"{TEX}/brown_mud_dry_diff_1k", g.code("return P.xy*.0038;", 2, P=wp)), g.tex("Sand", f"{TEX}/coast_sand_01_diff_1k", g.code("return P.xy*.0017;", 2, P=wp))
    side = g.code("float3 n=abs(N); return (n.x>n.y?P.yz:P.xz)*.0011*float2(1,-1);", 2, P=wp, N=g.node("VertexNormalWS"))
    rock = T("Rock", "rock_face_03", side)
    w = g.code("""float m=(D.g-.5)*.9; float f=saturate(M.r+m*.55), so=saturate(M.b*1.1), sa=saturate(M.a*1.15+m*.3), r=saturate((M.g+m*.5+(1-saturate(N.z*1.12-.06))*.5-.3)*2.6);
return float4(f,so*(1-r),sa*(1-r),r);""", 4, M=(mask, "RGBA"), D=mid, N=g.node("VertexNormalWS"))
    gm = g.tex("GrassMask", f"{TEX}/grass", muv, mask=True)
    gm.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS)
    dist = g.code("return saturate((D-1200.0)/16000.0);", 1, D=g.node("PixelDepth"))
    col = g.code("""float hue=saturate((A.r*.8+D.b*.45-.42)*2.0);
float3 gr=lerp(G*TG.rgb,G*TP.rgb,hue)*lerp(.72,1.24,saturate(D.r*1.5-.25)); gr=lerp(gr,dot(gr,.333)*float3(1.06,1.10,.66),Far*.45)*lerp(1,lerp(.50,1.32,saturate(D.r*.7+D.b*.6-.15)),Far);
float3 fo=lerp(F*TF.rgb,gr,saturate((D.b-.52)*3)*.6); float3 c=lerp(gr,fo,W.x); c=lerp(c,So*TS.rgb*lerp(.75,1.15,D.g)*(1+.22*sin(P.x*.07+P.y*.012)*(1-Far*.6)),W.y); c=lerp(c,Sa*TA.rgb,W.z);
float crop=saturate(K*6)*(1-smoothstep(.0,.2,W.w)); c=lerp(c,(K>.75?float3(.36,.255,.085):float3(.085,.135,.030))*lerp(.72,1.22,D.g)*(.90+.16*sin(P.x*.0146)),crop*saturate((Z-5000)/3500));
float band=.80+.20*sin(P.z*.0050+A.g*14+D.r*3); return lerp(c,R*TR.rgb*band,W.w);""", 3, G=grass[0], F=forest[0], So=soil, Sa=sand, R=rock[0], W=w, A=big, D=mid, Far=dist, P=wp, K=(gm, "B"), Z=g.node("PixelDepth"),
                 # wanted colour divided by the average of the picture, as terrain.py does
                 TG=g.colour("GrassLush", (.26, .44, .37)), TP=g.colour("GrassPale", (.52, .64, .72)), TF=g.colour("ForestTint", (.26, .32, .2)), TS=g.colour("SoilTint", (1.05, 1.1, 1.02)), TA=g.colour("SandTint", (2.45, 2.42, 2.14)), TR=g.colour("RockTint", (.91, 1.29, 1.9)))
    g.out(base_color=col, normal=g.code("float3 n=lerp(lerp(G,F,W.x),R,W.w); return normalize(float3(n.xy*lerp(1.25,.25,Far),n.z));", 3, G=grass[1], F=forest[1], R=rock[1], W=w, Far=dist),
          roughness=g.code("return lerp(.93,.80,W.w);", 1, W=w), specular=g.scalar("Spec", .22))
    made["ground"], made["ground_graph"], made["ground_pins"] = g.m, g, dict(grass=(gm, "R"), lawn=(gm, "G"), w=w)

    # ---- mountains outside the map
    g = Graph("M_Far")
    wp, nn = g.node("WorldPosition"), g.node("VertexNormalWS")
    n1, n2 = g.tex("NoiseA", noise, g.code("return P.xy*.0000065;", 2, P=wp), mask=True), g.tex("NoiseB", noise, g.code("return (P.xy+P.z*float2(.6,.4))*.00005;", 2, P=wp), mask=True)
    g.out(base_color=g.code("""float s=B.b*.6+A.b*.4; float3 tr=lerp(float3(.010,.022,.010),float3(.052,.085,.030),saturate(s*2-.55)); float3 st=lerp(float3(.10,.095,.09),float3(.27,.25,.22),B.r);
float k=max(saturate((.80-N.z-(s-.5)*.5)*7),saturate((P.z*.01+s*160-600)*.008)); float3 c=lerp(tr,st,k); return lerp(c,float3(.80,.85,.92),saturate((P.z*.01+s*260-820)*.02)*saturate(N.z*1.2));""", 3, A=n1, B=n2, P=wp, N=nn),
          roughness=g.scalar("Rough", 1), specular=g.scalar("Spec", .08))
    made["far"] = g.done()
    return made


def finish_ground(made, types):
    """Hooks the grass onto the ground: wild grass outside, mown lawn in yards. Unreal grows it around the camera."""
    g, p = made["ground_graph"], made["ground_pins"]
    out = g.node("LandscapeGrassOutput")
    rows = []
    for nm in types:
        r = unreal.GrassInput()
        r.set_editor_property("name", nm)
        r.set_editor_property("grass_type", types[nm])
        rows.append(r)
    out.set_editor_property("grass_types", rows)
    if "Wild" in types:
        g.link(g.code("return G*(1-W.w)*(1-W.z)*(1-W.y)*lerp(1,.35,W.x);", 1, G=p["grass"], W=p["w"]), out, "Wild")
        g.link(p["lawn"], out, "Lawn")
    return g.done()


def texture(path, again=False):
    """Import a picture once. Normal maps from Blender point the other way in green."""
    nm = os.path.splitext(os.path.basename(path))[0].replace(".", "_").replace("-", "_")
    ref = f"{TEX}/{nm}"
    if A.does_asset_exist(ref) and not again:
        return ref
    t = unreal.AssetImportTask()
    for k, v in dict(filename=path, destination_path=TEX, destination_name=nm, automated=True, replace_existing=True, save=False).items():
        t.set_editor_property(k, v)
    TOOLS.import_asset_tasks([t])
    tx = A.load_asset(ref)
    if not tx:
        raise RuntimeError("no texture " + path)
    low = nm.lower()
    if "_nor" in low or nm == "ripples":
        tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("flip_green_channel", nm != "ripples")
    elif nm in ("mask", "grass", "noise") or "_rough" in low or "_arm" in low:
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7 if nm in ("mask", "grass", "noise") else unreal.TextureCompressionSettings.TC_MASKS)
    if nm.startswith("card_"):
        tx.set_editor_property("do_scale_mips_for_alpha_coverage", True)       # leaves stay full in the distance
        tx.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0, 0, 0, .35))
    tx.set_editor_property("max_texture_size", 2048 if nm in ("mask", "grass") else 1024)
    A.save_loaded_asset(tx)
    return ref


def instance(name, parent, scalars=(), vectors=(), textures=()):
    nm = "MI_" + "".join(c if c.isalnum() else "_" for c in name)
    path = f"{MAT}/Instances/{nm}"
    mi = A.load_asset(path) if A.does_asset_exist(path) else TOOLS.create_asset(nm, MAT + "/Instances", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    E.set_material_instance_parent(mi, parent)
    for k, v in dict(scalars).items():
        E.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in dict(vectors).items():
        E.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*[max(0.0, float(x)) for x in v[:3]], 1))
    for k, v in dict(textures).items():
        E.set_material_instance_texture_parameter_value(mi, k, A.load_asset(texture(v)))
    A.save_loaded_asset(mi, False)                                     # a changed parent alone does not count as a change
    return mi


# what the hand-made Blender materials become
CUSTOM = {
    "H_glass": ("window", dict(Lit=0)), "H_lit": ("window", dict(Lit=1)), "H_shop": ("window", dict(Lit=.8, Shop=1)), "water": ("water", dict(Chop=.30)), "river_water": ("water", dict(Chop=.8, Foam=.75)),
    "road_highway": ("road", dict(Width=13, Style=2, Edge=1)), "road_street": ("road", dict(Width=10, Style=1)), "road_lane": ("road", dict(Width=7.5)),
}


def instances(recipes, made, asphalt):
    out = {}
    for name, r in recipes.items():
        k = r["kind"]
        if name == "ground":                                           # slides and cut banks at the edge of the map: first, because their recipe says "flat"
            out[name] = instance(name, made["far"])
        elif name.startswith(("V_paint", "car_", "car2_")) and k == "flat":
            out[name] = instance(name, made["carpaint"], dict(Metal=.30 if max(r["colour"]) < .55 else .05), dict(Colour=r["colour"]))
        elif k == "detail":
            out[name] = instance(name, made["detail"])
        elif k == "flat":
            glow = r["emit"]
            out[name] = instance(name, made["flat"], dict(Rough=r["rough"], Metal=r["metal"], GlowPower=glow, Wear=.12, Indoor=float(name.startswith("in_") and not glow)), dict(Colour=r["colour"], Glow=r["colour"] if glow else (0, 0, 0)))
        elif k == "surface":
            tx = dict(Base=r["diff"])
            if r.get("nor"):
                tx["Normal"] = r["nor"]
            if r.get("rough") and "flat_rough" not in r:
                tx["Rough"] = r["rough"]
            out[name] = instance(name, made["surface"], dict(Tiling=r["scale"], NormalStrength=r["normal"], Metal=r["metal"], RoughMul=r.get("flat_rough", r.get("rough_mul", 1)), Indoor=float(name.startswith("in_"))), dict(Tint=r["tint"]), tx)
        elif k == "scan":
            tx = {a: r[b] for a, b in (("Base", "diff"), ("Normal", "nor"), ("Rough", "rough")) if r.get(b)}
            out[name] = instance(name, made["scan"], dict(IsARM=float(r["arm"])), {}, tx)
        elif k == "cards":
            out[name] = instance(name, made["cards"], dict(Hue=r["hue"], Val=r["val"], Through=r["through"]), dict(Tint=r["tint"]), dict(Base=r["diff"]))
        elif k == "foliage":
            still = "hedge" in name
            out[name] = instance(name, made["foliage"], dict(Hue=r["hue"], Val=r["val"], Through=r["through"], Sway=0 if still else 60, Flutter=0 if still else 1.6), dict(Dark=r["dark"], Light=r["light"]))
        elif k == "paint":
            out[name] = instance(name, made["paint"], dict(Indoor=float(name == "flat_in")))
        elif k == "glass":
            out[name] = instance(name, made["glass"], dict(Opacity=.10 if name == "clear_glass" else .34))
        elif name in CUSTOM:
            kind, sc = CUSTOM[name]
            ex = dict(vectors=dict(Tint=asphalt["tint"]), textures=dict(Base=asphalt["diff"], Normal=asphalt["nor"])) if kind == "road" else {}
            out[name] = instance(name, made[kind], sc, **ex)
        else:
            unreal.log_warning("no recipe for " + name)
            out[name] = instance(name, made["flat"])
    return out
