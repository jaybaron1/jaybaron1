@echo off
REM Windows helper to fetch from Nightscout, convert, and upload to Tidepool
REM Requires Python on PATH. Secrets are read from .env via python-dotenv.

setlocal ENABLEDELAYEDEXPANSION
set SCRIPT_DIR=%~dp0

if not exist "%SCRIPT_DIR%.venv" (
    echo Creating virtual environment in %SCRIPT_DIR%.venv
    py -m venv "%SCRIPT_DIR%.venv" || goto :error
)

call "%SCRIPT_DIR%.venv\Scripts\activate.bat" || goto :error

REM Install/update dependencies
pip install --upgrade pip >NUL
pip install -r "%SCRIPT_DIR%requirements.txt" || goto :error

REM If caller passed arguments, forward them. Otherwise use .env defaults and
REM run the one-step Nightscout fetch + Tidepool upload.
set USER_ARGS=%*
if "%USER_ARGS%"=="" (
    if "%NIGHTSCOUT_URL%"=="" (
        echo NIGHTSCOUT_URL is not set. Please populate .env before running this script.
        goto :error
    )
    echo Running Nightscout fetch, convert, and Tidepool upload using environment variables...
    py -m mobi_to_tidepool.cli --nightscout-url "%NIGHTSCOUT_URL%" --upload || goto :error
) else (
    py -m mobi_to_tidepool.cli %* || goto :error
)

echo Done.
goto :eof

:error
echo Script failed. Review the messages above for details.
exit /b 1
