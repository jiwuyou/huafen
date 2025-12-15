@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo.
echo ================================================================================
echo                    RAW-QIEGE 工作流菜单（自动模式）
echo ================================================================================
echo.
echo 正在配置环境变量...
set DISABLE_MODEL_SOURCE_CHECK=True
set RAWQIEGE_AUTO_RUN=1
set RAWQIEGE_STOP_AT=6
echo   ✓ RAWQIEGE_AUTO_RUN=1 （自动执行模式）
echo   ✓ RAWQIEGE_STOP_AT=6 （执行到阶段6-最终模板）
echo.

echo 正在检测虚拟环境...
set VENV_PY="%~dp0.venv\Scripts\python.exe"
if exist %VENV_PY% (
  echo   ✓ 找到虚拟环境: .venv\Scripts\python.exe
  echo.
  echo 正在启动工作流...
  echo.
  %VENV_PY% raw_qiege_workflow_menu.py
) else (
  echo   [WARN] 未找到虚拟环境，使用系统 Python
  echo.
  echo 正在启动工作流...
  echo.
  python raw_qiege_workflow_menu.py
)

echo.
pause
endlocal
