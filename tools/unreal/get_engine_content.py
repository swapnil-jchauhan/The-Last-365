"""Copies Epic's template character, input and vehicle content from this PC's own Unreal install into Content/.

Epic's files may not be republished in a public repo, so they are gitignored and every developer runs this once:
    python tools/unreal/get_engine_content.py
"""
import os
import shutil

UE = os.environ.get("UE_ROOT", r"C:\Program Files\Epic Games\UE_5.8")
T = os.path.join(UE, "Templates")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
R = os.path.join(T, "TemplateResources")
COPY = {
    os.path.join(T, "TP_ThirdPersonBP", "Content", "ThirdPerson"): "ThirdPerson",
    os.path.join(R, "High", "Characters", "Content"): "Characters",
    os.path.join(R, "High", "Input", "Content"): "Input",
    os.path.join(T, "TP_VehicleAdvBP", "Content", "VehicleTemplate"): "VehicleTemplate",
    os.path.join(R, "Standard", "Vehicles", "Content"): "Vehicles",
}

if __name__ == "__main__":
    for src, dst in COPY.items():
        assert os.path.isdir(src), "not found, set UE_ROOT to your Unreal 5.8 folder: " + src
        shutil.copytree(src, os.path.join(ROOT, "Content", dst), dirs_exist_ok=True, ignore=shutil.ignore_patterns("Maps", "Lvl_*", "__External*"))
        print("copied", dst)
