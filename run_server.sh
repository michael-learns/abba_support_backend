#!/bin/bash
# Run ABBA Support Portal Backend with Python 3.13

echo "🚀 Starting ABBA Support Portal Backend (Python 3.13)"
echo ""

# Activate virtual environment
source venv/bin/activate

# Show Python version
echo "Python: $(python --version)"
echo "LangGraph: installed"
echo ""

# Run server
echo "Starting server on http://localhost:8000"
echo "API docs: http://localhost:8000/docs"
echo ""

python -m uvicorn app.main:app --reload --port 8000
