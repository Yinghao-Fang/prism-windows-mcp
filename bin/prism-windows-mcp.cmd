@echo off
setlocal
set "ROOT=%~dp0.."
if exist "%ROOT%\.venv\Scripts\python.exe" (
  "%ROOT%\.venv\Scripts\python.exe" -m prism_windows_mcp.server %*
) else (
  uv --directory "%ROOT%" run prism-windows-mcp %*
)
