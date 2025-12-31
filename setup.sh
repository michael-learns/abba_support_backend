#!/bin/bash

# ABBA Support Portal - Backend Setup Script
echo "🚀 Setting up ABBA Support Portal Backend..."

# Create virtual environment
echo "📦 Creating Python virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "✅ Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "📥 Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Make sure you've edited backend/.env with your Supabase credentials"
echo "2. Run the backend: uvicorn app.main:app --reload"
echo ""
echo "API will be available at: http://localhost:8000"
echo "API docs: http://localhost:8000/api/docs"
