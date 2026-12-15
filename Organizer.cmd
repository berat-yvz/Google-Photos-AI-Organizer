@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -X utf8 desktop.py
) else (
  if not exist ".desktop\Scripts\python.exe" py -3 -m venv .desktop
  if errorlevel 1 goto failed
  if not exist ".desktop\ready" ".desktop\Scripts\python.exe" -X utf8 -m pip install --disable-pip-version-check -r requirements.txt
  if errorlevel 1 goto failed
  echo ready>".desktop\ready"
  ".desktop\Scripts\python.exe" -X utf8 desktop.py
)
if not errorlevel 1 exit /b 0
:failed
echo Organizer could not start. Check Python 3.11+ and dependencies.
pause
exit /b 1
