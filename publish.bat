@echo off
setlocal

echo ========================================
echo Building ResearchAgent
echo ========================================

set ROOT=C:\Users\pavel\Documents\MEGA\Moje projekty\ResearchAgent
set API_PROJECT=%ROOT%\ResearchAgent\ResearchAgent
set CLIENT=%ROOT%\research-agent-client

set PUBLISH=%ROOT%\publish

set PY_SOURCE=%ROOT%\ScientificReviewAgent

set PY_DEPLOY=%PUBLISH%\Python


echo.
echo ========================================
echo Detecting Python version
echo ========================================

for /f "delims=" %%i in ('
    python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"
') do set PY_VERSION=%%i

echo Python version:
echo %PY_VERSION%


echo.
echo ========================================
echo 1. Building React
echo ========================================

cd /d "%CLIENT%"

call npm run build

if errorlevel 1 (
    echo ERROR: React build failed.
    pause
    exit /b 1
)


echo.
echo ========================================
echo 2. Publishing ASP.NET Core
echo ========================================

cd /d "%API_PROJECT%"

if exist "%PUBLISH%" (
    rmdir /S /Q "%PUBLISH%"
)


dotnet publish ^
    -c Release ^
    -r win-x64 ^
    --self-contained true ^
    -o "%PUBLISH%"


if errorlevel 1 (
    echo ERROR: .NET publish failed.
    pause
    exit /b 1
)


echo.
echo ========================================
echo 3. Creating bundled Python runtime
echo ========================================

mkdir "%PY_DEPLOY%"


set PYTHON_ZIP=%TEMP%\python-%PY_VERSION%-embed-amd64.zip

set PYTHON_URL=https://www.python.org/ftp/python/%PY_VERSION%/python-%PY_VERSION%-embed-amd64.zip


echo.
echo Downloading:
echo %PYTHON_URL%


curl -L "%PYTHON_URL%" -o "%PYTHON_ZIP%"


if errorlevel 1 (
    echo ERROR: Could not download Python.
    pause
    exit /b 1
)


echo.
echo Extracting Python runtime...


powershell -NoProfile -Command ^
    "Expand-Archive -Path '%PYTHON_ZIP%' -DestinationPath '%PY_DEPLOY%' -Force"


if errorlevel 1 (
    echo ERROR: Could not extract Python runtime.
    pause
    exit /b 1
)


echo.
echo ========================================
echo 4. Configuring bundled Python
echo ========================================


REM Extract major and minor Python version
for /f "tokens=1,2 delims=." %%a in ("%PY_VERSION%") do (

    set PY_MAJOR=%%a

    set PY_MINOR=%%b

)


REM Example: Python 3.13 -> python313
set PYTHON_TAG=python%PY_MAJOR%%PY_MINOR%


echo Python tag:
echo %PYTHON_TAG%


mkdir "%PY_DEPLOY%\Lib"

mkdir "%PY_DEPLOY%\Lib\site-packages"


(
    echo %PYTHON_TAG%.zip
    echo .
    echo Lib\site-packages
    echo import site
) > "%PY_DEPLOY%\%PYTHON_TAG%._pth"


echo.
echo ========================================
echo 5. Copying Python application
echo ========================================


xcopy "%PY_SOURCE%\*.py" "%PY_DEPLOY%\" /Y


copy /Y ^
    "%PY_SOURCE%\requirements.txt" ^
    "%PY_DEPLOY%\requirements.txt"


if exist "%PY_SOURCE%\.env" (

    copy /Y ^
        "%PY_SOURCE%\.env" ^
        "%PY_DEPLOY%\.env"

)


if exist "%PY_SOURCE%\agents" (

    xcopy ^
        "%PY_SOURCE%\agents" ^
        "%PY_DEPLOY%\agents\" ^
        /E /I /Y

)


echo.
echo ========================================
echo 6. Installing pip into bundled Python
echo ========================================


set GET_PIP=%TEMP%\get-pip.py


curl -L ^
    https://bootstrap.pypa.io/get-pip.py ^
    -o "%GET_PIP%"


if errorlevel 1 (

    echo ERROR: Could not download get-pip.py.

    pause

    exit /b 1

)


"%PY_DEPLOY%\python.exe" "%GET_PIP%"


if errorlevel 1 (

    echo ERROR: Could not install pip into bundled Python.

    pause

    exit /b 1

)


echo.
echo ========================================
echo 7. Installing Python packages
echo ========================================

"%PY_DEPLOY%\python.exe" -m pip install ^
    --upgrade pip ^
    --no-user

if errorlevel 1 (
    echo ERROR: pip upgrade failed.
    pause
    exit /b 1
)

"%PY_DEPLOY%\python.exe" -m pip install ^
    --no-user ^
    --target "%PY_DEPLOY%\Lib\site-packages" ^
    -r "%PY_DEPLOY%\requirements.txt"

if errorlevel 1 (
    echo ERROR: Python package installation failed.
    pause
    exit /b 1
)


echo.
echo ========================================
echo 8. Testing bundled Python
echo ========================================

"%PY_DEPLOY%\python.exe" --version

if errorlevel 1 (
    echo ERROR: Bundled Python does not work.
    pause
    exit /b 1
)

"%PY_DEPLOY%\python.exe" -s -c "import fastapi, uvicorn, openai, pydantic, dotenv, mcp; print('All Python packages OK'); print('MCP:', mcp.__file__)"

if errorlevel 1 (
    echo ERROR: Required Python packages could not be imported.
    echo.
    echo The bundled Python environment is incomplete.
    pause
    exit /b 1
)


echo.
echo ========================================
echo Publishing completed successfully!
echo ========================================

echo.
echo Published application:
echo %PUBLISH%

echo.
echo Main executable:
echo %PUBLISH%\ResearchAgent.exe

echo.
echo Bundled Python:
echo %PY_DEPLOY%\python.exe


echo.
echo ========================================
echo 9. Creating Windows installer
echo ========================================

set INNO_COMPILER="C:\Program Files\Inno Setup 7\ISCC.exe"

%INNO_COMPILER% ^
    "%ROOT%\ResearchAgentInstaller.iss"

if errorlevel 1 (

    echo ERROR: Installer creation failed.

    pause

    exit /b 1

)


echo.
echo ========================================
echo INSTALLER CREATED SUCCESSFULLY!
echo ========================================

echo.
echo Installer location:

echo %ROOT%\installer\ScientificResearchAgentSetup.exe

echo.
pause