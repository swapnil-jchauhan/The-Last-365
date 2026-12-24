"""Paints what 364 days of the infection did to every body: python tools/unreal/gen_turned.py [one name to try]

Reads assets/people (get_people.py), writes assets/people/turned. Every Rocketbox head has its eyes, mouth, teeth and
eyeballs at the same place of the picture, so one description of the damage fits all of them; the seed makes each unique.
Colour goes in RGB, how wet the spot is in A. Needs `pip install pillow numpy scipy`.
"""
import glob
import os
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image
from scipy import ndimage as N

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "people")
OUT = os.path.join(SRC, "turned")
EYES, MOUTH = ((.435, .283), (.570, .283)), (.5, .405)


def fbm(rng, n, first, octaves=5, fall=.55):
    """Soft noise 0..1. `first` is the number of blobs across the picture."""
    out, amp, tot = np.zeros((n, n), np.float32), 1.0, 0.0
    for k in range(octaves):
        c = min(n, first * 2 ** k)
        g = rng.random((c + 3, c + 3), np.float32)
        z = N.zoom(g, n / c, order=3 if k < 3 else 1)
        o = int(n / c)
        out += amp * z[o:o + n, o:o + n]
        tot += amp
        amp *= fall
        if c == n:
            break
    out /= tot
    return np.clip((out - out.mean()) / (out.std() * 5) + .5, 0, 1)


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * (t[..., None] if np.ndim(b) == np.ndim(a) or np.ndim(b) == 1 else t)


def blob(X, Y, x, y, rx, ry=None):
    return np.exp(-(((X - x) / rx) ** 2 + ((Y - y) / (ry or rx)) ** 2))


