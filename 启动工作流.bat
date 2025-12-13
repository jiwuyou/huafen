@echo off
chcp 65001 >nul
echo ================================================================================
echo                       启动分栏工作流系统
echo ================================================================================
echo.
echo 正在激活虚拟环境并启动服务...
echo.

cd /d %~dp0
call .venv\Scripts\activate.bat
python start_workflow.py

pause

