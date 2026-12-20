@echo off
setlocal
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

echo ==================================================
echo   SwachhChain 2.0 - Starting Backend ^& Frontend
echo ==================================================
echo.

if not exist "%ROOT%\backend\.env" (
  if exist "%ROOT%\backend\.env.example" (
    echo [Setup] Creating backend\.env from .env.example...
    copy /Y "%ROOT%\backend\.env.example" "%ROOT%\backend\.env" >nul
  )
)

if not exist "%ROOT%\backend\.venv\Scripts\python.exe" (
  echo [Setup] Creating Python virtual environment and installing backend dependencies...
  python -m venv "%ROOT%\backend\.venv"
  if errorlevel 1 (
    echo [Error] Python 3.10+ is required to create backend\.venv.
    pause
    exit /b 1
  )
  "%ROOT%\backend\.venv\Scripts\python.exe" -m pip install -r "%ROOT%\backend\requirements.txt"
  if errorlevel 1 (
    echo [Error] Failed to install backend Python dependencies.
    pause
    exit /b 1
  )
  if exist "%ROOT%\backend\requirements-taco.txt" (
    "%ROOT%\backend\.venv\Scripts\python.exe" -m pip install -r "%ROOT%\backend\requirements-taco.txt"
  )
)

if not exist "%ROOT%\frontend\node_modules" (
  echo [Setup] Installing frontend npm packages...
  pushd "%ROOT%\frontend"
  call npm install
  if errorlevel 1 (
    popd
    echo [Error] Failed to install frontend dependencies.
    pause
    exit /b 1
  )
  popd
)

set "LAN_IP="
for /f "usebackq delims=" %%I in (`powershell -NoProfile -Command "try { $r = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction Stop | Sort-Object RouteMetric | Select-Object -First 1; (Get-NetIPAddress -InterfaceIndex $r.InterfaceIndex -AddressFamily IPv4 -ErrorAction Stop | Select-Object -First 1).IPAddress } catch {}"`) do set "LAN_IP=%%I"

set "PHONE_URL=http://localhost:5173"
if defined LAN_IP set "PHONE_URL=http://%LAN_IP%:5173"

echo [1/2] Starting FastAPI backend on http://0.0.0.0:8000 ...
start "SwachhChain API (Port 8000)" /D "%ROOT%\backend" cmd /k "set PUBLIC_APP_URL=%PHONE_URL%&& .venv\Scripts\python.exe -m uvicorn main:app --reload --host 0.0.0.0 --port 8000"

timeout /t 3 /nobreak >nul

echo [2/2] Starting Vite frontend on http://0.0.0.0:5173 ...
start "SwachhChain Frontend (Port 5173)" /D "%ROOT%\frontend" cmd /k "npm run dev -- --host 0.0.0.0"

timeout /t 3 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo Both services are running:
echo   - Laptop : http://localhost:5173
if defined LAN_IP (
  echo   - Phone  : http://%LAN_IP%:5173  ^(same Wi-Fi^)
) else (
  echo   - Phone  : Connect to same Wi-Fi and open http://^<your-laptop-IP^>:5173
)
echo   - API    : http://localhost:8000/docs
echo.
echo Tip: If your phone cannot load the page, allow Node.js / port 5173 in Windows Defender Firewall.
echo      Note: Mobile browsers block GPS on plain HTTP LAN IPs, so use the editable coordinates or photo upload.
echo.
pause
endlocal
