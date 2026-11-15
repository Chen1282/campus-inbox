@echo off
chcp 65001 >nul
set PYTHONUTF8=1
pushd "%~dp0"
python scripts/configure_ai.py
pause
popd
