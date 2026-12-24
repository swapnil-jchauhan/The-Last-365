"""Runs whenever this project opens in the editor: lighter graphics, and a camera that starts above the land instead of under it."""
import unreal

_frames = 0


def _settle(_dt):
    global _frames
    _frames += 1
    if _frames < 5:
        return
    unreal.unregister_slate_post_tick_callback(_handle)
    unreal.SystemLibrary.execute_console_command(None, "Scalability 1")
    unreal.SystemLibrary.execute_console_command(None, "r.ScreenPercentage 60")
    ed = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    at = ed and ed.get_level_viewport_camera_info()               # there is no editor while the game itself runs
    if at and at[0].length() < 1000:                                   # the middle of the map at height 0 is 150 m below ground
        ed.set_level_viewport_camera_info(unreal.Vector(-200200, 204600, 17500), unreal.Rotator(roll=0, pitch=-7, yaw=62))


_line = unreal.SystemLibrary.get_command_line().lower()
if "-run=" not in _line and "-game" not in _line.split():              # a player keeps the graphics they chose
    _handle = unreal.register_slate_post_tick_callback(_settle)
