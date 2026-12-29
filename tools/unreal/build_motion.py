"""Run on the UE 5.9 project after retarget_gasp.py with Epic's sample assets installed.
Each state gets its own search so a looping pose from another schema cannot win.
"""
import unreal as u
a=u.EditorAssetLibrary
src=u.load_asset('/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin')
dst=u.load_asset('/Game/Pinehollow/People/SK_Delivery_Male_01')
def log(s): u.log('MO '+str(s))
folder='/Game/Pinehollow/Motion'
D=u.get_default_object(u.AnimBlueprintDslToolset)
B=u.BlueprintToolset
def create(name,mesh):
    f=u.AnimBlueprintFactory()
    f.set_editor_property('target_skeleton',mesh.get_editor_property('skeleton'))
    f.set_editor_property('parent_class',u.AnimInstance.static_class())
    return a.load_asset(folder+'/'+name) if a.does_asset_exist(folder+'/'+name) else u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.AnimBlueprint,f)
bp=create('ABP_PH_Locomotion',src)
def write(bp,s):
    result=D.call_method('Write',(bp.get_path_name(),s,''))
    assert result.get_editor_property('dsl'),result
    B.compile_blueprint(bp)
    assert bp.get_editor_property('status')==u.BlueprintStatus.BS_UP_TO_DATE
    assert a.save_loaded_asset(bp,False)
BD=u.get_default_object(u.BlueprintDslToolset)
path=bp.get_path_name()
def event(s):
    result=BD.call_method('Write',(path,s,'EventGraph'))
    assert result.get_editor_property('dsl')
    B.compile_blueprint(bp)
    assert bp.get_editor_property('status')==u.BlueprintStatus.BS_UP_TO_DATE
    assert a.save_loaded_asset(bp,False)
sets={'Idles':'Stand_Idles','LowIdle':'Crouch_Idles'}
for gait,prefix in [('Walk','Stand_Walk_F'),('Run','Stand_Run_F'),('Sprint','Stand_Sprint'),('Low','Crouch_Walk')]:
    for phase in ('Loops','Starts','Stops','Pivots'):
        base=prefix.removesuffix('_F') if phase=='Stops' else prefix
        sets[gait+phase]=base+'_'+phase
def ensure(key,t):
    try:
        u.get_default_object(bp.generated_class()).get_editor_property(key)
    except Exception:
        B.add_variable(bp,key,t)
ensure('MotionIndex','int')
ensure('PreviousVelocity','vector')
ensure('PivotTime','float')
for key in ('PrevSpeed','PhaseTime','TravelSpeed','StillTime'):
    ensure(key,'float')
B.compile_blueprint(bp)
nodes=[]
pins=[]
for key,suffix in sets.items():
    if key=='SprintPivots': suffix='Stand_Run_F_Pivots'
    path_db=folder+'/PSD_PH_'+suffix
    source='/Game/Characters/UEFN_Mannequin/Animations/MotionMatchingData/Databases/Relaxed/PSD_Relaxed_'+suffix
    db=a.load_asset(path_db) if a.does_asset_exist(path_db) else a.duplicate_asset(a.load_asset(source).get_path_name(),path_db)
    if db.get_editor_property('normalization_set'): db.set_editor_property('normalization_set',None)
    assert db.get_num_animation_assets()>0
    if not a.save_loaded_asset(db,True): assert a.does_asset_exist(path_db)

    i=len(nodes)
    # Give a matched stride time to play before searching again. Transitions
    # have independent nodes and still react on the next animation update.
    interval=0.58 if key.endswith('Loops') else 0.24
    nodes.append(f'  (bind M{i} (`MotionMatching` :`Database` "{db.get_path_name()}" :`SearchThrottleTime` {interval} :`BlendTime` 0.12 :`PlayRate` (struct :`Min` 0.85 :`Max` 1.15)))')
    pins.append(f':`BlendPose_{i}` M{i}')
write(bp,"""(animgraph `AnimGraph`
"""+'\n'.join(nodes)+"""
  (bind Match (`BlendListByInt` :`ActiveChildIndex` (`PropertyAccess|MotionIndex`) """+' '.join(pins)+"""))
  (bind History (`PoseSearchHistoryCollector` :`CollectedCurves` [Phase] :`CollectedBones` [(struct :`BoneName` foot_r) (struct :`BoneName` foot_l) (struct :`BoneName` thigh_r) (struct :`BoneName` thigh_l) (struct :`BoneName` spine_05) (struct :`BoneName` pelvis)] :`SamplingInterval` 0.0 :`bGenerateTrajectory` true :`Source` Match))
  (bind Root_0 (`Root` :`Result` History)))""")
target=create('ABP_PH_Retarget',dst)
write(target,"""(animgraph `AnimGraph`
  (bind Transfer (`RetargetPoseFromMesh` :`IKRetargeterAsset` "/Game/Pinehollow/Motion/RTG_Delivery.RTG_Delivery"))
  (bind Slot_0 (`Slot` :`Source` Transfer))
  (bind Root_0 (`Root` :`Result` Slot_0)))""")
def choose(condition,yes,no):
    return f'(select `bool` {condition} :`false` {no} :`true` {yes})'
def group(phase):
    walk,run,sprint,low=[str(list(sets).index(name+phase)) for name in ('Walk','Run','Sprint','Low')]
    return choose('low',low,choose('(< pace 250.0)',walk,choose('(< pace 470.0)',run,sprint)))
