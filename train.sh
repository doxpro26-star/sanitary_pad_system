#!/bin/bash
# ============================================
# Student Face Detection - Training Script
# Run this BEFORE starting the Flask app
# ============================================

set -e

echo ""
echo "============================================"
echo "  Student Face Detection - Model Training"
echo "============================================"
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install/update dependencies
echo "Installing dependencies..."
pip install -q -r requirements.txt

echo ""
echo "Choose training method:"
echo ""
echo "  1. Train from students.json database (students added via UI)"
echo "  2. Train from folder of images (organized by student ID)"
echo "  3. List current trained labels"
echo "  4. Reset/clear trained model"
echo ""

read -p "Enter choice [1-4]: " choice

case $choice in
    1)
        echo ""
        echo "Training from database..."
        python train_faces.py
        ;;
    2)
        echo ""
        read -p "Enter path to training data folder: " datadir
        python train_faces.py --data-dir "$datadir"
        ;;
    3)
        echo ""
        python train_faces.py --list
        ;;
    4)
        echo ""
        python train_faces.py --reset
        ;;
    *)
        echo "Invalid choice."
        exit 1
        ;;
esac

echo ""
read -p "Press Enter to continue..."