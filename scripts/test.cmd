@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
set "PYTHONPATH=%CD%\..\mapdeps;%CD%\..\packdeps;%CD%\src;%PYTHONPATH%"
if not exist build\renderer.dll call scripts\compile.cmd
if errorlevel 1 exit /b 1
python3.12 -B -X utf8 -m unittest discover -s tests -t . %*
exit /b %errorlevel%
