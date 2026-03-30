@echo off
setlocal EnableDelayedExpansion

REM ═══════════════════════════════════════════════════════════
REM  SentinelAI — Windows Auto-Setup Script
REM  Python 3.13 Compatible
REM ═══════════════════════════════════════════════════════════

echo.
echo  ╔══════════════════════════════════════════════════════╗
echo  ║     SentinelAI — Auto Setup for Python 3.13         ║
echo  ║     Windows Setup Script                            ║
echo  ╚══════════════════════════════════════════════════════╝
echo.

REM ── STEP 1: Check Python version ──────────────────────────
echo [1/6] Checking Python version...
python --version > nul 2>&1
if errorlevel 1 (
    echo.
    echo  ERROR: Python not found!
    echo  Please install Python 3.13 from https://www.python.org/downloads/
    echo  During install: CHECK the box "Add Python to PATH"
    echo.
    pause
    exit /b 1
)

for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo  Found Python %PYVER%

REM Check if it's 3.13
echo %PYVER% | findstr /b "3.13" > nul
if errorlevel 1 (
    echo.
    echo  WARNING: You have Python %PYVER% but this project needs Python 3.13
    echo  Download Python 3.13 from: https://www.python.org/downloads/
    echo  Make sure to check "Add Python to PATH" during install.
    echo.
    echo  If you have multiple Python versions, try: py -3.13 --version
    echo.
    set /p CONTINUE="Continue anyway with %PYVER%? (y/n): "
    if /i "!CONTINUE!" neq "y" (
        echo Exiting. Please install Python 3.13 and re-run.
        pause
        exit /b 1
    )
)

REM ── STEP 2: Set up Backend virtual environment ────────────
echo.
echo [2/6] Setting up Backend virtual environment...
cd /d "%~dp0backend"

if exist "venv" (
    echo  Existing venv found — removing and recreating for clean install...
    rmdir /s /q venv
)

python -m venv venv
if errorlevel 1 (
    echo  ERROR: Could not create virtual environment.
    echo  Try: python -m pip install --upgrade pip virtualenv
    pause
    exit /b 1
)
echo  Virtual environment created.

REM ── STEP 3: Activate and upgrade pip ─────────────────────
echo.
echo [3/6] Activating venv and upgrading pip...
call venv\Scripts\activate.bat

python -m pip install --upgrade pip setuptools wheel
echo  pip upgraded.

REM ── STEP 4: Install PyTorch separately first ──────────────
echo.
echo [4/6] Installing PyTorch 2.5.1 (CPU build - works without NVIDIA GPU)...
echo  This may take 3-8 minutes depending on your internet speed...
pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu
if errorlevel 1 (
    echo.
    echo  WARNING: PyTorch install failed from PyTorch CDN.
    echo  Trying from PyPI instead...
    pip install torch==2.5.1 torchvision==0.20.1
    if errorlevel 1 (
        echo  ERROR: PyTorch could not be installed.
        echo  Visit https://pytorch.org/get-started/locally/ for manual install.
        pause
        exit /b 1
    )
)
echo  PyTorch installed.

REM ── STEP 5: Install all other dependencies ────────────────
echo.
echo [5/6] Installing remaining dependencies from requirements.txt...
echo  This may take 3-5 minutes...
pip install -r requirements.txt --no-deps-upgrade 2>nul
REM If above fails, install with full resolution
pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo  Some packages failed. Trying shap fallback (binary only)...
    pip install shap==0.46.0 --only-binary :all:
    echo  Retrying remaining packages...
    pip install fastapi==0.115.6 uvicorn[standard]==0.32.1 websockets==13.1 ^
        pydantic==2.10.3 pydantic-settings==2.6.1 python-multipart==0.0.18 ^
        httpx==0.28.1 aiofiles==24.1.0 requests==2.32.3 ^
        numpy==2.2.0 pandas==2.2.3 scipy==1.14.1 ^
        scikit-learn==1.6.0 joblib==1.4.2 statsmodels==0.14.4 ^
        matplotlib==3.10.0 google-generativeai==0.8.3 groq==0.13.0 ^
        python-dotenv==1.0.1
)

REM ── STEP 6: Create needed directories ─────────────────────
echo.
echo [6/6] Creating required directories...
if not exist "data" mkdir data
if not exist "models\saved" mkdir models\saved
echo  Directories ready.

REM ── Done ──────────────────────────────────────────────────
echo.
echo  ╔══════════════════════════════════════════════════════╗
echo  ║  ✅ Backend setup COMPLETE!                         ║
echo  ╠══════════════════════════════════════════════════════╣
echo  ║  TO START THE BACKEND:                              ║
echo  ║    1. Open a terminal in the "backend" folder       ║
echo  ║    2. Run: venv\Scripts\activate                    ║
echo  ║    3. Run: python main.py                           ║
echo  ║    4. Open: http://localhost:8000/health            ║
echo  ╚══════════════════════════════════════════════════════╝
echo.
echo  Now run SETUP_FRONTEND_WINDOWS.bat to set up the frontend.
echo.
pause
