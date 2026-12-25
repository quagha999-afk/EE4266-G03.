@echo off
REM Chinh 3 dong duoi neu ESP-IDF tren may Windows cua ban cai o thu muc khac
set IDF_TOOLS_PATH=C:\Espressif\tools
call C:\esp\v5.3.5\esp-idf\export.bat
cd /d "%~dp0esp32_node"
