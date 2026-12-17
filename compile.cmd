@echo off
cd /d "%~dp0"
call "C:\Program Files\Microsoft Visual Studio\2022\Professional\VC\Auxiliary\Build\vcvars64.bat" >nul
cl /nologo /utf-8 /std:c++17 /O2 /MT /EHsc /LD native\renderer.cpp gdiplus.lib /link /OUT:renderer.dll
if errorlevel 1 exit /b 1
cl /nologo /utf-8 /std:c++17 /O2 /MT /EHsc native\probe.cpp /Fe:probe.exe
