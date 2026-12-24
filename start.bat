@echo off
cd /d "%~dp0"
if exist "C:\Users\Varia\.dsh\bili-duty\.venv\Scripts\python.exe" (
  "C:\Users\Varia\.dsh\bili-duty\.venv\Scripts\python.exe" server.py
) else (
  python server.py || py -3 server.py
)
pause
