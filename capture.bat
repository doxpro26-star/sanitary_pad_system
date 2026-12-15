@echo off
REM ============================================
REM Secure Webcam Face Capture
REM Runs OFFLINE - no web server, no network
REM ============================================

echo.
echo ============================================
echo  SECURE WEBCAM FACE CAPTURE
echo ============================================
echo.
echo This runs COMPLETELY OFFLINE
echo No web server, no network communication
echo Images saved locally to training_faces\
echo.

REM Check virtual environment
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

call venv\Scripts\activate.bat

echo Installing dependencies...
pip install -q -r requirements.txt

echo.
echo Choose option:
echo.
echo   1. Capture new student (interactive)
echo   2. Capture new student (command line args)
echo   3. List captured students
echo   4. Remove student data
echo   5. Capture AND train model
echo.

set /p choice="Enter choice [1-5]: "

if "%choice%"=="1" (
    python capture_faces.py
) else if "%choice%"=="2" (
    set /p sid="Student ID (e.g., STU001): "
    set /p sname="Student Name: "
    set /p scount="Number of images [50]: "
    if "%scount%"=="" set scount=50
    python capture_faces.py --id "%sid%" --name "%sname%" --count %scount%
) else if "%choice%"=="3" (
    python capture_faces.py --list
) else if "%choice%"=="4" (
    set /p sid="Student ID to remove: "
    python capture_faces.py --remove "%sid%"
) else if "%choice%"=="5" (
    set /p sid="Student ID (e.g., STU001): "
    set /p sname="Student Name: "
    set /p scount="Number of images [50]: "
    if "%scount%"=="" set scount=50
    python capture_faces.py --id "%sid%" --name "%sname%" --count %scount% --train
) else (
    echo Invalid choice.
)

echo.
pause