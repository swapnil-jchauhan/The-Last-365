# One dict per case: {"id": str, "args": [editor arguments], "expect": [log text], "forbid": [log text]}
from pathlib import Path

PLAY = Path(__file__).with_name("play.py").as_posix()


def play(scenes, *expect):
    """the game plays these scenes by itself (tests/play.py)"""
    return dict(id=scenes.replace(",", "-"), args=["/Game/Pinehollow/Maps/Pinehollow", "-game", "-windowed", "-ResX=1280", "-ResY=720", "-nosound", "-FullStdOutLogOutput", f"-Play={scenes}", f"-ExecCmds=py {PLAY}"],
                expect=["PLAY DONE", *expect], forbid=["PLAY BAD", "Fatal error"])


CASES = []
