# Runs inside the real game (-game): visits each view, waits, takes the frame time, saves a picture, quits.
import json, os, time, unreal
V=json.loads(open(os.environ["TOUR"]).read()); OUT=os.environ["SHOT_OUT"]; WARM=float(os.environ.get("WARM","3")); CMDS=os.environ.get("CMDS","")
def p(*a): unreal.log("PROBE "+" ".join(map(str,a)))
S={"i":-1,"t":0,"n":0,"cam":None,"start":time.time(),"phase":"boot","sum":0,"last":0,"ts":[]}
G=unreal.GameplayStatics; L=unreal.SystemLibrary
def world(): return unreal.find_object(None,"/Game/Pinehollow/Maps/Pinehollow.Pinehollow")
def step(dt):
    try: go(dt)
    except Exception as e:
        p("ERR",repr(e)[:300]); unreal.unregister_slate_post_tick_callback(H); L.execute_console_command(world(),"quit")
def go(dt):
    now=time.time(); w=world(); S["prev"],S["cur"]=S.get("cur",now),now
    if S["phase"]=="boot":
        if not w or not G.get_player_controller(w,0): return
        if not S["cam"]:
            if not S["sum"]: S["sum"]=1; L.execute_console_command(w,"EnableCheats"); L.execute_console_command(w,"Summon /Script/Engine.CameraActor")
            S["cam"]=next((c for c in G.get_all_actors_of_class(w,unreal.CameraActor) if not c.actor_has_tag("MenuCam")),None)
            if not S["cam"]:
                if now-S["start"]>60: raise RuntimeError("no camera")
                return
        S["cam"].root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        S["cam"].camera_component.set_editor_property("constrain_aspect_ratio",False)
        for c in CMDS.split(";"):
            if c.strip(): L.execute_console_command(w,c.strip())
        p("in game after %.0fs"%(now-S["start"])); S["phase"]="next"; return
    if S["phase"]=="next":
        S["i"]+=1
        if S["i"]>=len(V): p("TOUR DONE"); unreal.unregister_slate_post_tick_callback(H); L.execute_console_command(w,"quit"); return
        n,x,y,h,yaw,pitch,fov=V[S["i"]][:7]
        PC=G.get_player_controller(w,0)
        for c in V[S["i"]][8:]: exec(c,dict(unreal=unreal,PC=PC,w=w,p=p,G=G,L=L,S=S))
        for c in (V[S["i"]][7:] or [""])[0].split(";"):
            if c.strip(): L.execute_console_command(w,c.strip())
        if x=="menu": S["t"]=now; S["ts"]=[]; S["phase"]="warm"; return      # leave the view to the game itself
        if x is None:
            PC.set_view_target_with_blend(PC.get_controlled_pawn(),0); S["t"]=now; S["ts"]=[]; S["phase"]="warm"; return
        PC.set_view_target_with_blend(S["cam"],0)
        X,Y=x*100,-y*100
        r=L.line_trace_single(w,unreal.Vector(X,Y,60000),unreal.Vector(X,Y,-9000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True)
        if isinstance(h,str): z=S["gz"]+float(h)*100          # text height: above the ground of the last outdoor view, for rooms
        else: S["gz"]=r.to_tuple()[4].z if r else 0; z=S["gz"]+h*100
        S["cam"].set_actor_location_and_rotation(unreal.Vector(X,Y,z),unreal.Rotator(roll=0,pitch=pitch,yaw=-yaw),False,True); S["cam"].camera_component.set_field_of_view(fov)
        S["t"]=now; S["ts"]=[]; S["phase"]="warm"; return
    if S["phase"]=="warm":
        if now-S["t"]>(V[S["i"]][3] if V[S["i"]][1] in (None,"menu") else WARM): S["phase"]="time"; S["t"]=now
        return
    if S["phase"]=="time":
        S["ts"].append(now-S.get("prev",now-dt))
        if now-S["t"]>1.5:
            a=sorted(S["ts"]); p(V[S["i"]][0],"FPS %.0f"%(len(a)/sum(a)),"worst %.0f ms"%(a[-1]*1000))
            if os.environ.get("NOSHOT"): S["phase"]="next"; return
            L.execute_console_command(w,'Shot showui filename="%s/%s.png" -nosuffix'%(OUT,V[S["i"]][0])); S["t"]=now; S["phase"]="shot"
        return
    if S["phase"]=="shot" and now-S["t"]>1.2: S["phase"]="next"
H=unreal.register_slate_post_tick_callback(step)
