@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
set "PYTHONPATH=%CD%\..\mapdeps;%CD%\..\packdeps;%PYTHONPATH%"
call scripts\compile.cmd || exit /b 1
python3.12 -B scripts\icon.py || exit /b 1
python3.12 -m PyInstaller -y --clean --log-level WARN --noconsole --onedir --name CurvePilot ^
  --distpath build\dist --workpath build\temp --specpath build ^
  --add-binary "%CD%\build\renderer.dll;." --add-binary "%CD%\native\bin\map_reader.dll;." ^
  --add-data "%CD%\assets;assets" --add-data "%CD%\build\cp.ico;." ^
  --hidden-import clickhouse_cityhash.cityhash --hidden-import cityhash ^
  --icon="%CD%\build\cp.ico" src\app.py
if errorlevel 1 exit /b 1
python3.12 -B scripts\package_docs.py
exit /b %errorlevel%
