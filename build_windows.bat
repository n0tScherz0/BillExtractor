@echo off
setlocal enabledelayedexpansion
title Build Bill Studio for Windows

echo ============================================
echo   Building Bill Studio (.exe) for Windows
echo ============================================
echo.

where python >nul 2>&1 || (
    echo [ERROR] Python 3.10+ is required on the build machine.
    exit /b 1
)
where npm >nul 2>&1 || (
    echo [ERROR] Node.js 18+ is required on the build machine.
    exit /b 1
)

echo [1/4] Building React UI...
pushd web
call npm install
call npm run build || exit /b 1
popd

echo.
echo [2/4] Preparing Python build environment...
if not exist .venv-build (
    python -m venv .venv-build
)
.venv-build\Scripts\python.exe -m pip install --upgrade pip
.venv-build\Scripts\python.exe -m pip install -r requirements-desktop.txt || exit /b 1

echo.
echo [3/4] Packaging BillStudio.exe with PyInstaller...
.venv-build\Scripts\pyinstaller.exe bill_studio.spec --clean --noconfirm || exit /b 1

echo.
echo [4/4] Done!
echo Your standalone application is ready at:
echo   dist\BillStudio.exe
echo.
echo Share BillStudio.exe with users. They just double-click it to run!
echo Extracted data and Excel files are saved next to the .exe.
pause
