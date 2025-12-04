@echo off
REM Windows helper to fetch from Nightscout, convert, and upload to Tidepool
REM Requires Python on PATH. Secrets are read from .env via python-dotenv.

setlocal ENABLEDELAYEDEXPANSION
set SCRIPT_DIR=%~dp0

REM Resolve Python executable. Honor user override via MTP_PYTHON to support
REM non-default installs (for example, when Python lives under the user profile).
set "PY_CMD=%MTP_PYTHON%"
if "%PY_CMD%"=="" (
    where py >NUL 2>NUL && set "PY_CMD=py"
)
if "%PY_CMD%"=="" (
    where python >NUL 2>NUL && set "PY_CMD=python"
)
if "%PY_CMD%"=="" (
    echo Could not find Python on PATH. Set MTP_PYTHON to your python.exe path and re-run.
    goto :error
)

if not exist "%SCRIPT_DIR%.venv" (
    echo Creating virtual environment in %SCRIPT_DIR%.venv using %PY_CMD%
    "%PY_CMD%" -m venv "%SCRIPT_DIR%.venv" || goto :error
)

call "%SCRIPT_DIR%.venv\Scripts\activate.bat" || goto :error

REM Ensure the repo itself is importable when running as a module
set PYTHONPATH=%SCRIPT_DIR%;%PYTHONPATH%

REM Install/update dependencies
"%SCRIPT_DIR%.venv\Scripts\python.exe" -m pip install --upgrade pip >NUL || goto :error
"%SCRIPT_DIR%.venv\Scripts\python.exe" -m pip install -r "%SCRIPT_DIR%requirements.txt" || goto :error

REM If caller passed arguments, forward them. Otherwise use .env defaults and
REM run the one-step Nightscout fetch + Tidepool upload.
set USER_ARGS=%*
if "%USER_ARGS%"=="" (
    if "%NIGHTSCOUT_URL%"=="" (
        echo NIGHTSCOUT_URL is not set. Please populate .env before running this script.
        goto :error
    )
    echo Running Nightscout fetch, convert, and Tidepool upload using environment variables...
    "%SCRIPT_DIR%.venv\Scripts\python.exe" -m mobi_to_tidepool.cli --nightscout-url "%NIGHTSCOUT_URL%" --upload || goto :error
) else (
    "%SCRIPT_DIR%.venv\Scripts\python.exe" -m mobi_to_tidepool.cli %* || goto :error
)

echo Done.
goto :eof

:error
echo Script failed. Review the messages above for details.
exit /b 1
