@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 echo Install Python 3.10 or later from python.org first.
 pause
 exit /b 1
)
py -3 preserve.py %*
if "%~1"=="" pause
