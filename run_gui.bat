@echo off
title Auto Comic Translator - API & Quota Monitor GUI
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================================
echo   Auto Comic Translator - API & Quota Health Monitor
echo ========================================================
echo.

if exist ".venv\Scripts\python.exe" (
    echo Menggunakan Virtual Environment: .venv
    ".venv\Scripts\python.exe" gui.py
) else (
    echo Virtual environment tidak ditemukan, menggunakan python sistem...
    python gui.py
)

pause
