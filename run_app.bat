@echo off
chcp 65001 > nul
setlocal
cd /d "%~dp0"
title LifeCheck
echo ==============================================
echo       LifeCheck 프로그램을 실행합니다.
echo ==============================================

set "PYTHON_EXE="

python --version >nul 2>nul
if not errorlevel 1 (
    set "PYTHON_EXE=python"
    goto run
)

py --version >nul 2>nul
if not errorlevel 1 (
    set "PYTHON_EXE=py"
    goto run
)

if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
    goto run
)

for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do (
    if exist "%%~D\python.exe" (
        set "PYTHON_EXE=%%~D\python.exe"
        goto run
    )
)

for /d %%D in ("%ProgramFiles%\Python3*") do (
    if exist "%%~D\python.exe" (
        set "PYTHON_EXE=%%~D\python.exe"
        goto run
    )
)

echo [오류] Python 실행 파일을 찾을 수 없습니다.
echo Python 3 설치 후 다시 실행해 주세요.
pause
goto end

:run
"%PYTHON_EXE%" app.py
if errorlevel 1 (
    echo.
    echo [오류] 프로그램 실행 중 문제가 발생했습니다.
    pause
)

:end
endlocal
