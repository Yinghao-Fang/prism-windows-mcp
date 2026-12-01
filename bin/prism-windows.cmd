@echo off
setlocal
set "ROOT=%~dp0.."
if exist "%ROOT%\.venv\Scripts\python.exe" (
  "%ROOT%\.venv\Scripts\python.exe" -m prism_windows_mcp.cli %*
) else (
  uv --directory "%ROOT%" run prism-windows %*
)
