@echo off
setlocal
pushd "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Primero ejecuta Instalar.bat.
    pause
    popd
    exit /b 1
)
".venv\Scripts\python.exe" run.py --check
".venv\Scripts\python.exe" -m unittest discover -s tests -v
pause
popd
