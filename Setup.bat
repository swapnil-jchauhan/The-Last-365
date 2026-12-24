@echo off
rem Run once on a second PC, after cloning with Git LFS. Makes the files that may not be in a public repository.
cd /d "%~dp0"
python -m pip install pillow || goto bad
python tools/unreal/get_engine_content.py || goto bad
python tools/unreal/get_people.py || goto bad
python tools/unreal/gen_turned.py || goto bad
python tools/unreal/run.py people bodies,clips,turned,moves || goto bad
python tools/unreal/run.py animals limp || goto bad
python tools/unreal/run.py game cars,will,clock,people,animals,control,level || goto bad
echo Done. Double-click Play.bat.
pause
exit /b 0
:bad
echo A step failed. Its messages are above; logs are in the Saved folder.
pause
exit /b 1
