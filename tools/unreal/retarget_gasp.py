# Run in the staging project with Game Animation Sample and Pinehollow content.
import unreal as u
a=u.EditorAssetLibrary
src=u.load_asset('/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin')
dst=u.load_asset('/Game/Pinehollow/People/SK_Delivery_Male_01')
rig=u.load_asset('/Game/Characters/UEFN_Mannequin/Rigs/IK_UEFN_Mannequin')
C=u.IKRigController
R=u.IKRetargeterController
def log(s): u.log('MO '+str(s))
tools=u.AssetToolsHelpers.get_asset_tools()
folder='/Game/Pinehollow/Motion'
def make(name,cls,factory):
    path=folder+'/'+name
    return a.load_asset(path) if a.does_asset_exist(path) else tools.create_asset(name,folder,cls,factory())
sc=C.get_controller(rig)
target=make('IK_Delivery',u.IKRigDefinition,u.IKRigDefinitionFactory)
tc=C.get_controller(target)
assert tc.set_skeletal_mesh(dst)
tc.set_retarget_root('Bip01-Pelvis')
def chain(name,start,end=None):
    if name not in [str(c.chain_name) for c in tc.get_retarget_chains()]:
        assert str(tc.add_retarget_chain(name,start,end or start,'None'))==name,name
chain('Root','Bip01')
chain('Spine','Bip01-Spine','Bip01-Spine2')
chain('Neck','Bip01-Neck')
chain('Head','Bip01-Head')
for side in ('Left','Right'):
    b='Bip01-'+side[0]+'-'
    chain(side+'Leg',b+'Thigh',b+'Foot')
    chain(side+'Toe',b+'Toe0')
    chain(side+'Clavicle',b+'Clavicle')
    chain(side+'Arm',b+'UpperArm',b+'Hand')
    for i,digit in enumerate(('Thumb','Index','Middle','Ring','Pinky')):
        chain(side+digit,b+'Finger'+str(i),b+'Finger'+str(i)+'2')
assert len(tc.get_retarget_chains())==22
a.save_loaded_asset(target,False)
rt=make('RTG_Delivery',u.IKRetargeter,u.IKRetargetFactory)
rc=R.get_controller(rt)
S=u.RetargetSourceOrTarget
for side,ik,mesh in ((S.SOURCE,rig,src),(S.TARGET,target,dst)):
    rc.set_ik_rig(side,ik)
    rc.set_preview_mesh(side,mesh)
if not rc.get_num_retarget_ops(): rc.add_default_ops()
rc.auto_map_chains(u.AutoMapChainType.EXACT,True)
rc.auto_align_all_bones(S.TARGET)
log(rc.get_num_retarget_ops())
a.save_loaded_asset(rt,False)
clips=['Idle/M_Relaxed_Stand_Idle_Loop','Walk/M_Relaxed_Walk_Loop_F','Run/M_Relaxed_Run_Loop_F','Sprint/M_Relaxed_Sprint_Loop_F','Idle/M_Neutral_Crouch_Idle_Loop','Crouch/M_Relaxed_Crouch_Loop_F']
def bake(src,base,clips):
    assets=[a.find_asset_data(base+n) for n in clips]
    assert all(x.is_valid() for x in assets),clips
    out=u.IKRetargetBatchOperation.duplicate_and_retarget(assets,src,dst,rt,prefix='PH_',target_path=folder,include_referenced_assets=False,overwrite_existing_files=True)
    log(len(out))
    for data in out:
        anim=data.get_asset()
        log(anim.get_path_name())
        assert anim.get_editor_property('skeleton')==dst.get_editor_property('skeleton')
        anim.set_editor_property('enable_root_motion',False)
        anim.set_editor_property('force_root_lock',False)
        L=getattr(u,'AnimationLibrary',None) or u.AnimationBlueprintLibrary
        L.remove_all_animation_notify_tracks(anim)
        ref=a.load_asset('/Game/Pinehollow/People/A_m_run_fast_01')
        L.set_curve_compression_settings(anim,L.get_curve_compression_settings(ref))
        # Bip01 carries hip height. Strip only planar displacement, retaining weight shifts.
        seq=anim
        duration=seq.get_play_length()
        def root(t): return L.get_bone_pose_for_time(seq,'Bip01',t,False).translation
        ctrl=seq.get_editor_property('controller')
        frames=L.get_num_frames(seq)
        poses=[L.get_bone_pose_for_time(seq,'Bip01',duration*i/frames,False) for i in range(frames+1)]
        travel=poses[-1].translation-poses[0].translation
        travel.z=0.
        keys=[p.translation-travel*(i/frames) for i,p in enumerate(poses)]
        assert ctrl.set_bone_track_keys('Bip01',keys,[p.rotation for p in poses],[p.scale3d for p in poses],False)
        assert a.save_loaded_asset(seq,False)
        delta=root(duration)-root(0)
        assert abs(delta.x)+abs(delta.y)<1.
        log((seq.get_name(),travel.length()/duration))
    assert len(out)==len(clips)

bake(src,'/Game/Characters/UEFN_Mannequin/Animations/',clips)
bake(a.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple'),'/Game/Characters/Mannequins/Anims/',[
    'Rifle/MF_Rifle_Idle_ADS','Rifle/Walk/MF_Rifle_Walk_Fwd',
    'Unarmed/Jump/MM_Jump','Unarmed/Jump/MM_Land','Unarmed/Jump/MM_Fall_Loop',
    'Unarmed/Attack/MM_Attack_01','Unarmed/Attack/MM_Attack_02','Unarmed/Attack/MM_Attack_03'])
