@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

set "VENV_DIR=%~dp0.venv"
if not defined EXTRACTION_HOST set "EXTRACTION_HOST=127.0.0.1"
if not defined EXTRACTION_PORT set "EXTRACTION_PORT=5000"
set "APP_URL=http://%EXTRACTION_HOST%:%EXTRACTION_PORT%"

if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo Creating virtual environment in "%VENV_DIR%"...
    python -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo Failed to create virtual environment. Ensure Python 3.12+ is installed and on PATH.
        pause
        exit /b 1
    )
)

call "%VENV_DIR%\Scripts\activate.bat"

python -c "import pymupdf, flask, easyocr, docx, pptx, openpyxl, xlrd, bs4, faster_whisper" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies from requirements.txt...
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    if errorlevel 1 (
        echo Failed to install dependencies.
        pause
        exit /b 1
    )
)

echo Opening UI at %APP_URL%...
start "" "%APP_URL%"

echo Launching Document Extraction Studio...
python -m src.document_extraction.app
endlocal
