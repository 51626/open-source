@echo off
REM 第16周 一键验收：离线单测 + 接口健康检查
setlocal
cd /d "%~dp0.."
echo [1/2] running offline unit tests ...
python -m unittest discover -s tests
if errorlevel 1 goto :fail
echo [2/2] start service and check /api/health manually:
echo       uvicorn app.main:app --app-dir src --host 127.0.0.1 --port 8000
echo       curl http://127.0.0.1:8000/api/health
echo OK
goto :eof
:fail
echo FAILED: unit tests did not pass
exit /b 1