moving=choose('(> (`self.PivotTime`) 0.0)',group('Pivots'),choose('(< elapsed 0.25)',group('Starts'),group('Loops')))
idle=choose('low','1','0')
rest=choose('(and (> pace 15.0) (< elapsed 0.31))',group('Stops'),idle)
# Preserve horizontal heading through the brief standstill in a reversal.
# Vertical movement must never turn a jump apex into a pivot.
event(f"""(event `self.BlueprintUpdateAnimation`
  (params (DeltaTimeX :type "Float (single-precision)"))
  (bind pawn (`self.TryGetPawnOwner` self))
  (if (`KismetSystemLibrary.IsValid` pawn)
    (bind owner (cast `Character` pawn))
    (bind speed (`KismetMathLibrary.VSizeXY` (`Actor.GetVelocity` pawn)))
    (bind low (`Character.bIsCrouched` owner))
    (bind velocity (`KismetMathLibrary.Vector_Normal2D` (`Actor.GetVelocity` pawn)))
    (set `self.StillTime` (select `bool` (> speed 60.0) :`false` (+ (`self.StillTime`) DeltaTimeX) :`true` 0.0))
    (bind dot (`KismetMathLibrary.Dot_VectorVector` velocity (`self.PreviousVelocity`)))
    (set `self.PivotTime` (select `bool` (and (> speed 60.0) (< dot -0.5)) :`false` (- (`self.PivotTime`) DeltaTimeX) :`true` 0.24))
    (if (> speed 60.0)
      (set `self.PreviousVelocity` velocity)
      (elif (> (`self.StillTime`) 0.18)
        (set `self.PreviousVelocity` (`KismetMathLibrary.MakeVector` 0.0 0.0 0.0))))
    (bind travelling (> speed 15.0))
    (set `self.PhaseTime` (select `bool` (!= travelling (> (`self.PrevSpeed`) 15.0)) :`false` (+ (`self.PhaseTime`) DeltaTimeX) :`true` 0.0))
    (bind elapsed (`self.PhaseTime`))
    (if (and (> speed 60.0) (and (>= speed (`self.PrevSpeed`)) (<= (`self.PivotTime`) 0.0)))
      (set `self.TravelSpeed` speed))
    (bind pace (`self.TravelSpeed`))
    (set `self.MotionIndex` {choose('travelling',moving,rest)})
    (set `self.PrevSpeed` speed)))""")
SUB=u.get_engine_subsystem(u.SubobjectDataSubsystem)
SL=u.SubobjectDataBlueprintFunctionLibrary
W=a.load_asset('/Game/Pinehollow/Logic/BP_Will')
def parts():
    out={}
    for h in SUB.k2_gather_subobject_data_for_blueprint(W):
        d=SUB.k2_find_subobject_data_from_handle(h)
        out[str(SL.get_variable_name(d))]=SL.get_object_for_blueprint(d,W)
    return out
if 'MotionSource' not in parts():
    root=SUB.k2_gather_subobject_data_for_blueprint(W)[0]
    h,reason=SUB.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root,new_class=u.SkeletalMeshComponent,blueprint_context=W))
    assert SUB.rename_subobject(h,'MotionSource'),reason
    B.compile_blueprint(W)
m=parts()['MotionSource']
for k,v in dict(skeletal_mesh_asset=src,anim_class=bp.generated_class(),animation_mode=u.AnimationMode.ANIMATION_BLUEPRINT,relative_location=u.Vector(0,0,0),relative_rotation=u.Rotator(roll=0,pitch=0,yaw=-90),hidden_in_game=True,cast_shadow=False,visibility_based_anim_tick_option=u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES).items():
    m.set_editor_property(k,v)
m.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
B.compile_blueprint(W)
def edit(scope,old,new):
    path=W.get_path_name()
    s=BD.call_method('Read',(path,scope,False)).get_editor_property('dsl')
    if ('AnimInstance.Montage_Stop' if scope=='Animate' else 'self.MotionSource') in s: return
    assert old in s,(scope,s[:260])
    result=BD.call_method('Write',(path,s.replace(old,new,1),scope))
    assert result.get_editor_property('revision'),str(result)[:900]
    log(scope)
attach='(`SceneComponent.K2_AttachToComponent` (`self.Mesh`) (`self.MotionSource`) "None" "KeepWorld" "KeepWorld" "KeepWorld" false)'
start='(set `self.Gait` -1)'
edit('EventGraph/self.ReceiveBeginPlay',start,start+'\n  '+attach)
reset='(`self.K2_SetActorLocation` self (`self.Bed`) false true)'
edit('Recover',reset,attach+'\n  '+reset)
play='(`AnimInstance.PlaySlotAnimationAsDynamicMontage` _returnvalue (`|GetArrayItem` (`self.Clips`) (`self.Gait`)) "DefaultSlot" 0.22 0.22 1.0 100000 -1.0 0.0)'
edit('Animate',play,'(if (> (`self.Gait`) 5) '+play+' (else (`AnimInstance.Montage_Stop` _returnvalue 0.16 null)))')
B.compile_blueprint(W)
assert W.get_editor_property('status')==u.BlueprintStatus.BS_UP_TO_DATE
body=u.get_default_object(W.generated_class()).mesh
body.modify()
body.set_editor_property('anim_class',target.generated_class())
assert a.save_loaded_asset(W,False)
log(body.get_editor_property('anim_class'))
reg=u.AssetRegistryHelpers.get_asset_registry()
reg.wait_for_completion()
opts=u.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True)
pending={folder+'/ABP_PH_Locomotion',folder+'/ABP_PH_Retarget'}
pending.update(str(p).split(".")[0] for p in a.list_assets(folder) if "/PSD_PH_" in str(p))
seen=set()
while pending:
    name=pending.pop()
    seen.add(name)
    for ref in reg.get_dependencies(name,opts) or []:
        r=str(ref)
        if r.startswith('/Game/') and r not in seen:
            pending.add(r)
from pathlib import Path
Path(u.Paths.project_saved_dir()+'motiondeps.txt').write_text('\n'.join(sorted(seen)))
log(len(seen))
