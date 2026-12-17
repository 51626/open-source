@echo off
rem 一键启动：开店筹备与运营验收智能体 MVP
setlocal
cd /d %~dp0\..
if not exist .venv (
  echo [1/3] 创建虚拟环境 ...
  python -m venv .venv
)
echo [2/3] 安装依赖 ...
call .venv\Scripts\pip install -q -r requirements.txt
echo [3/3] 启动服务 http://127.0.0.1:8000/
start "" http://127.0.0.1:8000/
call .venv\Scripts\uvicorn app.main:app --app-dir src --host 127.0.0.1 --port 8000
endlocal
