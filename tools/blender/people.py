"""Who lives in Pinehollow and what each of them does all day. Plain Python, no Blender: python tools/blender/people.py

Reads assets/placed.json (where the homes and doors are) and assets/state.npz (ground height) and writes
assets/export/people.json. Each person is a list of keys [hour, x, y, z, yaw, act] in metres and degrees; between two
keys they move in a straight line, so where somebody is depends only on the clock. Nothing has to be searched while playing.

A played day is 15 real minutes for 16 waking hours, so an hour is 56 seconds and a walk of 100 m takes about 75 minutes
on the clock. Anything further than WALK is a car journey: the person is out of sight until they arrive.
"""
import heapq
import json
import math
import os
import random

import numpy as np

import layout as L

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HIDDEN, STAND, MOVE, SIT, WORK, TALK, DANCE, JOG = range(8)
HOUR = 900 / 16                                  # real seconds in an hour on the clock
WALK, PACE, RUN = 170.0, 1.35, 2.9
FINE = np.load(os.path.join(ROOT, "assets", "state.npz"))["H_fine"]


def ground(x, y):
    n = FINE.shape[0] - 1
    u, v = (min(max((c + L.HALF) / (2 * L.HALF) * n, 0), n - 1e-3) for c in (x, y))
    i, j = int(u), int(v)
    u, v = u - i, v - j
    return float((FINE[i, j] * (1 - u) + FINE[i + 1, j] * u) * (1 - v) + (FINE[i, j + 1] * (1 - u) + FINE[i + 1, j + 1] * u) * v)


# ---- streets as a graph
NODE, HALFW, LINK = [], [], {}
for _nm, _kind, _pts in L.ROADS:
    if _kind == "trail":
        continue
    _a = len(NODE)
    for _p in L.spline([L.W(*p) for p in _pts], 6.0):
        NODE.append(_p)
        HALFW.append(L.WIDTH[_kind] / 2)
    for _i in range(_a, len(NODE) - 1):
        LINK.setdefault(_i, set()).add(_i + 1)
        LINK.setdefault(_i + 1, set()).add(_i)
XY = np.array(NODE)
for _i in range(len(NODE)):                                        # crossings: streets that touch are joined
    for _j in np.nonzero(np.hypot(*(XY - XY[_i]).T) < 7)[0]:
        if _i != _j:
            LINK[_i].add(int(_j))
            LINK[int(_j)].add(_i)


def route(a, b):
    """Points from a to b: out to the pavement, along the right-hand side of the streets, in to the door."""
    if math.dist(a, b) < 22:
        return [a, b]
    s, t = (int(np.argmin(np.hypot(*(XY - np.array(p)).T))) for p in (a, b))
    best, came, heap = {s: 0}, {}, [(0, s)]
    while heap:
        d, i = heapq.heappop(heap)
        if i == t:
            break
        if d > best[i] or d > WALK * 2.2:
            continue
        for j in LINK[i]:
            e = d + math.dist(NODE[i], NODE[j])
            if e < best.get(j, 1e9):
                best[j], came[j] = e, i
                heapq.heappush(heap, (e, j))
    if t not in best:
        return None
    way = [t]
    while way[-1] != s:
        way.append(came[way[-1]])
    way.reverse()
    side = []
    for k, i in enumerate(way):
        p, q = NODE[way[max(k - 1, 0)]], NODE[way[min(k + 1, len(way) - 1)]]
        dx, dy = q[0] - p[0], q[1] - p[1]
        n = math.hypot(dx, dy) or 1
        off = HALFW[i] + 1.3
        side.append((NODE[i][0] + dy / n * off, NODE[i][1] - dx / n * off))
    return [a] + side[::2] + [b]


