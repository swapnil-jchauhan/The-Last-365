"""Fetches the realistic people of Pinehollow into assets/people: python tools/unreal/get_people.py [folder with files already downloaded]

Microsoft Rocketbox avatars, MIT licence, https://github.com/microsoft/Microsoft-Rocketbox (credit is in README.md).
About 1.9 GB is downloaded; pictures are kept at half size. Needs `pip install pillow`.
"""
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "people")
REPO = "microsoft/Microsoft-Rocketbox"
WHO = """Delivery_Male_01 Female_Child_01 Male_Child_01 Male_Adult_01 Male_Adult_02 Male_Adult_03 Male_Adult_05 Male_Adult_07 Male_Adult_08 Male_Adult_10 Male_Adult_12
Male_Adult_13 Male_Adult_14 Male_Adult_16 Male_Adult_20 Female_Adult_01 Female_Adult_02 Female_Adult_04 Female_Adult_05 Female_Adult_08 Female_Adult_10 Female_Adult_11
Female_Adult_12 Business_Female_01 Business_Female_02 Business_Female_03 Security_Male_01 Security_Female_01 Medical_Female_02 Construction_Male_06 Gardener_Male_01""".split()
MOVES = "walk_neutral idle_neutral_02 sit_chair_breathe_01 gestic_talk_neutral_01 work_mid dancing_neutral run_slow_01 run_injured idle_drunk_01 idle_look_around_01 idle_waiting_01 gestic_thoughtful_01 idle_touch_face_01 run_fast_01 run_neutral crouch_idle crouch_in crouch_out".split()


def main():
    have = sys.argv[1] if len(sys.argv) > 1 else None
    os.makedirs(OUT, exist_ok=True)
    tree = json.load(urllib.request.urlopen(f"https://api.github.com/repos/{REPO}/git/trees/master?recursive=1"))["tree"]
    paths = [t["path"] for t in tree if t["type"] == "blob"]
    jobs = []
    for w in WHO:
        for p in paths:
            if f"/{w}/" in p and re.search(rf"/Export/{w}\.fbx$|(_(body|head)_(color|normal)|_opacity_color)\.tga$", p, re.I):
                jobs.append((p, f"{w}__{p.split('/')[-1]}"))
    for g in "mf":
        for a in MOVES:
            jobs.append((sorted(p for p in paths if p.endswith(f"/{g}_{a}.max.fbx"))[0], f"anim_{g}_{a}.fbx"))

    for n in ("f_walk_injured", "m_walk_drunk"):                             # the base of how the turned walk (regulars.py bends them further)
        jobs.append((sorted(p for p in paths if p.endswith(f"/{n}.max.fbx"))[0], f"anim_{n}.fbx"))
    jobs = sorted(set(jobs))

    def fetch(job):
        path, name = job
        end = os.path.join(OUT, name.replace(".tga", ".png"))
        if os.path.exists(end):
            return
        local = have and os.path.join(have, name)
        raw = open(local, "rb").read() if local and os.path.exists(local) else urllib.request.urlopen(f"https://raw.githubusercontent.com/{REPO}/master/{urllib.parse.quote(path)}").read()
        if name.endswith(".tga"):
            im = Image.open(io.BytesIO(raw))
            im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(end)
        else:
            open(end, "wb").write(raw)

    with ThreadPoolExecutor(6) as ex:
        list(ex.map(fetch, jobs))
    print(len(jobs), "files in", OUT)


main()
