#!/bin/bash
# Python 3.13 Virtual Environment Setup for ABBA Support Portal

set -e

echo "=================================================="
echo "Python 3.13 Setup for ABBA Support Portal"
echo "=================================================="
echo ""

# Check if venv exists
if [ ! -d "venv-py313" ]; then
    echo "❌ Error: venv-py313 doesn't exist yet"
    echo "Creating it now..."
    /opt/homebrew/bin/python3 -m venv venv-py313
fi

echo "✅ Activating venv-py313 environment..."
source venv-py313/bin/activate

echo ""
echo "📦 Installing dependencies from requirements.txt..."
pip install -r requirements.txt

echo ""
echo "🧪 Verifying installation..."
echo "Python version: $(python --version)"
echo "LangGraph: $(python -c 'import langgraph; print(langgraph.__version__)' 2>/dev/null || echo 'Not installed')"
echo "Anthropic: $(python -c 'import anthropic; print(anthropic.__version__)' 2>/dev/null || echo 'Not installed')"
echo ""

echo "✅ Setup complete!"
echo ""
echo "To use this environment:"
echo "  source venv-py313/bin/activate"
echo "  uvicorn app.main:app --reload --port 8000"
echo ""