class Day:
    """One person's day, written in the order it happens."""

    def __init__(self, spot, hour=0.0):
        self.keys, self.at, self.yaw, self.t = [], spot[:2], spot[2], hour
        self.key(HIDDEN)

    def key(self, act):
        x, y = self.at
        self.keys.append([round(self.t, 4), round(x, 2), round(y, 2), round(ground(x, y), 2), round(self.yaw, 1), act])

    def until(self, hour, act):
        """Do something here until the hour. If a walk ran late, this is simply shorter."""
        self.key(act)
        self.t = max(self.t + .02, hour)
        self.key(act)

    def go(self, spot, run=False):
        """Walk there if it is near, otherwise drive: gone from here, back in sight there."""
        way = route(self.at, spot[:2])
        size = sum(math.dist(p, q) for p, q in zip(way, way[1:])) if way else 1e9
        if size > WALK * (4 if run else 1):
            self.key(HIDDEN)
            self.t += .35
            self.at = spot[:2]
            self.yaw = spot[2]
            self.key(HIDDEN)
            return
        for p, q in zip(way, way[1:]):
            if math.dist(p, q) < .05:
                continue
            self.at, self.yaw = p, math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
            self.key(JOG if run else MOVE)
            self.t += math.dist(p, q) / (RUN if run else PACE) / HOUR
        self.at = spot[:2]
        self.key(JOG if run else MOVE)
        self.yaw = spot[2]

    def done(self):
        self.key(HIDDEN)
        self.t = 24.0
        self.key(HIDDEN)
        assert all(a[0] <= b[0] for a, b in zip(self.keys, self.keys[1:])), "time runs backwards"
        return self.keys


def front(x, y, turn, d, u=0.0):
    """A spot d metres in front of a building's door and u to the side, looking away from it."""
    c, s = math.cos(turn), math.sin(turn)
    return (x + u * c + s * d, y + u * s - c * d, math.degrees(math.atan2(-c, s)))


def turned(spot, deg=180):
    return (spot[0], spot[1], spot[2] + deg)


def ordinary(rnd, home, jobs):
    """A neighbour: morning outside, work or errands, an evening on the porch."""
    x, y, turn = home
    door, walk = front(x, y, turn, 8.5), front(x, y, turn, 13, rnd.uniform(-4, 4))
    garden = front(x, y, turn, rnd.uniform(9.5, 12), rnd.choice((-1, 1)) * rnd.uniform(3.5, 6))
    near = sorted(jobs, key=lambda j: math.dist(j[:2], (x, y)))
    kind = rnd.random()
    d = Day(door, 0)
    d.t = rnd.uniform(6.1, 8.3)
    d.until(d.t + rnd.uniform(.1, .5), STAND)
    if kind < .45:                                                 # works: in a shop, the works, the hospital
        job = rnd.choice(near[:14] if rnd.random() < .6 else jobs)
        d.go(job)
        d.until(rnd.uniform(11.8, 12.4), WORK)
        lunch = turned((job[0] + rnd.uniform(-6, 6), job[1] + rnd.uniform(-6, 6), job[2]), rnd.uniform(0, 360))
        d.go(lunch)
        d.until(rnd.uniform(12.9, 13.4), TALK)
        d.go(job)
        d.until(rnd.uniform(16.4, 17.8), WORK)
    elif kind < .75:                                               # at home: garden, letter box, a chat at the neighbour's gate
        d.go(garden)
        d.until(rnd.uniform(10, 11.5), WORK)
        d.go(walk)
        d.until(rnd.uniform(12.2, 13), TALK)
        d.go(near[0])
        d.until(d.t + rnd.uniform(.6, 1.6), STAND)
        d.go(garden)
        d.until(rnd.uniform(16, 17.6), WORK)
    else:                                                          # out and about: a run, errands, a bench
        k = int(np.argmin(np.hypot(*(XY - np.array(door[:2])).T)))
        far = min(k + 14, len(NODE) - 1) if rnd.random() < .5 else max(k - 14, 0)
        p = NODE[far]
        d.go((p[0] + HALFW[far] + 1.3, p[1], 0), run=rnd.random() < .4)
        d.until(d.t + .1, STAND)
        d.go(walk)
        d.until(rnd.uniform(11, 12.5), TALK)
        for j in rnd.sample(near[:8], 2):
            d.go(j)
            d.until(d.t + rnd.uniform(.7, 1.6), STAND)
    d.go(door)
    d.until(max(d.t + .1, rnd.uniform(18.6, 21.4)), SIT if rnd.random() < .6 else STAND)
    return d.done()


