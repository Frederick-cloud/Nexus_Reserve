@echo off
set ASSET_HOST=0.0.0.0
set ASSET_PORT=3000
set ASSET_QR_MODE=hostname
cd /d "%~dp0"
python server.py
