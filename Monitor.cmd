@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
    py -3.13 -m venv .venv || py -3.12 -m venv .venv || python -m venv .venv || goto error
)
if /I "%~1"=="--crypto" goto crypto
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r market_monitor\requirements.txt || goto error
if /I "%~1"=="--offline" goto offline
".venv\Scripts\python.exe" -m market_monitor.monitor --serve || goto error
exit /b 0
:offline
".venv\Scripts\python.exe" -m market_monitor.monitor --offline
exit /b %errorlevel%
:crypto
echo Badanie portfeli BTC, ETH i SOL. Tylko symulacja. Pierwszy odczyt moze potrwac kilka minut.
".venv\Scripts\python.exe" -m market_monitor.crypto_copy --watch
exit /b %errorlevel%
:error
echo Sprawdz instalacje Python 3.13 lub 3.12 oraz polaczenie z internetem.
if not defined CI pause
exit /b 1
