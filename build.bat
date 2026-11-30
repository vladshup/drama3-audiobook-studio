@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm --clean Drama3Audiobook.spec
echo.
echo Готово: dist\Drama3Audiobook.exe
pause
