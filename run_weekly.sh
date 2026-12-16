#!/bin/zsh
# Mise à jour hebdomadaire du screener S&P 500 + STOXX 600
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"
mkdir -p data
"$DIR/.venv/bin/python" -W ignore update_data.py --single-file >> data/weekly.log 2>&1
