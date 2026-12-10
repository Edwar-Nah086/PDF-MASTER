@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
echo.
echo ====================================================
echo  PDF MASTER - Instalacion local
echo ====================================================
echo.
if exist ".venv\Scripts\python.exe" goto :packages
where py >nul 2>&1
if not errorlevel 1 (
    py -3 -m venv .venv
) else (
    where python >nul 2>&1
    if errorlevel 1 goto :no_python
    python -m venv .venv
)
if errorlevel 1 goto :failed

:packages
if exist "wheels\*.whl" (
    echo Instalando desde paquetes locales, sin Internet...
    ".venv\Scripts\python.exe" -m pip install --no-index --find-links wheels -r requirements.txt
) else (
    echo Descargando dependencias de Python. Solo es necesario una vez.
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" run.py --check
if errorlevel 1 goto :failed
echo.
echo Listo. Abre Abrir-PDF-Master.bat.
echo Para OCR instala Tesseract y los idiomas deseados segun README.md.
echo.
pause
popd
exit /b 0

:no_python
echo Python 3 no esta instalado o no se encontro en PATH.
echo Descargalo desde https://www.python.org/downloads/windows/
goto :failed

:failed
echo.
echo La instalacion no se completo. Revisa el mensaje anterior.
pause
popd
exit /b 1
