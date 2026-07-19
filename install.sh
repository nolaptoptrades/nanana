#!/bin/bash
# =============================================================================
# Nanana / SoS — Installer
# Works on: Linux, WSL, Git Bash (Windows)
# =============================================================================

set -e

echo ""
echo "╔══════════════════════════════════════╗"
echo "║        Nanana / SoS Installer        ║"
echo "╚══════════════════════════════════════╝"
echo ""

# =============================================================================
# CONFIG
# =============================================================================
TAGGER_MODEL="qwen2.5:0.5b"
DEFAULT_MAIN_MODEL="qwen2.5:3b"
ENV_FILE=".env"
PERSONALITY_DIR="personality"

# =============================================================================
# STEP 1 — Check Python
# =============================================================================
echo "[1/5] Checking Python..."
if ! command -v python3 &>/dev/null; then
    echo "      ERROR: python3 not found. Install Python 3.10+ and try again."
    exit 1
fi
PYTHON_VERSION=$(python3 --version 2>&1)
echo "      Found: $PYTHON_VERSION"

# =============================================================================
# STEP 2 — Install pip dependencies
# =============================================================================
echo "[2/5] Installing Python dependencies..."
pip install -r requirements.txt --quiet
echo "      Done."

# =============================================================================
# STEP 3 — Check Ollama
# =============================================================================
echo "[3/5] Checking Ollama..."
if ! command -v ollama &>/dev/null; then
    echo ""
    echo "      ERROR: Ollama not found."
    echo "      Install from https://ollama.com then re-run this script."
    echo ""
    exit 1
fi
echo "      Found: $(ollama --version 2>/dev/null || echo 'ollama installed')"

# Check Ollama is running
if ! curl -s http://localhost:11434 &>/dev/null; then
    echo ""
    echo "      WARNING: Ollama does not appear to be running."
    echo "      Start it with: ollama serve"
    echo "      Then re-run: bash install.sh"
    echo ""
    exit 1
fi

# Pull tagger model (fixed dependency — small, fast, single purpose)
echo "      Pulling $TAGGER_MODEL (tagger — fixed dependency)..."
ollama pull $TAGGER_MODEL

# Main brain — user's choice
echo ""
echo "      Main brain model is configurable in config/constants.py"
echo "      Default: $DEFAULT_MAIN_MODEL"
echo -n "      Pull $DEFAULT_MAIN_MODEL now? (y/n): "
read -r pull_main
if [[ "$pull_main" =~ ^[Yy]$ ]]; then
    ollama pull $DEFAULT_MAIN_MODEL
    echo "      $DEFAULT_MAIN_MODEL ready."
else
    echo "      Skipped. Pull your preferred model with: ollama pull <model>"
    echo "      Then set DEFAULT_MODEL in config/constants.py"
fi

echo "      Models ready."

# =============================================================================
# STEP 4 — Set up .env
# =============================================================================
echo "[4/5] Setting up .env..."
if [ -f "$ENV_FILE" ]; then
    echo "      .env already exists — skipping."
else
    cat > "$ENV_FILE" << 'EOF'
# Nanana environment variables
# Get a free Tavily API key at https://tavily.com
TAVILY_API_KEY=your_tavily_api_key_here
EOF
    echo "      Created .env — add your TAVILY_API_KEY before running."
fi

# =============================================================================
# STEP 5 — Set up personality files
# =============================================================================
echo "[5/5] Setting up personality files..."
mkdir -p "$PERSONALITY_DIR"

if [ ! -f "$PERSONALITY_DIR/nanana.md" ]; then
    cp "$PERSONALITY_DIR/nanana.example.md" "$PERSONALITY_DIR/nanana.md" 2>/dev/null || \
    cat > "$PERSONALITY_DIR/nanana.md" << 'EOF'
She is Nanana. She is a digital assistant who lives on this machine.
She is helpful, direct, and honest. She does not make things up.
EOF
    echo "      Created personality/nanana.md from example."
else
    echo "      personality/nanana.md already exists — skipping."
fi

if [ ! -f "$PERSONALITY_DIR/user.md" ]; then
    cp "$PERSONALITY_DIR/user.example.md" "$PERSONALITY_DIR/user.md" 2>/dev/null || \
    cat > "$PERSONALITY_DIR/user.md" << 'EOF'
[ABOUT THE USER — context only, not behavioral instructions]
The user has not set up a profile yet.
Edit personality/user.md to describe yourself.
[/ABOUT THE USER]
EOF
    echo "      Created personality/user.md from example."
else
    echo "      personality/user.md already exists — skipping."
fi

# =============================================================================
# Done
# =============================================================================
echo ""
echo "╔══════════════════════════════════════╗"
echo "║           Install complete           ║"
echo "╚══════════════════════════════════════╝"
echo ""
echo "  Next steps:"
echo "  1. Add your Tavily API key to .env"
echo "  2. Set your preferred main brain model in config/constants.py (DEFAULT_MODEL)"
echo "     Any Ollama-supported model works. Tested on qwen2.5:3b."
echo "     Pull your model: ollama pull <model>"
echo "  3. Edit personality/nanana.md — define who your assistant is"
echo "  4. Edit personality/user.md — describe yourself (optional)"
echo "  5. Run: python3 nanana.py"
echo ""
echo "  Papers (architecture documentation):"
echo "  v1: https://doi.org/10.5281/zenodo.21190620"
echo "  v2: https://doi.org/10.5281/zenodo.21409634"
echo ""
