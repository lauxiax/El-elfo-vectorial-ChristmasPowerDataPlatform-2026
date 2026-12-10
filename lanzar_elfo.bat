@echo off
setlocal
pushd "%~dp0"

echo EL ELFO VECTORIAL
echo.
set "ELFO_PYTHON=%CD%\.venv\Scripts\python.exe"
if not exist "%ELFO_PYTHON%" set "ELFO_PYTHON=python"
"%ELFO_PYTHON%" --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python no esta disponible en PATH.
    pause
    popd
    exit /b 1
)

"%ELFO_PYTHON%" -c "import pyodbc" >nul 2>&1
if errorlevel 1 (
    echo ERROR: falta pyodbc. Consulta la seccion de instalacion en README.md.
    pause
    popd
    exit /b 1
)

echo SQL Server: configuracion en web\config\app.ini (ELFO_CONN tiene prioridad).
echo Abre http://127.0.0.1:8000 y pulsa Ctrl+C para detener.
echo.
powershell -NoProfile -Command "if (-not $env:ELFO_OPENAI_KEY) { $env:ELFO_OPENAI_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Pega SOLO tu clave de OpenAI, sin comandos ni comillas' -AsSecureString)).Password }; if (-not $env:ELFO_OPENAI_KEY) { Write-Error 'Falta la clave de OpenAI'; exit 1 }; & $env:ELFO_PYTHON 'web\elfo_app.py'; exit $LASTEXITCODE"
if errorlevel 1 (
    echo.
    echo El servidor no pudo iniciarse o se detuvo con un error.
    pause
    popd
    exit /b 1
)
popd
