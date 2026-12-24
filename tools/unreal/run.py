"""One command for every Unreal job. Close the editor first, and run one job at a time: two of them need more memory than this PC has.

    python tools/unreal/run.py map mats,meshes        build_map.py steps: mats meshes land place light
    python tools/unreal/run.py people moves           build_people.py parts
    python tools/unreal/run.py animals animals,limp   build_animals.py parts: animals limp rifle
    python tools/unreal/run.py game people,control    build_game.py steps: cars will clock people animals control level
    python tools/unreal/run.py tour views.json        plays the real game through the views, writes pictures and frame rates to Saved/tour
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
UE = os.path.join(os.environ.get("UE_ROOT", r"C:\Program Files\Epic Games\UE_5.8"), "Engine", "Binaries", "Win64", "UnrealEditor-Cmd.exe")
FILES = dict(map="build_map.py", people="build_people.py", animals="build_animals.py", game="build_game.py")


def main(job, what):
    env = dict(os.environ, STEPS=what, PARTS=what)
    args = [UE, os.path.join(ROOT, "TheLast365.uproject")]
    script = f"{HERE}/{FILES.get(job)}".replace("\\", "/")                  # Unreal reads \\t and \\7 in a path as special signs
    if job == "tour":
        out = os.path.join(ROOT, "Saved", "tour")
        os.makedirs(out, exist_ok=True)
        env.update(TOUR=os.path.abspath(what), SHOT_OUT=out.replace("\\", "/"))
        tour = os.path.join(HERE, "tour.py").replace("\\", "/")
        args += ["/Game/Pinehollow/Maps/Pinehollow", "-game", "-windowed", "-ResX=1920", "-ResY=1080", "-novsync", f"-ExecCmds=py {tour}"]
    elif job == "game":                                                # Blueprints can only be written in the real editor, not in the command-line one
        args += [f"-ExecutePythonScript={script}", "-NoSound"]
    else:
        args += ["-run=pythonscript", f"-script={script}", "-AllowCommandletRendering"]
    log = os.path.join(ROOT, "Saved", f"run_{job}.log")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, "wb") as f:
        code = subprocess.run(args + ["-unattended", "-nosplash", "-nopause", "-stdout", "-FullStdOutLogOutput"], env=env, stdout=f, stderr=subprocess.STDOUT).returncode
    seen = set()
    for line in open(log, encoding="utf-8", errors="replace"):
        line = re.sub(r"^(\[[^]]*\])+", "", line.strip())
        if re.search(r"LogPython|PROBE|Traceback|LogScript: Warning|LogBlueprint: (Error|Warning)", line) and line not in seen:
            seen.add(line)
            sys.stdout.buffer.write((line[:600] + "\n").encode("utf-8", "replace"))
    print("exit", code, "log", log)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in (*FILES, "tour"):
        sys.exit(__doc__)
    main(*sys.argv[1:])
