"""Apply after build_motion.py. Keep the original gait numbers used by gameplay."""
import unreal as u
a=u.EditorAssetLibrary
B=u.BlueprintToolset
D=u.get_default_object(u.BlueprintDslToolset)
W=a.load_asset('/Game/Pinehollow/Logic/BP_Will')
path=W.get_path_name()
def read(name):
    return D.call_method('Read',(path,name,False)).get_editor_property('dsl')
def write(name,s):
    if s==read(name): return
    import re
    s=re.sub(r' :!type "[^"]+"','',s)
    r=D.call_method('Write',(path,s,name))
    assert r.get_editor_property('revision'),str(r)[:600]
    B.compile_blueprint(W)
    assert W.get_editor_property('status')==u.BlueprintStatus.BS_UP_TO_DATE,name
    u.log('MO '+name)
def montage(index,loops=1,blend=.1):
    return f'(`AnimInstance.PlaySlotAnimationAsDynamicMontage` _returnvalue (`|GetArrayItem` (`self.Clips`) {index}) "DefaultSlot" {blend} 0.14 1.0 {loops} -1.0 0.0)'
s=read('Animate')
if '(`self.Clips`) 12)' not in s:
    start=s.index('  (if (!= _returnvalue_3')
    end=s.index('  (`AnimInstance.Montage_SetPlayRate`',start)
    s=s[:start]+f"""  (if (!= _returnvalue_3 (`self.Gait`))
    (if (== _returnvalue_3 6)
      {montage(6)}
      (elif (> _returnvalue_3 6)
        {montage('_returnvalue_3',100000,.18)}
        (elif (and (== (`self.Gait`) 6) (and (< _speed 120.0) (not (`self.Limp`))))
          {montage(12)}
          (else
            (`AnimInstance.Montage_Stop` _returnvalue 0.14 null)))))
    (set `self.Gait` _returnvalue_3)
    (elif (and (== _returnvalue_3 6) (and (>= (`self.Air`) 0.62) (< (- (`self.Air`) Dt) 0.62)))
      {montage(11,100000,.14)}))
"""+s[end:]
    write('Animate',s)
s=read('Sling')
if 'K2_DetachFromComponent' not in s:
    s=s[:s.index('\n')]+"""
  (`SceneComponent.K2_DetachFromComponent` (`self.Gun`) "KeepWorld" "KeepWorld" "KeepWorld" false)
  (bind attached (`SceneComponent.K2_AttachToComponent` (`self.Gun`) (`self.Mesh`) (select `bool` (`self.Aiming`) :`false` "Bip01-Spine2" :`true` "Bip01-R-Hand" :!type "Name") "SnapToTarget" "SnapToTarget" "KeepRelative" false))
  (`SceneComponent.SetVisibility` (`self.Gun`) attached false)
  (if (`self.Aiming`)
"""+'    '+ '\n'.join(line for line in s.splitlines() if 'K2_SetRelativeLocationAndRotation' in line or '(else' in line or 'bUseControllerRotationYaw' in line or 'bOrientRotationToMovement' in line)
    write('Sling',s)
def variable(key,kind):
    try:
        u.get_default_object(W.generated_class()).get_editor_property(key)
    except Exception:
        B.add_variable(W,key,kind)
        B.compile_blueprint(W)
    if key in ('HasRifle','BufferedUntil'):
        u.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(W,key,True)
        B.compile_blueprint(W)
variable('HasRifle','bool')
variable('BufferedUntil','float')
s=read('Sling')
if 'self.HasRifle' not in s:
    write('Sling',s.replace('(`self.Gun`) _returnvalue false)','(`self.Gun`) (and _returnvalue (`self.HasRifle`)) false)'))
s=read('Keys')
if 'self.HasRifle' not in s:
    marker='(not (`NavMovementInterface.IsFalling` _charactermovement))'
    assert marker in s
    write('Keys',s.replace(marker,'(and (`self.HasRifle`) '+marker+')'))
s=read('Fire')
if 'self.HasRifle' not in s:
    write('Fire',s.replace('(fn `Fire`','(fn `Fire`\n  (if (and (`self.HasRifle`) (`self.Aiming`))').rstrip()+')')
