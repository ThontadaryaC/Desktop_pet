@echo off
:: Navigate to the directory containing this batch file
cd /d "%~dp0"

:: Start the application using pythonw (windowless python)
:: This prevents an empty console window from staying open on your desktop.
start "" pythonw main.py

exit
