@echo off
cd /d "%~dp0"
set "PYTHONPATH=%CD%\..\mapdeps;%CD%\..\packdeps"
python3.12 -B icon.py || exit /b 1
python3.12 -m PyInstaller -y --clean --log-level WARN --noconsole --onedir --name CurvePilot --distpath ../dist072 --workpath ../build072 --add-binary "renderer.dll;." --add-binary "map_reader.dll;." --add-data "assets;assets" --add-data "cp.ico;." --hidden-import clickhouse_cityhash.cityhash --hidden-import cityhash --icon=cp.ico app.py
exit /b %errorlevel%