def paint(who):
    seed = zlib.crc32(who.encode())
    f = {k: glob.glob(os.path.join(SRC, f"{who}__*_{k}.png"))[0] for k in ("head_color", "head_normal", "body_color", "body_normal")}
    head = np.asarray(Image.open(f["head_color"]).convert("RGB"), np.float32) / 255
    n = head.shape[0]
    tone = np.median(head[int(.33 * n):int(.37 * n), int(.40 * n):int(.60 * n)].reshape(-1, 3), 0)          # cheeks and nose: this person's skin
    for part in ("head", "body"):
        rng = np.random.default_rng(seed + (part == "body"))
        c = head if part == "head" else np.asarray(Image.open(f["body_color"]).convert("RGB"), np.float32) / 255
        n = c.shape[0]
        Y, X = np.mgrid[0:n, 0:n].astype(np.float32) / n
        big, mid, fine = fbm(rng, n, 5), fbm(rng, n, 14), fbm(rng, n, 60, 4, .7)
        lum = c @ np.array([.3, .59, .11], np.float32)
        ref = tone @ np.array([.3, .59, .11])
        chroma = c / (c.sum(-1, keepdims=True) + .02) - tone / (tone.sum() + .02)
        skin = ramp(-np.abs(chroma).sum(-1), -.16, -.085) * ramp(lum / ref, .30, .55)
        if part == "head":
            face = blob(X, Y, .5, .33, .16, .15)
            skin = np.maximum(skin, ramp(face, .45, .7) * ramp(lum / ref, .22, .4))
            low = (Y > .62) & (X < .36)                                                                # teeth, gums and eyeballs
            skin[low] = 0
        skin = N.gaussian_filter(skin, n / 700)
        # dead skin keeps the pores and creases of the photograph but none of its warmth
        there = (lum > .03).astype(np.float32)                                                              # leave the empty black out of the average
        around = N.gaussian_filter(lum * there, n / 40) / (N.gaussian_filter(there, n / 40) + .02)
        detail = np.clip(lum / (around + .03), .45, 1.5) ** 1.9
        depth = .42 + .58 * np.clip(ref / .62, 0, 1)
        pale = mix(np.array([.50, .51, .43]), np.array([.36, .40, .33]), ramp(big, .40, .66))
        pale = mix(pale, np.array([.33, .25, .29]), ramp(mid, .54, .86) * .55)                          # bruising
        pale = mix(pale, np.array([.53, .46, .29]), ramp(fbm(rng, n, 9), .56, .90) * .45)                # yellowing
        dead = pale * depth * detail[..., None]
        warp = (fbm(rng, n, 30, 4) - .5) * .05                                                        # veins: thin, broken, strongest where the skin is thinnest
        ridge = 1 - np.abs(N.map_coordinates(fbm(rng, n, 9, 3, .5), [(Y + warp) * n, (X - warp) * n], order=1, mode="nearest") - .5) * 2
        vein = N.gaussian_filter(ramp(ridge, .955, 1.0) * ramp(mid, .42, .70), n / 900)
        dead = mix(dead, np.array([.17, .17, .22]), vein * .55)
        height = .35 * vein + (fine - .5) * .55 + (detail - 1) * .8
        wet = np.zeros((n, n), np.float32)
        hurt = np.zeros((n, n), np.float32)
        if part == "head":
            for x, y in EYES:
                d = blob(X, Y, x, y, .052, .042)
                dead = mix(dead, np.array([.115, .045, .05]), ramp(d + (mid - .5) * .35, .22, .85) * .93)
                wet = np.maximum(wet, ramp(d, .72, .92) * .6)
            for s in (-1, 1):
                dead *= (1 - .45 * blob(X, Y, .5 + s * .088, .388, .030, .052))[..., None]              # cheeks fallen in
                dead *= (1 - .32 * blob(X, Y, .5 + s * .135, .235, .032, .045))[..., None]              # temples
            spots = [(.5 + rng.choice((-1, 1)) * rng.uniform(.06, .105), rng.uniform(.345, .43), rng.uniform(.026, .044))]
            spots += [(rng.uniform(.36, .64), rng.choice((rng.uniform(.17, .24), rng.uniform(.46, .60))), rng.uniform(.014, .036)) for _ in range(3)]
            spots += [(rng.uniform(.1, .9), rng.uniform(.45, .60), rng.uniform(.02, .05)) for _ in range(2)]
        else:
            spots = [(rng.random(), rng.random(), rng.uniform(.012, .040)) for _ in range(20)]
        rag = fbm(rng, n, 26, 5, .62)
        for x, y, r in spots:
            hurt = np.maximum(hurt, blob(X, Y, x, y, r * rng.uniform(.8, 1.5), r) + (rag - .5) * 1.25 * (blob(X, Y, x, y, r * 2.4) > .1))
        edge, flesh, deep = ramp(hurt, .30, .46), ramp(hurt, .44, .52), ramp(hurt, .70, .95)
        strands = .55 + .45 * np.sin((X * .8 + Y * .6 + (mid - .5) * .10) * n * .42) * ramp(fine, .3, .7)
        meat = mix(np.array([.23, .040, .032]) * strands[..., None], np.array([.055, .008, .010]), deep)
        blood = np.array([.085, .016, .011])
        smear = fbm(rng, n, 18, 5, .65)
        if part == "head":
            d = blob(X, Y, *MOUTH, .075, .038) + .85 * blob(X, Y, MOUTH[0] + rng.uniform(-.02, .02), .475, .050, .075)
            run = ramp(fbm(rng, n, 40, 2)[int(.45 * n)][None, :].repeat(n, 0), .42, .62) * blob(X, Y, .5, .50, .075, .11)      # it ran down the chin and dried
            gore = ramp(np.maximum(d, run) + (smear - .5) * 1.7, .60, .80)
            lips = blob(X, Y, *MOUTH, .042, .012)
            dead = mix(dead, np.array([.09, .035, .045]), ramp(lips, .3, .8) * .8)
            hairless = np.zeros((n, n), np.float32)
            hair = (1 - skin) * (Y < .60)
            bald = ramp(fbm(rng, n, 6, 4), .56, .64) * hair * (lum < .5)                                # tufts have come out
            hairless = bald * .85
            other = c * np.array([.46, .45, .40]) * (.55 + .75 * mid[..., None])
            other = mix(other, dead * .85, hairless)
            out = mix(other, dead, skin)
            on = np.clip(skin + hairless, 0, 1)
        else:
            gore = ramp(smear * .55 + fbm(rng, n, 4) * .55 + .30 * blob(X, Y, .5, .52, .16, .22), .76, .84)
            grime = ramp(fbm(rng, n, 4), .36, .70)
            cloth = c * (.62 + .30 * mid[..., None])
            cloth = mix(mix(cloth, cloth.mean(-1, keepdims=True) * np.array([1.05, .96, .78]), np.full((n, n), .45, np.float32)), np.array([.105, .080, .055]) * (.6 + .8 * fine[..., None]), grime * .62)
            out = mix(cloth, dead * (1 - .35 * grime[..., None]), skin)
            on = skin
        rim = edge * (1 - flesh)
        out = mix(out, np.array([.27, .10, .10]), rim * on * .8)
        out = mix(out, out * .22, rim * (1 - on) * .8)                                                 # torn cloth: burnt-looking edge, flesh inside
        out = mix(out, meat, flesh * (np.ones_like(on) if part == "body" else on))
        out = mix(out, blood * (.7 + .9 * fine[..., None]), gore * .92 * (np.ones_like(on) if part == "body" else np.clip(on + .5 * (Y > .36) * (Y < .62), 0, 1)))
        wet = np.maximum(wet, np.maximum(flesh * .85, gore * ramp(fine, .45, .75) * .8))
        height = height - 2.6 * flesh - 1.8 * deep + 1.3 * rim + .5 * strands * flesh + .4 * gore
        if part == "head":
            teeth = low & (X < .17)
            bone = teeth & (lum > .36)
            out[teeth] = c[teeth] * np.array([.55, .34, .34])
            out[bone] = (c * np.array([.62, .50, .27]) * (.55 + .8 * mid[..., None]))[bone]
            cx, cy = .2645, .9335
            r = np.hypot(X - cx, Y - cy)
            ball = low & (X > .17)
            red = ramp(1 - np.abs(fbm(rng, n, 34, 4) - .5) * 2, .90, .99)
            white = mix(np.full((n, n, 3), 1.0, np.float32) * np.array([.60, .52, .38]), np.array([.38, .05, .04]), np.clip(red * ramp(r, .012, .05) + ramp(r, .040, .062), 0, 1))
            iris = mix(np.full((n, n, 3), 1.0, np.float32) * np.array([.74, .76, .70]), np.array([.30, .33, .33]), ramp(r, .0125, .0185))
            iris = mix(iris, np.array([.46, .48, .46]), 1 - ramp(r, .004, .008))
            eye = mix(iris, white, ramp(r, .0185, .0215))
            out[ball] = eye[ball]
            wet[low] = .9
            height[low] = 0
        else:
            height = height * np.where(skin > .3, 1, .55)
        nm = np.asarray(Image.open(f[part + "_normal"]).convert("RGB").resize((n, n), Image.LANCZOS), np.float32) / 127.5 - 1
        h = N.gaussian_filter(height, .8) * n / 1024
        gy, gx = np.gradient(h)
        nm[..., 0] -= gx * 1.5
        nm[..., 1] += gy * 1.5                                                                         # OpenGL picture: green points up
        nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
        rgba = np.dstack([np.clip(out, 0, 1), np.clip(wet, 0, 1)])
        Image.fromarray((rgba * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, f"{who}_{part}_color.png"))
        Image.fromarray(((nm + 1) * 127.5).astype(np.uint8)).save(os.path.join(OUT, f"{who}_{part}_normal.png"))
    return who


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    all_ = sorted({os.path.basename(p).split("__")[0] for p in glob.glob(os.path.join(SRC, "*__*.fbx"))})
    todo = sys.argv[1:] or [w for w in all_ if not os.path.exists(os.path.join(OUT, w + "_body_normal.png"))]
    with ProcessPoolExecutor(3) as ex:
        for w in ex.map(paint, todo):
            print("turned", w, flush=True)
