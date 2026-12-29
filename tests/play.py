"""Plays the real game by itself and says in the log what went right: PLAY OK / PLAY BAD / PLAY DONE.
Runs inside the game: ... Pinehollow -game "-ExecCmds=py <full path>/tests/play.py". -Play=name,name picks scenes: menu body swim people animals cars (all by default)."""
import math
import os
import re
import time

import unreal

G, L = unreal.GameplayStatics, unreal.SystemLibrary
LOGIC = "/Game/Pinehollow/Logic/"
LAKE, SHOT = -395.89, os.environ.get("SHOT_OUT")
V = unreal.Vector


def say(*a): unreal.log("PLAY " + " ".join(map(str, a)))
def world(): return unreal.find_object(None, "/Game/Pinehollow/Maps/Pinehollow.Pinehollow")
def pc(): return G.get_player_controller(world(), 0)
def get(o, n): return o.get_editor_property(n)
def put(o, **k): [o.set_editor_property(n, v, unreal.PropertyAccessChangeNotifyMode.NEVER) for n, v in k.items()]   # with a notice, Unreal resets the whole actor
def one(n): return G.get_actor_of_class(world(), unreal.load_class(None, f"{LOGIC}{n}.{n}_C"))
def check(ok, *what): say("OK" if ok else "BAD", *what)
def flat(a, b): return math.hypot(a.x - b.x, a.y - b.y)


def ground(x, y, top=60000):
    h = L.line_trace_single(world(), V(x, y, top), V(x, y, -9000), unreal.TraceTypeQuery.ECC_VISIBILITY, False, [will()], unreal.DrawDebugTrace.NONE, True)
    return h.to_tuple()[4].z if h else -9000


def will(): return get(pc(), "Will") or pc().get_controlled_pawn()
def put_will(x, y, z=None): will().set_actor_location(V(x * 100, -y * 100, ground(x * 100, -y * 100) + 100 if z is None else z), False, True)


def picture(name):
    if SHOT:
        L.execute_console_command(world(), f'Shot showui filename="{SHOT}/{name}.png" -nosuffix')


def look_at(o, up=90):
    a, b = G.get_player_camera_manager(world(), 0).get_camera_location(), o.get_actor_location()
    pc().set_control_rotation(unreal.MathLibrary.find_look_at_rotation(a, V(b.x, b.y, b.z + up)))


def steer(to=None, secs=1.0, stop=None):
    """walk for a while; `to` is a point or None for straight on"""
    end = time.time() + secs
    while time.time() < end and not (stop and stop()):
        w = will()
        d = (to - w.get_actor_location()) if to else w.get_actor_forward_vector()
        n = math.hypot(d.x, d.y) or 1
        w.add_movement_input(V(d.x / n, d.y / n, 0), 1.0, False)
        yield 0


def near(cm):
    """people with a body, nearest first"""
    a = will().get_actor_location()
    r = [p for p in get(one("BP_People"), "Pool") if get(p, "Who") >= 0]
    return [p for p in sorted(r, key=lambda p: flat(p.get_actor_location(), a)) if flat(p.get_actor_location(), a) < cm]


def menu():
    c = pc()
    yield 3
    check(get(c, "Page") == 1 and get(c, "Ready"), "menu is up, page", get(c, "Page"))
    a = get(c, "Cam").get_actor_location()
    yield 2
    check(flat(a, get(c, "Cam").get_actor_location()) > 5, "the camera behind the menu moves")
    picture("menu")
    yield 1
    # every entry of every page has to lead somewhere: press each one from a fresh page and compare
    for page, rows in ((1, (1, 2, 3, 4)), (2, (0, 1, 2, 3)), (3, (0, 1, 2, 3, 4)), (4, (3,)), (5, (0, 1, 2, 3, 4)), (6, (0,)), (7, (0,))):
        for r in rows:
            c.call_method("Turn", (1,))
            c.call_method("Turn", (page,))
            put(c, Sel=r)
            was = [get(c, n) for n in ("Page", "Diff", "Preset", "Cap", "Lens")]
            c.call_method("Choose")
            now = [get(c, n) for n in ("Page", "Diff", "Preset", "Cap", "Lens")]
            check(was != now, "page", page, "entry", r, was, "->", now)
    yield 0


def start():
    c = pc()
    while not get(c, "Ready"):
        yield 0.2
    if get(c, "Page"):
        one("BP_Clock").call_method("SkipTo", (1, 12.3))
        put(c, Fresh=True, Preset=0)
        c.call_method("Launch")
        yield 2
    check(get(c, "Page") == 0 and c.get_controlled_pawn() == will(), "the game has started")


