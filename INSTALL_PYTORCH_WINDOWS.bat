@echo off
REM ═══════════════════════════════════════════════════════════
REM  SentinelAI — PyTorch Installer for Python 3.13 / Windows
REM  Run this AFTER activating your venv:
REM    venv\Scripts\activate
REM    then double-click or run this .bat
REM ═══════════════════════════════════════════════════════════

echo.
echo  Installing PyTorch (CPU) for Python 3.13 on Windows...
echo  This will download ~300-600 MB. Please wait.
echo.

REM The PyTorch CDN only has these versions for Python 3.13:
REM 2.6.0, 2.7.x, 2.8.x, 2.9.x, 2.10.x, 2.11.x
REM We use the earliest available: 2.6.0+cpu

pip install torch==2.6.0+cpu torchvision==0.21.0+cpu --index-url https://download.pytorch.org/whl/cpu

if errorlevel 1 (
    echo.
    echo  2.6.0 failed — trying latest available...
    pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
)

if errorlevel 1 (
    echo.
    echo  ERROR: PyTorch could not be installed from the CDN.
    echo  Try manually: visit https://pytorch.org/get-started/locally/
    echo  Select: Stable, Windows, Pip, Python, CPU
    echo  Copy and run the command shown on that page.
    pause
    exit /b 1
)

echo.
echo  PyTorch installed successfully!
echo  Now run: pip install -r requirements.txt
echo.
pause
