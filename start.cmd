@echo off
chcp 65001 >nul
set PYTHONUTF8=1
pushd "%~dp0"
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>nul
if errorlevel 1 (
  echo 请安装 Python 3.11 或更新版本，并勾选 Add Python to PATH。
  echo 安装后重新打开本文件。说明见 README.md。
  pause
  popd
  exit /b 1
)
echo.
echo 拾页 Campus · 校园信息收件箱
echo 启动后在浏览器打开 http://127.0.0.1:8765
echo 保持此窗口运行，按 Ctrl+C 关闭服务。
echo.
python server.py %*
if errorlevel 1 pause
popd
