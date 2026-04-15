#!/bin/bash
set -e

echo "Removing existing .venv..."
rm -rf .venv

echo "Creating fresh .venv..."
python3 -m venv .venv

echo "Activating .venv and installing dependencies..."
source .venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo "Installing Playwright browsers..."
playwright install chromium

echo "Environment ready. Activate with: source .venv/bin/activate"
