@echo off
cd /d "%~dp0"
if not exist "paper-trading\forward" mkdir "paper-trading\forward"
echo STOP> "paper-trading\forward\STOP"
echo Monitor lokalny wstrzymany.
pause
