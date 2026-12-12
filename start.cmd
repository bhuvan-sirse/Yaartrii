@echo off
setlocal
cd /d "%~dp0"
if not exist backend\.venv\Scripts\python.exe (
  py -3.15 -m venv backend\.venv || exit /b 1
)
backend\.venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r backend\requirements.txt || exit /b 1
if not exist frontend\node_modules\next\dist\bin\next (
  pushd frontend
  call npm ci --no-audit --no-fund
  if errorlevel 1 exit /b 1
  popd
)
node run.mjs
