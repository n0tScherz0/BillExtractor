@echo off
setlocal
cd /d "%~dp0"

echo Building Vite frontend (ui\dist)...
pushd ui
if exist "package-lock.json" (
    call npm ci
) else (
    call npm install
)
if errorlevel 1 (
    popd
    exit /b 1
)
call npm run build
if errorlevel 1 (
    popd
    exit /b 1
)
popd

if not exist "venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    python -m venv venv
    if errorlevel 1 exit /b 1
)

echo Installing Python dependencies...
venv\Scripts\python.exe -m pip install --upgrade pip
venv\Scripts\pip.exe install -r requirements.txt pywebview pyinstaller
if errorlevel 1 exit /b 1

echo Building Windows executable...
venv\Scripts\pyinstaller.exe --clean --noconfirm SolarGridBillOps.spec
if errorlevel 1 exit /b 1

echo.
echo ============================================
echo  Build complete: dist\SolarGridBillOps.exe
echo ============================================
pause
