@echo off
setlocal
title DaVinci Resolve Shortcuts - Installer

set "DS_ZIP=%~dp0release\DaVinci-Resolve-Shortcuts.zip"
set "DS_DEST=%APPDATA%\HotSpot\StreamDock\plugins"
set "DS_PLUGIN=%DS_DEST%\com.freebuff.streamdock.davinci.sdPlugin"

echo ============================================================
echo  DaVinci Resolve Shortcuts - Stream Controller plugin
echo ============================================================
echo.

if not exist "%DS_ZIP%" (
  echo [ERROR] Installer archive was not found:
  echo   %DS_ZIP%
  echo Keep install.bat in the project folder next to the release folder.
  echo.
  pause
  exit /b 1
)

if not exist "%DS_DEST%" mkdir "%DS_DEST%"

if exist "%DS_PLUGIN%" (
  echo Removing the previous installation...
  rmdir /s /q "%DS_PLUGIN%"
  if exist "%DS_PLUGIN%" (
    echo [ERROR] Could not replace the old plugin folder.
    echo Quit Stream Controller completely, then run install.bat again.
    echo.
    pause
    exit /b 1
  )
)

echo Installing to:
echo   %DS_PLUGIN%
echo.

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath $env:DS_ZIP -DestinationPath $env:DS_DEST -Force"
if errorlevel 1 (
  echo [ERROR] The archive could not be extracted.
  echo.
  pause
  exit /b 1
)

if not exist "%DS_PLUGIN%\manifest.json" (
  echo [ERROR] Install failed: manifest.json was not found after extraction.
  echo.
  pause
  exit /b 1
)

echo.
echo Installed successfully.
echo.
echo Next steps:
echo   1. Quit Stream Controller completely, including the tray icon.
echo   2. Reopen Stream Controller.
echo   3. Find the "DaVinci Resolve" category in the action list.
echo   4. Drag shortcut keys onto your deck and start Resolve.
echo.
pause
exit /b 0
