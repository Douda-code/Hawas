@echo off
cd /d "%~dp0"
set "PY_EXT=%LOCALAPPDATA%\venvs\hawas\Scripts\python.exe"
set "PY_LOCAL=%~dp0.venv\Scripts\python.exe"

rem Prefer venv outside project (avoids Errno 13 / antivirus on Hawas\.venv)
if exist "%PY_EXT%" goto RUN_EXT
if exist "%PY_LOCAL%" goto RUN_LOCAL

echo Aucun environnement virtuel trouve pour Hawas.
echo.
echo --- Solution recommandee si .venv dans le projet refuse ^(Permission denied^) ---
echo Creez le venv SOUS AppData Local, puis installez les paquets :
echo.
echo   py -3 -m venv "%LOCALAPPDATA%\venvs\hawas"
echo   "%LOCALAPPDATA%\venvs\hawas\Scripts\python.exe" -m pip install --upgrade pip
echo   "%LOCALAPPDATA%\venvs\hawas\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt"
echo.
echo Ensuite relancez run.bat depuis ce dossier.
echo.
echo --- Alternative : venv dans le projet ---
echo   py -3 -m venv .venv
echo   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
exit /b 1

:RUN_EXT
"%PY_EXT%" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
exit /b %ERRORLEVEL%

:RUN_LOCAL
"%PY_LOCAL%" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
exit /b %ERRORLEVEL%
