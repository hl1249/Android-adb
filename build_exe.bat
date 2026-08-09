@echo off
setlocal
cd /d "%~dp0"

python -m PyInstaller --noconfirm --clean --onefile --windowed --name "ADB-scrcpy控制台" ^
  --add-data "platform-tools-latest-windows;platform-tools-latest-windows" ^
  --add-data "scrcpy-win64-v4.1;scrcpy-win64-v4.1" ^
  adb_scrcpy_gui.py

echo.
echo 打包完成：%~dp0dist\ADB-scrcpy控制台.exe
pause
