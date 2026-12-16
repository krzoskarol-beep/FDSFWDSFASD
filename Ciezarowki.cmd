@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
    py -3.13 -m venv .venv || py -3.12 -m venv .venv || python -m venv .venv || goto error
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r truck_monitor\requirements.txt || goto error
".venv\Scripts\python.exe" -m truck_monitor --dane truck_monitor\dane-lokalne %* || goto error
start "" "truck_monitor\dane-lokalne\oferty.csv"
start "" notepad "truck_monitor\dane-lokalne\RAPORT.md"
exit /b 0
:error
echo Sprawdz instalacje Python 3.13 lub 3.12 oraz polaczenie z internetem.
if not defined CI pause
exit /b 1
