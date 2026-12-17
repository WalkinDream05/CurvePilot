@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
if not exist build mkdir build
cd build || exit /b 1
if not defined VSCMD_VER call "C:\Program Files\Microsoft Visual Studio\2022\Professional\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
cl /nologo /utf-8 /std:c++17 /O2 /MT /EHsc /LD ..\native\renderer.cpp gdiplus.lib /link /OUT:renderer.dll
if errorlevel 1 exit /b 1
cl /nologo /utf-8 /std:c++17 /O2 /MT /EHsc ..\native\probe.cpp /Fe:probe.exe
exit /b %errorlevel%
