
@echo off
setlocal EnableExtensions EnableDelayedExpansion

title AudioTranscription V3.4 - Real MP3 Test

set "PROJECT_DIR=%~dp0"
set "ENV_NAME=audiotranscription"

set "EXPECTED_FW=1.2.1"
set "EXPECTED_AV=18.0.0"

set "OUTPUT_DIR=%PROJECT_DIR%Transcriptions"
set "ENV_CHECK_FILE=%PROJECT_DIR%Environment_V3.4_Check.txt"
set "SMOKE_LOG=%PROJECT_DIR%SmokeTest_V3.4.log"

cls

echo ============================================================
echo       AUDIO TRANSCRIPTION V3.4
echo       FINAL PYAV + REAL MP3 COMPATIBILITY TEST
echo ============================================================
echo.
echo Existing environment:
echo %ENV_NAME%
echo.
echo Faster-Whisper:
echo %EXPECTED_FW%
echo.
echo PyAV:
echo %EXPECTED_AV%
echo.

if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"

REM ============================================================
REM 1. LOCATE CONDA
REM ============================================================

echo ============================================================
echo [1/7] Locating Conda...
echo ============================================================
echo.

where conda >nul 2>&1

if errorlevel 1 (
    echo ERROR: Conda command not found.
    echo.
    pause
    exit /b 1
)

for /f "delims=" %%A in ('where conda.bat 2^>nul') do (
    set "CONDA_BAT=%%A"
    goto :conda_found
)

:conda_found

if not defined CONDA_BAT (
    echo ERROR: conda.bat not found.
    pause
    exit /b 1
)

echo Conda:
echo %CONDA_BAT%
echo.


REM ============================================================
REM 2. ACTIVATE ENVIRONMENT
REM ============================================================

echo ============================================================
echo [2/7] Activating existing environment...
echo ============================================================
echo.

call "%CONDA_BAT%" activate "%ENV_NAME%"

if errorlevel 1 (
    echo ERROR: Could not activate %ENV_NAME%
    pause
    exit /b 1
)

echo Active environment:
echo %CONDA_DEFAULT_ENV%
echo.

if /I not "%CONDA_DEFAULT_ENV%"=="%ENV_NAME%" (
    echo ERROR: Wrong Conda environment.
    pause
    exit /b 1
)


REM ============================================================
REM 3. ISOLATION
REM ============================================================

echo ============================================================
echo [3/7] Verifying environment isolation...
echo ============================================================
echo.

set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="

python -c "import sys,site; print('Python executable:',sys.executable); print('Python version:',sys.version); print('Conda environment:',__import__('os').environ.get('CONDA_DEFAULT_ENV')); print('User site enabled:',site.ENABLE_USER_SITE); print('User site:',site.getusersitepackages())" > "%ENV_CHECK_FILE%" 2>&1

type "%ENV_CHECK_FILE%"
echo.

findstr /I /C:"User site enabled: False" "%ENV_CHECK_FILE%" >nul

if errorlevel 1 (
    echo ERROR: Python user-site isolation failed.
    pause
    exit /b 1
)

echo Environment isolation PASSED.
echo.


REM ============================================================
REM 4. VERIFY PACKAGES
REM ============================================================

echo ============================================================
echo [4/7] Verifying package versions and paths...
echo ============================================================
echo.

python -c "import faster_whisper,av,ctranslate2,numpy,requests,tqdm,docx,streamlit; print('Faster-Whisper:',faster_whisper.__version__); print('Faster-Whisper path:',faster_whisper.__file__); print('PyAV:',av.__version__); print('PyAV path:',av.__file__); print('CTranslate2:',ctranslate2.__version__); print('CTranslate2 path:',ctranslate2.__file__); print('NumPy:',numpy.__version__); print('Requests:',requests.__version__); print('TQDM:',tqdm.__version__); print('python-docx:',docx.__version__); print('Streamlit:',streamlit.__version__)"

if errorlevel 1 (
    echo ERROR: Package import failed.
    pause
    exit /b 1
)

python -c "import faster_whisper,av; assert faster_whisper.__version__ == '%EXPECTED_FW%', 'Unexpected Faster-Whisper version'; assert av.__version__ == '%EXPECTED_AV%', 'Unexpected PyAV version'; print('Exact versions PASSED')"

if errorlevel 1 (
    echo ERROR: Exact version check failed.
    pause
    exit /b 1
)

echo.


REM ============================================================
REM 5. CHECK SMOKE TEST SCRIPT
REM ============================================================

echo ============================================================
echo [5/7] Checking V3.4 smoke-test script...
echo ============================================================
echo.

if not exist "%PROJECT_DIR%SmokeTest_V3_4.py" (
    echo ERROR:
    echo SmokeTest_V3_4.py was not found.
    echo.
    echo Expected:
    echo %PROJECT_DIR%SmokeTest_V3_4.py
    echo.
    pause
    exit /b 1
)

echo SmokeTest_V3_4.py found.
echo.


REM ============================================================
REM 6. RUN REAL MP3 TEST
REM ============================================================

echo ============================================================
echo [6/7] Running REAL MP3 PyAV + Faster-Whisper test...
echo ============================================================
echo.
echo This processes only the FIRST 60 SECONDS.
echo.

python "%PROJECT_DIR%SmokeTest_V3_4.py" > "%SMOKE_LOG%" 2>&1

set "TEST_RESULT=%ERRORLEVEL%"

type "%SMOKE_LOG%"

echo.

if not "%TEST_RESULT%"=="0" (
    echo ============================================================
    echo REAL MP3 TEST FAILED
    echo ============================================================
    echo.
    echo Full log:
    echo %SMOKE_LOG%
    echo.
    pause
    exit /b 1
)

findstr /I /C:"PYAV REAL MP3 TEST PASSED" "%SMOKE_LOG%" >nul

if errorlevel 1 (
    echo ERROR: PyAV success marker not found.
    pause
    exit /b 1
)

findstr /I /C:"REAL MP3 TRANSCRIPTION SUCCESS" "%SMOKE_LOG%" >nul

if errorlevel 1 (
    echo ERROR: Transcription success marker not found.
    pause
    exit /b 1
)


REM ============================================================
REM 7. SUCCESS
REM ============================================================

echo ============================================================
echo [7/7] V3.4 COMPATIBILITY TEST PASSED
echo ============================================================
echo.
echo PyAV:
echo %EXPECTED_AV%
echo.
echo Faster-Whisper:
echo %EXPECTED_FW%
echo.
echo REAL MP3:
echo PASSED
echo.
echo Transcription:
echo PASSED
echo.
echo Smoke-test output:
echo %OUTPUT_DIR%\_V3.4_SMOKE_TEST.txt
echo.
echo Detailed log:
echo %SMOKE_LOG%
echo.
echo ============================================================
echo       ENVIRONMENT IS READY FOR FULL APPLICATION
echo ============================================================
echo.

pause

endlocal
