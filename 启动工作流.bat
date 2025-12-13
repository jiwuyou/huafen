@echo off
chcp 65001 >nul
echo ================================================================================
                       启动分栏工作流系统
echo ================================================================================
echo.
echo 正在激活虚拟环境并启动服务...
echo.

cd /d %~dp0
rem 尝试激活虚拟环境（优先 .venv，其次 venv/env）
set "_VENV_ACT=%~dp0.venv\Scripts\activate.bat"
if exist "%_VENV_ACT%" (
  call "%_VENV_ACT%"
) else (
  set "_VENV_ACT2=%~dp0venv\Scripts\activate.bat"
  if exist "%_VENV_ACT2%" (
    call "%_VENV_ACT2%"
  ) else (
    set "_VENV_ACT3=%~dp0env\Scripts\activate.bat"
    if exist "%_VENV_ACT3%" (
      call "%_VENV_ACT3%"
    ) else (
      echo [WARN] 未找到虚拟环境，将使用系统 Python
    )
  )
)
python start_workflow.py

pause