variable('StrikeAt','float')
variable('Combo','int')
s=read('Keys')
if 'HitActor' not in s and '_hitactor' not in s:
    if 'self.StrikeAt' in s:
        lo=s.index('  (if (and (not (`self.Swimming`))')
        s=s[:lo]+s[s.index('  (set `SpringArmComponent.TargetArmLength`',lo):]
    marker='  (set `SpringArmComponent.TargetArmLength`'
    assert marker in s
    melee="""  (bind now (`KismetSystemLibrary.GetGameTimeInSeconds`))
  (if (and (not (`self.Swimming`)) (and (not (`self.Aiming`)) (and (not (`self.bIsCrouched`)) (not (`NavMovementInterface.IsFalling` _charactermovement)))))
    (if (or (`PlayerController.WasInputKeyJustPressed` _returnvalue (struct :`KeyName` LeftMouseButton)) (`PlayerController.WasInputKeyJustPressed` _returnvalue (struct :`KeyName` Gamepad_RightTrigger)))
      (set `self.BufferedUntil` (+ now 0.2)))
    (if (and (> now (`self.Next`)) (> (`self.BufferedUntil`) now))
      (set `self.BufferedUntil` 0.0)
      (set `self.Combo` (select `bool` (or (> now (+ (`self.Next`) 0.8)) (>= (`self.Combo`) 2)) :`true` 0 :`false` (+ (`self.Combo`) 1)))
      (set `self.Next` (+ now (select `bool` (== (`self.Combo`) 2) :`true` 1.35 :`false` 0.76)))
      (set `self.StrikeAt` (+ now (select `bool` (== (`self.Combo`) 2) :`true` 0.64 :`false` 0.45)))
      (`AnimInstance.PlaySlotAnimationAsDynamicMontage` (`SkeletalMeshComponent.GetAnimInstance` (`self.Mesh`)) (`|GetArrayItem` (`self.Clips`) (+ 13 (`self.Combo`))) "DefaultSlot" 0.09 0.15 1.0 1 -1.0 0.0))
    (if (< now (`self.Next`))
      (set `CharacterMovementComponent.MaxWalkSpeed` _charactermovement 55.0))
    (if (and (> (`self.StrikeAt`) 0.0) (>= now (`self.StrikeAt`)))
      (bind origin (`self.K2_GetActorLocation` self))
      (bind forward (`KismetMathLibrary.GetForwardVector` (`self.K2_GetActorRotation` self)))
      (set `self.StrikeAt` -1.0)
      (for i (range (`/Game/Pinehollow/Logic/BP_People.Made` (`self.People`)))
        (bind target (`|GetArrayItem` (`/Game/Pinehollow/Logic/BP_People.Pool` (`self.People`)) i))
        (bind center (+ (`Actor.K2_GetActorLocation` target) (`KismetMathLibrary.MakeVector` 0.0 0.0 90.0)))
        (bind along (`KismetMathLibrary.Dot_VectorVector` (- center origin) forward))
        (if (and (< (`self.StrikeAt`) 0.0) (and (>= (`/Game/Pinehollow/Logic/BP_Person.Who` target) 0) (!= (`/Game/Pinehollow/Logic/BP_Person.Mode` target) 3)))
          (if (and (and (> along 0.0) (< along 135.0)) (< (`KismetMathLibrary.Vector_Distance` center (+ origin (* forward along))) 46.0))
            (bind (hit blocked) (`KismetSystemLibrary.LineTraceSingle` origin center))
            (bind (blocking overlap t dist point impact normal norm mat victim) (`GameplayStatics.BreakHitResult` hit))
            (if (or (not blocked) (== victim target))
            (set `self.StrikeAt` 0.0)
            (`/Game/Pinehollow/Logic/BP_Person.Knock` target (+ (* forward 255.0) (`KismetMathLibrary.MakeVector` 0.0 0.0 60.0)) false)
            (`/Game/Pinehollow/Logic/BP_People.Alarm` (`self.People`) origin 1.2 1200.0)))))
      (set `self.StrikeAt` 0.0))
    (else (set `self.StrikeAt` 0.0) (set `self.BufferedUntil` 0.0)))
"""
    import re
    controller=re.search(r'\(bind (\w+) \(`GameplayStatics.GetPlayerController`',s)[1]
    melee=melee.replace(' _returnvalue ', ' '+controller+' ')
    write('Keys',s.replace(marker,melee+marker))
s=read('Animate')
if '(`self.Gait`) 5)' not in s:
    stop='(`AnimInstance.Montage_Stop` _returnvalue 0.14 null)'
    assert stop in s
    write('Animate',s.replace(stop,'(if (or (> (`self.Gait`) 5) (>= _returnvalue_3 4)) '+stop+')'))
d=u.get_default_object(W.generated_class())
d.modify()
def clip(name):
    anim=a.load_asset('/Game/Pinehollow/Motion/PH_'+name)
    assert anim and anim.get_play_length()>0,name
    return anim
clips=list(d.get_editor_property('Clips'))[:11]
clips[6]=clip('MM_Jump')
clips.extend([clip('MM_Fall_Loop'),clip('MM_Land')])
clips.extend(clip('MM_Attack_0'+str(i)) for i in range(1,4))
d.set_editor_property('Clips',clips)
d.set_editor_property('Natural',list(d.get_editor_property('Natural'))[:11]+[0.]*5)
assert a.save_loaded_asset(W,False)
u.log('MO saved player')
H=a.load_asset('/Game/Pinehollow/Logic/BP_Text')
path=H.get_path_name()
W=H
s=read('Play')
if 'right mouse  rifle' in s:
    write('Play',s.replace('W A S D  walk    Shift  run    C  crouch    Space  jump    right mouse  rifle','WASD  jog    Alt  walk    Shift  sprint    C  crouch    Space  jump    LMB  strike'))
h=u.get_default_object(H.generated_class())
rows=list(h.get_editor_property('Body'))
assert len(rows)>=36
rows[15:21]=['Strike','left mouse button','RT','Combo','time repeated strikes','repeat RT']
h.modify()
h.set_editor_property('Body',rows)
assert a.save_loaded_asset(H,False)
u.log('MO HUD')
