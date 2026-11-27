@echo off
where pyw >nul 2>&1
if %errorlevel%==0 (
    start "" pyw "%~dp0main.py"
    exit /b 0
)
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "%~dp0main.py"
    exit /b 0
)
start "" python "%~dp0main.py"
