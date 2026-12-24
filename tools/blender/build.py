"""Builds Pinehollow without opening Blender's window. One stage per run, saved after each.

    blender -b --factory-startup -P tools/blender/build.py -- textures
    blender -b assets/Pinehollow.blend -P tools/blender/build.py -- nature
    blender -b assets/Pinehollow.blend -P tools/blender/build.py -- shots <folder> <view> <view> ...
"""
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import core  # noqa: E402

BLEND = os.path.join(core.ROOT, "assets", "Pinehollow.blend")


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    t = time.time()
    if args[0] == "textures":
        import gen_textures
        gen_textures.surfaces()
        gen_textures.leaf_cards()
    else:
        import stages
        save = getattr(stages, args[0])(*args[1:])
        if save is not False:
            os.makedirs(os.path.dirname(BLEND), exist_ok=True)
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
            print("saved", round(os.path.getsize(BLEND) / 1e6, 1), "MB")
    print("STAGE", args[0], "ok in", round(time.time() - t, 1), "s")


try:
    main()
except BaseException:
    import traceback
    traceback.print_exc()
    print("STAGE FAILED")
    sys.stdout.flush()
    os._exit(1)
