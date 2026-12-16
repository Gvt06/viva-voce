@echo off
setlocal
title Viva voce
cd /d "%~dp0"

if not exist "vivavoce.py" (
  echo.
  echo   Prima estrai lo zip: tasto destro sul file zip, "Estrai tutto",
  echo   poi apri questo file dalla cartella estratta.
  echo.
  pause
  exit /b 1
)

where uv >nul 2>nul
if not errorlevel 1 goto avvia
if exist "%USERPROFILE%\.local\bin\uv.exe" goto percorso

echo.
echo   Prima installazione: scarico uv, che prepara Python e le librerie.
echo   Serve solo la prima volta.
echo.
powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
if not exist "%USERPROFILE%\.local\bin\uv.exe" (
  echo.
  echo   Non sono riuscito a installare uv: controlla la connessione e riprova.
  echo   Istruzioni manuali: https://docs.astral.sh/uv/getting-started/installation/
  echo.
  pause
  exit /b 1
)

:percorso
set "PATH=%USERPROFILE%\.local\bin;%PATH%"

:avvia
echo.
echo   Avvio Viva voce. La prima volta scarica Python e le librerie: qualche minuto.
echo.
uv run --python 3.12 vivavoce.py %*
if errorlevel 1 (
  echo.
  echo   Viva voce si e' chiuso con un errore: leggi il messaggio qui sopra.
  echo.
  pause
)
