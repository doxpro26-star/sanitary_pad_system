@echo off
REM ============================================
REM Student Face Detection - Training Script
REM Run this BEFORE starting the Flask app
REM ============================================

echo.
echo ============================================
echo  Student Face Detection - Model Training
echo ============================================
echo.

REM Check if virtual environment exists
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
call venv\Scripts\activate.bat

REM Install/update dependencies
echo Installing dependencies...
pip install -q -r requirements.txt

echo.
echo Choose training method:
echo.
echo   1. Train from students.json database (students added via UI)
echo   2. Train from folder of images (organized by student ID)
echo   3. List current trained labels
echo   4. Reset/clear trained model
echo.

set /p choice="Enter choice [1-4]: "

if "%choice%"=="1" (
    echo.
    echo Training from database...
    python train_faces.py
) else if "%choice%"=="2" (
    echo.
    set /p datadir="Enter path to training data folder: "
    python train_faces.py --data-dir "%datadir%"
) else if "%choice%"=="3" (
    echo.
    python train_faces.py --list
) else if "%choice%"=="4" (
    echo.
    python train_faces.py --reset
) else (
    echo Invalid choice.
)

echo.
pause