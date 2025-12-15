@echo off
chcp 65001 >nul
echo ================================================================================
echo                          启动 RAW 工作流菜单
echo ================================================================================
echo.
cd /d %~dp0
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
python raw_workflow_menu.py
echo.
pause
