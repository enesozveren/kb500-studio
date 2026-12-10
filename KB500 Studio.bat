@echo off
rem KB500 Studio - cift tikla calistir. Ilk calistirmada gerekli Python ortamini kurar.
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Ilk kurulum yapiliyor, lutfen bekleyin...
  python -m venv .venv || goto :err
  ".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt || goto :err
)
start "" ".venv\Scripts\pythonw.exe" kb500_studio.pyw %*
exit /b 0

:err
echo.
echo Kurulum basarisiz oldu. Python 3.10 veya ustu kurulu mu? (python.org veya Microsoft Store)
pause
exit /b 1
