#!/bin/bash
# setup.sh — Linux/Mac setup script
# Run once after cloning: bash setup.sh

set -e

echo -e "\n\033[36m[1/3] Creating virtual environment...\033[0m"
python3 -m venv .venv

echo -e "\033[36m[2/3] Installing dependencies...\033[0m"
.venv/bin/pip install --upgrade pip --quiet
.venv/bin/pip install -r requirements.txt

echo -e "\033[32m[3/3] Done! Activate your venv with:\033[0m"
echo -e "\033[33m      source .venv/bin/activate\n\033[0m"