def swim():
    w = will()
    for n, x, y in (("home", -2036, -2080), ("Main Street", -300, 318.6), ("forest", 900, -1400), ("field", -900, -1500), ("pier", -884, 681)):
        put_will(x, y)
        yield 0.8
        check(not get(w, "Swimming"), "does not swim on land at", n)
    put_will(-1400, 600, LAKE + 150)
    for _ in range(9):                                                 # he plunges in, then comes up again
        yield 0.5
        z = w.get_actor_location().z
        say("floats at", round(z - LAKE), "falls", round(w.get_velocity().z), "mode", w.character_movement.movement_mode)
    check(get(w, "Swimming") and abs(z - LAKE) < 95, "swims in the lake, body at", round(z - LAKE), "cm from the surface")
    check(get(w, "Gait") == 8, "treads water when still, gait", get(w, "Gait"))
    a = w.get_actor_location()
    yield from steer(None, 3)
    check(get(w, "Gait") == 7 and flat(a, w.get_actor_location()) > 180, "swims forward", round(flat(a, w.get_actor_location())), "cm, gait", get(w, "Gait"))
    picture("swim")
    yield 0.5
    put(w, Dive=-530.0)
    yield 3
    check(get(w, "Swimming") and get(w, "Under") and w.get_actor_location().z < LAKE - 450, "dives, eyes under water", get(w, "Under"), round(w.get_actor_location().z - LAKE))
    picture("under")
    yield 0.5
    put(w, Dive=0.0)
    r = next(r for r in range(60, 760, 4) if ground((-1400 + r) * 100, -60000) > LAKE + 25)      # the eastern shore
    b = next(b for b in range(0, 300) if ground((-1400 + r - b) * 100, -60000) < LAKE - 230)     # deep enough to swim
    put_will(-1400 + r - b, 600, LAKE - 60)
    yield 1
    wet = get(w, "Swimming")
    yield from steer(V((-1400 + r + 12) * 100, -60000, 0), 14 + b * .8, lambda: not get(w, "Swimming") and w.get_actor_location().z - 96 > LAKE)
    yield 0.6
    check(wet and not get(w, "Swimming") and w.get_actor_location().z - 96 > LAKE - 5, "walks out of the lake onto the shore: began wet", wet, "swims", get(w, "Swimming"), "feet at", round(w.get_actor_location().z - 96 - LAKE), "depth", round(get(w, "Level") - get(w, "Floor")), "gone", round(w.get_actor_location().x / 100 + 1400 - r), "of 12 m")


def body():
    w = will()
    put_will(-2036, -2080.5)
    yield 1.5
    check(get(w, "Gait") == 0, "stands, gait", get(w, "Gait"))
    w.jump()
    yield 0.35
    check(get(w, "Gait") == 6, "jumps, gait", get(w, "Gait"))
    yield 1.4
    w.crouch()
    yield 0.6
    check(get(w, "Gait") == 4, "crouches, gait", get(w, "Gait"))
    w.un_crouch()
    yield 0.5
    for speed, gait in ((165, 1), (380, 2), (570, 3)):
        put_will(-300, 318.6)
        put(w.character_movement, max_walk_speed=speed)
        put(w, Held=True)
        # Gait alone passed even when a continuing idle won the sprint search.
        feet = []
        for _ in range(10):
            yield from steer(V(3000000, -31860, 0), .16)
            feet.append(w.mesh.get_socket_location("Bip01-L-Foot").z - w.mesh.get_socket_location("Bip01-Pelvis").z)
        if gait >= 2:
            lift = max(feet[3:]) - min(feet[3:])
            check(lift > 8, "running foot travel relative to pelvis, cm", round(lift, 1))
        check(get(w, "Gait") == gait, "speed", speed, "gait", get(w, "Gait"), "runs at", round(get(w, "Speed")))
        if gait == 3:
            picture("sprint")
            yield from steer(V(3000000, -31860, 0), .3)
    put(w, Held=False)  # Return speed control to Keys before the fall and recovery.
    a = ground(-203600, 208050)
    w.set_actor_location(V(-203600, 208050, a + 1600), False, True)
    yield 2.2
    check(get(w, "Limp"), "a fall of 15 m leaves him limp, health", round(get(w, "Health")))
    picture("fall")
    yield 5
    check(not get(w, "Limp") and get(w, "Health") > 90, "and he comes round at home")
    check(w.character_movement.max_walk_speed == 330, "jog restored after recovery", w.character_movement.max_walk_speed)


