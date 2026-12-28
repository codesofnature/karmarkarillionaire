@echo off
title Karmarkarillionaire - close this window to stop the game
cd /d "%~dp0.."
python -c "import streamlit" 2>nul || python -m pip install -r code\requirements.txt
python code\launch.py
if errorlevel 1 pause
