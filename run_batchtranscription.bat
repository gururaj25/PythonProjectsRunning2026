@echo off
setlocal

title Multilingual Audio Transcription

cd /d "%~dp0"

echo ==========================================
echo Multilingual Audio Transcription Pipeline
echo ==========================================
echo.

echo Activating audiotranscription environment...
call conda activate audiotranscription

if errorlevel 1 (
    echo.
    echo ERROR: Could not activate audiotranscription environment.
    echo.
    pause
    exit /b 1
)

set PYTHONNOUSERSITE=1
set PYTHONPATH=

echo Python:
where python
python --version

echo.
echo Faster-Whisper / PyAV:
python -c "import faster_whisper,av; print('Faster-Whisper:', faster_whisper.__version__); print('PyAV:', av.__version__)"

echo.
echo ==========================================
echo Starting transcription...
echo ==========================================
echo.

python audio_transcriber.py

echo.
echo ==========================================
echo Processing completed.
echo ==========================================
echo.

pause
endlocal