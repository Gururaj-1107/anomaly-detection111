#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════
#  SentinelAI — Mac / Linux Auto-Setup Script
#  Python 3.13 Compatible
#  Usage: bash SETUP_MAC_LINUX.sh
# ═══════════════════════════════════════════════════════════════

set -e   # Exit on first error

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'  # No Color

echo ""
echo -e "${CYAN}${BOLD}"
echo " ╔══════════════════════════════════════════════════════╗"
echo " ║     SentinelAI — Auto Setup for Python 3.13         ║"
echo " ║     Mac / Linux Setup Script                        ║"
echo " ╚══════════════════════════════════════════════════════╝"
echo -e "${NC}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── STEP 1: Check Python 3.13 ─────────────────────────────────
echo -e "${BOLD}[1/6] Checking Python version...${NC}"

# Try to find python3.13 specifically, fall back to python3/python
if command -v python3.13 &>/dev/null; then
    PYTHON=python3.13
elif command -v python3 &>/dev/null; then
    PYTHON=python3
elif command -v python &>/dev/null; then
    PYTHON=python
else
    echo -e "${RED}ERROR: Python not found!${NC}"
    echo "Install Python 3.13 from https://www.python.org/downloads/"
    exit 1
fi

PYVER=$($PYTHON --version 2>&1 | awk '{print $2}')
echo -e "  Found: Python $PYVER (using '$PYTHON' command)"

# Check major.minor
PY_MAJOR=$(echo "$PYVER" | cut -d. -f1)
PY_MINOR=$(echo "$PYVER" | cut -d. -f2)

if [ "$PY_MAJOR" -lt 3 ] || ([ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 11 ]); then
    echo -e "${RED}ERROR: Python 3.11 or newer is required. You have $PYVER${NC}"
    echo ""
    echo "Install Python 3.13:"
    echo "  Mac:   brew install python@3.13"
    echo "  Ubuntu/Debian: sudo apt install python3.13 python3.13-venv"
    echo "  Or download from: https://www.python.org/downloads/"
    exit 1
fi

if [ "$PY_MINOR" -lt 13 ]; then
    echo -e "${YELLOW}WARNING: You have Python $PYVER. Ideally Python 3.13 is used.${NC}"
    echo -e "${YELLOW}The pinned packages in requirements.txt support Python 3.11-3.13.${NC}"
    read -rp "Continue with Python $PYVER? (y/n): " CONTINUE
    if [[ "$CONTINUE" != "y" && "$CONTINUE" != "Y" ]]; then
        echo "Exiting. Install Python 3.13 and re-run."
        exit 1
    fi
fi

echo -e "${GREEN}  Python version OK.${NC}"

# ── STEP 2: Set up backend virtual environment ─────────────────
echo ""
echo -e "${BOLD}[2/6] Setting up Backend virtual environment...${NC}"
cd "$SCRIPT_DIR/backend"

if [ -d "venv" ]; then
    echo "  Existing venv found — removing for clean install..."
    rm -rf venv
fi

$PYTHON -m venv venv
echo -e "${GREEN}  Virtual environment created.${NC}"

# ── STEP 3: Activate and upgrade pip ──────────────────────────
echo ""
echo -e "${BOLD}[3/6] Activating venv and upgrading pip...${NC}"
# shellcheck disable=SC1091
source venv/bin/activate

python -m pip install --upgrade pip setuptools wheel
echo -e "${GREEN}  pip upgraded.${NC}"

# ── STEP 4: Install PyTorch (CPU) ─────────────────────────────
echo ""
echo -e "${BOLD}[4/6] Installing PyTorch 2.5.1 (CPU build)...${NC}"
echo "  This may take 3-8 minutes depending on internet speed..."

# Detect OS for correct PyTorch index
OS_TYPE=$(uname -s)
if [ "$OS_TYPE" = "Darwin" ]; then
    # Mac — PyTorch uses standard PyPI for CPU on Mac
    echo "  Detected: macOS"
    pip install torch==2.5.1 torchvision==0.20.1 || {
        echo -e "${YELLOW}  PyPI install failed, trying alternate method...${NC}"
        pip install torch torchvision
    }
else
    # Linux — use CPU wheel index
    echo "  Detected: Linux"
    pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu || {
        echo -e "${YELLOW}  CDN install failed, trying PyPI...${NC}"
        pip install torch==2.5.1 torchvision==0.20.1
    }
fi
echo -e "${GREEN}  PyTorch installed.${NC}"

# ── STEP 5: Install all dependencies ─────────────────────────
echo ""
echo -e "${BOLD}[5/6] Installing all dependencies from requirements.txt...${NC}"
echo "  This may take 3-5 minutes..."

# Try full install first
if ! pip install -r requirements.txt; then
    echo -e "${YELLOW}  Full install had issues. Trying shap binary-only fallback...${NC}"
    pip install shap==0.46.0 --only-binary :all: || pip install shap --only-binary :all:

    # Install everything else without shap
    pip install \
        fastapi==0.115.6 "uvicorn[standard]==0.32.1" websockets==13.1 \
        pydantic==2.10.3 pydantic-settings==2.6.1 python-multipart==0.0.18 \
        httpx==0.28.1 aiofiles==24.1.0 requests==2.32.3 \
        numpy==2.2.0 pandas==2.2.3 scipy==1.14.1 \
        scikit-learn==1.6.0 joblib==1.4.2 statsmodels==0.14.4 \
        matplotlib==3.10.0 google-generativeai==0.8.3 groq==0.13.0 \
        python-dotenv==1.0.1
fi

echo -e "${GREEN}  All dependencies installed.${NC}"

# ── STEP 6: Create folders ────────────────────────────────────
echo ""
echo -e "${BOLD}[6/6] Creating required directories...${NC}"
mkdir -p data models/saved
echo -e "${GREEN}  Directories ready.${NC}"

# ── Done ──────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}${BOLD}"
echo " ╔══════════════════════════════════════════════════════╗"
echo " ║  ✅ Backend setup COMPLETE!                         ║"
echo " ╠══════════════════════════════════════════════════════╣"
echo " ║  TO START THE BACKEND:                              ║"
echo " ║    cd backend                                       ║"
echo " ║    source venv/bin/activate                         ║"
echo " ║    python main.py                                   ║"
echo " ║    Open: http://localhost:8000/health               ║"
echo " ╚══════════════════════════════════════════════════════╝"
echo -e "${NC}"
echo "Next: Set up the frontend — see SETUP_GUIDE.txt Step 5"
