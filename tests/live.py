"""Runs the real project in Unreal's command-line editor and checks its log."""
import os
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent / "TheLast365.uproject"
EDITOR = os.environ.get(
    "UE_EDITOR",
    os.path.join(os.environ.get("UE_ROOT", r"C:\Program Files\Epic Games\UE_5.9"), "Engine", "Binaries", "Win64", "UnrealEditor-Cmd.exe"),
)


def run(case, timeout=900):
    done = subprocess.run(
        [EDITOR, str(PROJECT), *case["args"], "-unattended", "-nosplash", "-stdout"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
    )
    log = done.stdout + done.stderr
    problems = [f"missing: {t}" for t in case.get("expect", []) if t not in log]
    problems += [f"found: {t}" for t in case.get("forbid", []) if t in log]
    if done.returncode:
        problems.append(f"exit code {done.returncode}")
    return problems, log