def strikes():
    w = will()
    put_will(-300, 318.6)
    yield 1.8
    g = get(w, 'Gun')
    check(not get(w, 'HasRifle') and (not g.is_visible()), 'unarmed start', g.is_visible())
    picture('unarmed')
    w.call_method('Fire', ())
    check(get(w, 'Next') == 0, 'fire blocked', get(w, 'Next'))
    put(w, Held=True, HasRifle=True, Aiming=True)
    w.call_method('Sling', ())
    yield 0.6
    check(g.is_visible() and str(g.get_attach_socket_name()) == 'Bip01-R-Hand', 'unlock', g.get_attach_socket_name())
    put(w, HasRifle=False, Aiming=False)
    w.call_method('Sling', ())
    yield 0.7
    check(not g.is_visible(), 'unarmed again')
    # Keep the target still at the contact frame. Its collision surface is closer than its origin.
    p = next((x for x in near(25000) if get(x, 'Mode') != 3))
    put(w, BufferedUntil=G.get_time_seconds(world()) + 0.2)
    w.call_method('Keys', (0.016,))
    check(get(w, 'StrikeAt') > 0, 'windup', get(w, 'StrikeAt'), get(w, 'Combo'))
    yield 0.33
    picture('windup')
    yield 0.21
    a = w.get_actor_location()
    f = w.get_actor_forward_vector()
    p.set_actor_location(a + f * 105 - V(0, 0, 90), False, True)
    w.call_method('Keys', (0.016,))
    check(get(p, 'Mode') == 3 and (not get(p, 'Dead')), 'unarmed knockdown', get(p, 'Mode'), get(w, 'StrikeAt'))
    while G.get_time_seconds(world()) < get(w, 'Next') - 0.12:
        yield 0
    put(w, BufferedUntil=G.get_time_seconds(world()) + 0.2)
    put(w, Held=False)
    yield 0.29
    check(get(w, 'Combo') == 1, 'combo', get(w, 'Combo'))
    picture('knockdown')
    yield 0.6
    yield 1.2
    put_will(-300, 318.6)
    put(w, Held=True)
    yield 0.6
    anim = get(w, 'MotionSource').get_anim_instance()
    for speed, index in [(165, 5), (330, 9), (570, 13)]:
        put(w.character_movement, max_walk_speed=speed)
        yield from steer(V(999999, -31860, 0), 1.0)
        seen = set()
        for _ in range(25):
            w.add_movement_input(V(-1, 0, 0), 1.0, False)
            yield 0
            seen.add(get(anim, 'MotionIndex'))
        check(index in seen, 'reversal', speed, sorted(seen))
        check(not seen & {5, 9, 13} - {index}, 'no cross-gait pivot', speed, sorted(seen))
        yield 0.65
    put(w, Held=False)


def people():
    w = will()
    put(w, Held=True)
    put_will(-150, 318.6)
    yield 6
    P = near(9000)
    check(len(P) >= 6, "people on Main Street at noon:", len(P))
    calm = [p for p in P if get(p, "Mode") in (0, 5)]
    check(len(calm) >= len(P) - 1, "and they are calm on an ordinary day", len(calm), "of", len(P))
    p = calm[0]
    q = p.get_actor_location()
    w.set_actor_location(V(q.x + 600, q.y, q.z + 100), False, True)
    yield 0.5
    gun = get(w, "Gun")
    check(not get(w, "HasRifle") and not gun.is_visible(), "Phil starts unarmed")
    put(w, HasRifle=True, Aiming=True)
    w.call_method("Sling")
    check(gun.is_visible() and gun.get_attach_parent() == w.mesh and str(gun.get_attach_socket_name()) == "Bip01-R-Hand", "rifle follows the right hand")
    for _ in range(12):
        look_at(p)
        yield 0.2
    check(get(p, "Mode") in (1, 2), "somebody with a rifle pointed at them runs or cowers, mode", get(p, "Mode"), "fear", round(get(p, "Fear"), 2))
    picture("aim")
    yield 0.4
    a = p.get_actor_location()
    yield 2
    if get(p, "Mode") == 1:
        check(flat(a, p.get_actor_location()) > 250, "and really gets away:", round(flat(a, p.get_actor_location())), "cm in 2 s")
    # knocked over: limp on the ground, then up again
    o = next(x for x in near(9000) if x != p and get(x, "Mode") != 3)
    o.call_method("Knock", (V(500, 0, 90), False))
    yield 1.6
    b = o.skeletal_mesh_component
    low = b.get_socket_location("Bip01-Head").z - o.get_actor_location().z
    check(b.is_any_simulating_physics() and low < 90, "a push leaves them limp on the ground, head at", round(low), "cm")
    picture("limp")
    yield 8.5
    check(get(o, "Mode") != 3 and not b.is_any_simulating_physics(), "and they get up again, mode", get(o, "Mode"))
    v = next(x for x in near(9000) if x != p and x != o and get(x, "Mode") != 3)
    s = v.get_actor_location()
    a = V(s.x + 500, s.y, s.z + 120)
    one("BP_People").call_method("Shot", (a, V(-1, 0, 0), 5000.0))
    yield 1
    check(get(v, "Mode") == 3 and get(v, "Dead"), "a shot kills")
    put(w, HasRifle=False, Aiming=False)
    w.call_method("Sling")
    one("BP_Clock").call_method("SkipTo", (364, 12.5))
    yield 5
    sick = [x for x in near(9000) if get(x, "Turned")]
    check(not sick, "the day before: nobody has turned", len(sick))
    one("BP_Clock").call_method("SkipTo", (365, 12.5))                  # half the town by noon, all of it by five
    yield 9
    P = near(9000)
    sick = [x for x in P if get(x, "Turned")]
    check(len(sick) >= 1, "noon of Day 365: turned", len(sick), "of", len(P))
    picture("day365")
    yield 1
    one("BP_Clock").call_method("SkipTo", (1, 12.3))


