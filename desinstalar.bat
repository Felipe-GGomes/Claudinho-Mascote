@echo off
chcp 65001 >nul
title Desinstalar Claudinho
cd /d "%~dp0"
set "PY="
for %%P in (py python) do (
  if not defined PY (
    for /f "delims=" %%E in ('%%P -c "import sys; print(sys.executable)" 2^>nul') do set "PY=%%E"
  )
)
if defined PY "%PY%" instalar.py --remover
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v Claudinho /f >nul 2>nul
echo.
echo  Hooks e inicio automatico removidos. Feche o boneco (botao direito ^> Fechar o Claudinho).
echo  Se quiser apagar tudo, apague a pasta %USERPROFILE%\.claude\claudinho
echo.
pause
