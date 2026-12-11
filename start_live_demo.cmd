@echo off
setlocal
cd /d "%~dp0"

set "DOCKER_EXE="
set "CLOUDFLARED_EXE="
for /f "delims=" %%D in ('where docker 2^>nul') do if not defined DOCKER_EXE set "DOCKER_EXE=%%D"
for /f "delims=" %%C in ('where cloudflared 2^>nul') do if not defined CLOUDFLARED_EXE set "CLOUDFLARED_EXE=%%C"
set "PYTHON_EXE=python"

if not defined DOCKER_EXE (
  echo Docker CLI was not found on PATH. Install Docker Desktop and reopen this window.
  pause
  exit /b 1
)
if not defined CLOUDFLARED_EXE (
  echo cloudflared was not found on PATH. Install it with: winget install --id Cloudflare.cloudflared --source winget
  pause
  exit /b 1
)
python -c "import flask, psutil, docker, requests, psycopg" >nul 2>&1
if errorlevel 1 (
  echo Python dependencies are missing. Run: python -m pip install -r backend\requirements.txt
  pause
  exit /b 1
)

if not exist "docker\.env" (
  %PYTHON_EXE% -c "from pathlib import Path; import secrets; Path('docker/.env').write_text('POSTGRES_PASSWORD=' + secrets.token_hex(32) + '\n', encoding='ascii')"
  if errorlevel 1 (
    echo Could not create docker\.env with a local database password.
    pause
    exit /b 1
  )
)
for /f "tokens=1,* delims==" %%A in ('findstr /b "POSTGRES_PASSWORD=" "docker\.env"') do set "POSTGRES_PASSWORD=%%B"
if not defined POSTGRES_PASSWORD (
  echo docker\.env must contain a non-empty POSTGRES_PASSWORD value.
  pause
  exit /b 1
)
set "DATABASE_URL=postgresql://workflow:%POSTGRES_PASSWORD%@localhost:5433/workflow"

for /f %%K in ('%PYTHON_EXE% -c "import secrets; print(secrets.token_urlsafe(32))"') do set "WORKFLOW_API_KEY=%%K"
if not defined WORKFLOW_API_KEY (
  echo Could not generate the API access key.
  pause
  exit /b 1
)
> "%TEMP%\workflow-api-key.txt" echo %WORKFLOW_API_KEY%

set "COMPOSE_FILE=docker\docker-compose.yml"
"%DOCKER_EXE%" info >nul 2>&1
if errorlevel 1 (
  echo Docker Desktop is not ready. Start Docker Desktop, wait for Engine running, then run this file again.
  pause
  exit /b 1
)

"%DOCKER_EXE%" compose -f "%COMPOSE_FILE%" up -d --build --scale app=1
if errorlevel 1 (
  echo Docker Compose failed to start. Review the error above.
  pause
  exit /b 1
)

start "Workflow Autoscaler" /D "%~dp0backend" "%PYTHON_EXE%" autoscaling\autoscaler.py

echo.
echo Backend started. Keep this window open while using the live dashboard.
echo The private API key is open in Notepad. Do not share it.
echo.
echo Copy the temporary https://...trycloudflare.com URL from cloudflared below.
echo On the Firebase dashboard, open Connect live backend, enter that URL and the private key from Notepad, then select Connect.
echo.
start "Workflow API Key" notepad.exe "%TEMP%\workflow-api-key.txt"
"%CLOUDFLARED_EXE%" tunnel --url http://localhost:8080 --no-autoupdate