FIRST = ("Ada Ben Clara Dale Edith Frank Grace Hank Iris Joel Kay Leo Mabel Ned Opal Pete Quinn Ruth Sam Tess Una Vince Wanda Abel Bea Carl Dora Elmer Faye Glen "
         "Hope Ivan Jill Kurt Lena Miles Nora Otis Pearl Ray Sue Tom Vera Wes Yvonne Zeke Alma Burt Cora Dean").split()
LAST = ("Adler Barlow Crane Dobbs Ellery Finch Garner Holt Ives Judd Keene Lowell Mott Nash Orr Pike Quill Rusk Sayer Thorne Upton Vance Weller Yates Ames Birch Coates Dunn "
        "Elder Frost Greer Hale Irwin Kemp Lyle March Noble Poole Reed Stroud Tate Voss Wick").split()


def main():
    data = json.load(open(os.path.join(ROOT, "assets", "placed.json")))
    spots = {}
    for n, x, y, r, k in data["places"]["homes"]:
        spots.setdefault(n, (x, y, math.degrees(math.atan2(-math.cos(r), math.sin(r))), k))
    every = [(x, y, math.degrees(math.atan2(-math.cos(r), math.sin(r))), k) for n, x, y, r, k in data["places"]["homes"]]
    jobs = [s for s in every if s[3] in ("shop", "works", "store", "hospital", "school", "motel", "fuel", "diner", "civic", "post", "fire", "hardware", "garage")]
    homes = [(h[1], h[2], h[3], h[5]) for h in data["homes"]["homes"]]
    at = lambda n, dx=0, dy=0, yaw=None: (spots[n][0] + dx, spots[n][1] + dy, spots[n][2] if yaw is None else yaw)
    town = lambda n: min(homes, key=lambda h: math.dist(h[:2], spots[n][:2]))
    people, rnd = [], random.Random(365)

    def add(name, age, job, keys, after=None):
        people.append(dict(name=name, age=age, job=job, keys=keys, after=after or keys))

    def plan(home, *steps):
        d = Day(front(*home[:3], 8.5))
        for hour, spot, act in steps:
            if spot:
                if d.keys[-1][5] == HIDDEN and len(d.keys) == 1:
                    d.t = max(0, hour[0])
                    d.key(STAND)
                d.go(spot)
            d.until(hour[1], act)
        d.go(front(*home[:3], 8.5))
        return d.done()

    # ---- the twelve on the Ledger, before and after Day 365
    row = sorted((h for h in homes if h[3] == "Garden_Street"), key=lambda h: h[0])
    gates = [front(*h[:3], 14) for h in row[:14]]
    walk = [((7.5, 8.2), at("Post_Office"), WORK)] + [((0, 0), g, STAND) for g in gates]
    add("Earl Pruitt", 61, "postman", plan(row[0], *walk))
    add("Dottie Klaassen", 66, "diner", plan(town("Diner_Dottie"), ((5.5, 13), at("Diner_Dottie", yaw=90), WORK), ((0, 14), at("Diner_Dottie", 4, 3), STAND), ((0, 20), at("Diner_Dottie"), WORK)))
    hf = next(f for f in data["farms"]["homes"] if f[0] == "Hadley_Farm")
    fx = (hf[1], hf[2], hf[3])
    porch = lambda u: front(*fx, 10, u)
    for nm, age, u in (("Marlene Hadley", 79, -.45), ("Gus Hadley", 81, .45)):
        d = Day(porch(u), 0)
        d.t = 6.5
        d.until(9, SIT)
        d.go(front(*fx, 16, 7 * u))
        d.until(16, WORK)
        d.go(turned(porch(u), 90 if u < 0 else -90))
        d.until(20.5, DANCE)
        b = Day(porch(u * (1 if u < 0 else 14)), 0)
        b.t = .1
        b.until(23.9, DANCE if u < 0 else STAND)                   # she keeps one arm raised, he cannot find the kitchen
        add(nm, age, "farm", d.done(), b.done())
    sx, sy = spots["School"][:2]
    ring = [(sx + 62 * math.cos(a) , sy - 95 + 30 * math.sin(a), 0) for a in np.linspace(0, 2 * math.pi, 13)]
    add("Benny Ruiz", 45, "coach", plan(town("School"), ((6.8, 9), ring[0], JOG), *[((0, 0), p, JOG) for p in ring], ((0, 15.5), ring[0], TALK)))
    add("Mr. Halvorsen", 70, "crossing guard", plan(town("School"), ((7.2, 9), at("School", 6, -4), WORK), ((0, 14.4), at("School", 12, -6), SIT), ((0, 16), at("School", 6, -4), WORK)))
    rosa = town("Shop_WillowClinic")
    add("Rosa Imbrie", 28, "new mother", plan(rosa, ((9, 9.4), front(*rosa[:3], 9), STAND), ((0, 12), at("Shop_WillowClinic"), STAND), ((0, 17), front(*rosa[:3], 9), SIT)))
    add("Rev. Constance Bligh", 55, "church", plan(town("Church"), ((7, 12), at("Church"), TALK), ((0, 13), at("Church", 9, -5), SIT), ((0, 19), at("Church"), WORK)))
    add("Cilla Boone", 50, "pharmacist", plan(town("Shop_BoonePharmacy"), ((8, 13), at("Shop_BoonePharmacy", yaw=90), WORK), ((0, 18), at("Shop_BoonePharmacy"), WORK)))
    add("Nate Coyle", 37, "mechanic", plan(town("Garage_Coyle"), ((7.5, 12.5), at("Garage_Coyle", yaw=0), WORK), ((0, 13.2), at("Fuel_Station"), TALK), ((0, 18.5), at("Garage_Coyle", yaw=0), WORK)))
    add("Hal Tanner", 59, "hardware", plan(town("Hardware_Tanner"), ((7, 18.5), at("Hardware_Tanner"), STAND)))
    add("Jeanie Amberson", 57, "baker", plan(town("Shop_PineStreetBakery"), ((5.5, 10), at("Shop_PineStreetBakery"), WORK), ((0, 12), at("Sheriff_Station"), TALK), ((0, 17), at("Shop_PineStreetBakery"), WORK)))
    # ---- others with a name in the story
    add("Roy Amberson", 58, "sheriff", plan(town("Sheriff_Station"), ((7, 9), at("Sheriff_Station"), STAND), ((0, 10), at("Diner_Dottie", 3, 0), TALK), ((0, 12), at("Shop_PinehollowSavings"), STAND), ((0, 19), at("Sheriff_Station"), STAND)))
    add("Fern Castillo", 31, "deputy", plan(town("Sheriff_Station"), ((8, 11), at("Sheriff_Station", 5, 2), STAND), ((0, 13), at("Cinema_Orpheum"), STAND), ((0, 18), at("Sheriff_Station", 5, 2), STAND)))
    add("Teddy Okun", 19, "station hand", plan(town("Marina"), ((8, 12), at("Marina"), WORK), ((0, 17), at("Marina", 3, 2), SIT)))

    named = len(people)
    for h in homes:
        add(f"{rnd.choice(FIRST)} {rnd.choice(LAST)}", rnd.randint(19, 82), h[3].replace("_", " "), ordinary(rnd, h[:3], jobs))
    for n, x, y, r, k in data["places"]["homes"]:                  # flats downtown: five people each, all on foot
        if k == "flats":
            for _ in range(5):
                add(f"{rnd.choice(FIRST)} {rnd.choice(LAST)}", rnd.randint(19, 82), "flats", ordinary(rnd, (x, y, r), jobs))
    json.dump(dict(hour=HOUR, acts=["hidden", "stand", "walk", "sit", "work", "talk", "dance", "jog"], named=named, people=people), open(os.path.join(ROOT, "assets", "export", "people.json"), "w"))
    k = sum(len(p["keys"]) for p in people)
    out = {h: sum(1 for p in people if [q for q in p["keys"] if q[0] <= h][-1][5] != HIDDEN) for h in (7, 9, 12, 15, 18, 20)}
    print(len(people), "people,", named, "named,", k, "keys; in sight at hour:", out)


main()
