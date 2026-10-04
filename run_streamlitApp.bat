```bat
@echo off
setlocal

title Audio Transcription - Streamlit Application

set "PROJECT_DIR=%~dp0"
set "ENV_NAME=audiotranscription"

echo ============================================================
echo       AUDIO TRANSCRIPTION APPLICATION
echo ============================================================
echo.
echo Project:
echo %PROJECT_DIR%
echo.
echo Conda environment:
echo %ENV_NAME%
echo.

REM ------------------------------------------------------------
REM Locate Conda
REM ------------------------------------------------------------

for /f "delims=" %%A in ('where conda.bat 2^>nul') do (
    set "CONDA_BAT=%%A"
    goto :conda_found
)

echo ERROR: conda.bat not found.
echo.
pause
exit /b 1

:conda_found

REM ------------------------------------------------------------
REM Activate environment
REM ------------------------------------------------------------

call "%CONDA_BAT%" activate "%ENV_NAME%"

if errorlevel 1 (
    echo ERROR: Could not activate Conda environment.
    echo.
    pause
    exit /b 1
)

echo Active environment:
echo %CONDA_DEFAULT_ENV%
echo.

if /I not "%CONDA_DEFAULT_ENV%"=="%ENV_NAME%" (
    echo ERROR: Wrong Conda environment.
    echo.
    pause
    exit /b 1
)

REM ------------------------------------------------------------
REM Prevent user-site package contamination
REM ------------------------------------------------------------

set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="

REM ------------------------------------------------------------
REM Verify Python / packages
REM ------------------------------------------------------------

python -c "import sys,faster_whisper,av; print('Python:',sys.version.split()[0]); print('Python executable:',sys.executable); print('Faster-Whisper:',faster_whisper.__version__); print('PyAV:',av.__version__)"

if errorlevel 1 (
    echo.
    echo ERROR: Required Python packages are unavailable.
    echo.
    pause
    exit /b 1
)

echo.

REM ------------------------------------------------------------
REM Check application
REM ------------------------------------------------------------

if not exist "%PROJECT_DIR%app.py" (
    echo ERROR: app.py not found.
    echo.
    pause
    exit /b 1
)

REM ------------------------------------------------------------
REM Start Streamlit
REM ------------------------------------------------------------

echo ============================================================
echo       STARTING STREAMLIT
echo ============================================================
echo.
echo Open this address in your browser:
echo.
echo http://localhost:8501
echo.
echo Close this window or press Ctrl+C to stop the application.
echo ============================================================
echo.

cd /d "%PROJECT_DIR%"

python -m streamlit run app.py

endlocal
```