def animals():
    w = will()
    put_will(-2036, -2080.5)
    yield 2
    A = get(one("BP_Animals"), "All")
    kinds = sorted({get(a, "Kind") for a in A})
    check(len(kinds) == 14, "kinds of animals in the world:", len(kinds), "animals:", len(A))
    safe = [a for a in A if get(a, "Safe")]
    check(len(safe) == 2, "protected dogs:", len(safe))
    shoot = lambda a: one("BP_Animals").call_method("Shot", (V(a.get_actor_location().x + 300, a.get_actor_location().y, a.get_actor_location().z + 33), V(-1, 0, 0), 600.0))
    for a in safe:
        shoot(a)
        a.call_method("Drop", (V(100, 0, 0),))
    yield 0.6
    check(all(get(a, "Mode") != 3 for a in safe), "Atlas and Scout cannot be hurt")
    put_will(-2016, -2080.5)
    yield 7
    d = min(flat(a.get_actor_location(), w.get_actor_location()) for a in safe)
    check(d < 700, "the dogs come along, nearest", round(d), "cm")
    picture("dogs")
    for k, n in ((5, "street dog"), (6, "street cat"), (0, "cow")):
        a = next(x for x in A if get(x, "Kind") == k and not get(x, "Safe"))
        s = a.get_actor_location()
        w.set_actor_location(V(s.x + 900, s.y, s.z + 150), False, True)
        yield 1.6
        a.call_method("Drop", (V(200, 0, 60),))
        yield 1.4
        check(get(a, "Mode") == 3 and a.skeletal_mesh_component.is_any_simulating_physics(), n, "can be killed and falls limp")
    a = next(x for x in A if get(x, "Kind") == 7)
    s = a.get_actor_location()
    put(w, Held=True)
    put(w.character_movement, max_walk_speed=570)
    w.set_actor_location(V(s.x + 2300, s.y, ground(s.x + 2300, s.y) + 100), False, True)
    yield 1.5
    s = a.get_actor_location()
    yield from steer(s, 2.5)
    check(flat(s, a.get_actor_location()) > 300, "a deer runs from Will:", round(flat(s, a.get_actor_location())), "cm")
    wolves = [a for a in A if get(a, "Kind") == 8 or get(a, "Kind") == 9]
    towny = [a for a in wolves if abs(a.get_actor_location().y) < 100000 and abs(a.get_actor_location().x) < 100000]
    check(not towny, "no wolf or bear near town", len(towny))


def cars():
    c, w = pc(), will()
    seen = {}
    flat_road = lambda x, y: all(abs(ground((x + d + 3) * 100, (-y + s) * 100) - ground((x + d) * 100, (-y + s) * 100)) < 25 for d in range(-3, 100, 3) for s in (-1, 0, 1))
    x, y = next((x, y) for x in range(-600, 500, 12) for y in (316.4, 320.8) if flat_road(x, y))      # a hundred free metres of Main Street
    say("drives from", x, y)
    put_will(x, y - 6)
    yield 2
    names = {"BP_family_C": "family", "BP_utility_C": "utility", "BP_sedan_C": "sedan", "BP_pickup_C": "pickup"}
    for car in G.get_all_actors_of_class(world(), unreal.load_class(None, "/Game/VehicleTemplate/Blueprints/BP_VehicleAdvPawnBase.BP_VehicleAdvPawnBase_C")):
        n = names.get(car.get_class().get_name())
        if not n:
            continue
        car.set_actor_location_and_rotation(V(x * 100, -y * 100, ground(x * 100, -y * 100) + 70), unreal.Rotator(0, 0, 0), False, True)
        yield 1.2
        w.set_actor_location(V(x * 100, -y * 100 - 230, ground(x * 100, -y * 100 - 230) + 100), False, True)
        yield 0.4
        c.call_method("GetInCar")
        yield 0.3
        ok = get(c, "Driving") and c.get_controlled_pawn() == car
        m = car.get_editor_property("vehicle_movement_component")
        m.set_handbrake_input(False)
        top = lean = 0
        t = time.time()
        reach = None
        while time.time() - t < 6:                                     # flat out, straight on
            m.set_throttle_input(1.0)
            v = m.get_forward_speed()
            top = max(top, v)
            if v > 1000 and reach is None:
                reach = time.time() - t
            yield 0
        m.set_throttle_input(0.0)
        a, v0, t = car.get_actor_location(), m.get_forward_speed(), time.time()
        while m.get_forward_speed() > 60 and time.time() - t < 6:
            m.set_brake_input(1.0)
            yield 0
        far = flat(a, car.get_actor_location()) / 100
        m.set_brake_input(0.0)
        t = time.time()
        while time.time() - t < 3.4:                                   # and again, into a bend
            m.set_throttle_input(1.0)
            yield 0
        t = time.time()
        while time.time() - t < 1.0:
            m.set_throttle_input(.3)
            m.set_steering_input(.4)
            lean = max(lean, abs(car.get_actor_rotation().roll))
            yield 0
        if n == "utility":
            picture("lean")
            yield 0.2
        m.set_steering_input(0.0)
        m.set_throttle_input(0.0)
        t = time.time()
        while abs(m.get_forward_speed()) > 60 and time.time() - t < 6:   # nobody gets out of a rolling car
            m.set_brake_input(1.0)
            yield 0
        m.set_brake_input(0.0)
        up = car.get_actor_up_vector().z
        seen[n] = lean
        check(ok and 900 < top < 4500 and up > .9, n, "drives: top in 6 s", round(top * .036), "km/h, 36 km/h after", reach and round(reach, 1), "s, leans", round(lean, 1), "degrees, stops from", round(v0 * .036), "km/h in", round(far), "m, upright", round(up, 2))
        yield 0.4
        c.call_method("Leave")
        yield 0.8
        check(not get(c, "Driving") and c.get_controlled_pawn() == w and not get(w, "Swimming"), n, "can be left again")
        car.set_actor_location(V(x * 100, -y * 100 + 3000, ground(x * 100, -y * 100 + 3000) + 70), False, True)
    if "utility" in seen and "sedan" in seen:
        check(seen["utility"] > seen["sedan"] * 1.15, "the work truck leans more than the sedan", {k: round(v, 1) for k, v in seen.items()})


def script():
    yield from start() if "menu" not in NAMES else menu()
    if "menu" in NAMES:
        yield from start()
    for n in NAMES:
        if n != "menu":
            say("scene", n)
            try:
                yield from globals()[n]()
            except Exception as e:
                say("BAD", n, "stopped:", repr(e)[:400])


_m = re.search(r"-Play=([\w,]+)", L.get_command_line())
NAMES = (_m[1] if _m else os.environ.get("PLAY", "menu,body,swim,people,animals,cars")).split(",")
S = dict(it=None, at=time.time() + 4)
_saved = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
KEEP = {f: open(f, "rb").read() if os.path.exists(f) else None for f in (_saved + "SaveGames/TheLast365.sav", _saved + "Config/WindowsEditor/GameUserSettings.ini")}


def leave():
    """the player's own saved game and settings come back as they were"""
    say("DONE")
    for f, b in KEEP.items():
        if b is not None:
            open(f, "wb").write(b)
        elif os.path.exists(f):
            os.remove(f)
    unreal.unregister_slate_post_tick_callback(H)
    L.execute_console_command(world(), "quit")


def tick(dt):
    now = time.time()
    if now < S["at"] or not world() or not pc():
        return
    try:
        S["it"] = S["it"] or script()
        S["at"] = now + next(S["it"])
    except StopIteration:
        leave()
    except Exception as e:
        say("BAD", repr(e)[:400])
        leave()


H = unreal.register_slate_post_tick_callback(tick)
