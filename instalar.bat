@echo off
chcp 65001 >nul
title Instalar Claudinho
cd /d "%~dp0"
echo.
echo  ==== Instalando o Claudinho ====
echo.

rem rodou de dentro do zip, sem extrair: os outros arquivos nao estao aqui
if not exist "%~dp0instalar.py" (
  echo  [!] Parece que voce abriu este arquivo de dentro do zip.
  echo      Clique com o botao direito no zip, "Extrair tudo...", e rode o instalar.bat
  echo      que fica na pasta extraida.
  echo.
  pause
  exit /b
)

call :acharpython
if defined PY goto :tempython
echo  [!] Python com tkinter nao encontrado.
set "R="
set /p R=  Quer que eu instale o Python agora, so pro seu usuario (sem administrador)? (S/N) 
if /i not "%R%"=="S" goto :sempython

rem 1a tentativa: winget (vem no Windows 10/11 atualizado)
where winget >nul 2>nul
if errorlevel 1 goto :baixarpython
echo.
echo  Instalando pelo winget...
winget install -e --id Python.Python.3.13 --scope user --accept-package-agreements --accept-source-agreements
call :acharpython
if defined PY goto :tempython

:baixarpython
rem 2a tentativa: baixa o instalador oficial do python.org e instala sem perguntas, so pro usuario
echo.
echo  Baixando o Python do site oficial (python.org)... pode levar um minutinho.
set "PYINST=%TEMP%\python-claudinho.exe"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe' -OutFile (Join-Path $env:TEMP 'python-claudinho.exe')"
if not exist "%PYINST%" goto :sempython
echo  Instalando o Python...
"%PYINST%" /quiet InstallAllUsers=0 PrependPath=1 Include_tcltk=1 Include_launcher=0 Include_test=0 Shortcuts=0
del "%PYINST%" >nul 2>nul
call :acharpython
if defined PY goto :tempython

:sempython
echo.
echo  Nao consegui achar o Python. Instale pelo site python.org (marque "tcl/tk" e "Add to PATH")
echo  e rode este arquivo de novo.
echo.
pause
exit /b

:tempython
echo  Python ok: %PY%
echo  Rodando o instalador...
echo.
"%PY%" instalar.py
if errorlevel 1 (
  echo.
  echo  Deu algum erro acima. Tira um print e me manda.
  echo.
  pause
  exit /b
)
echo.
call :autostart
echo.
pause
exit /b

:acharpython
set "PY="
for %%P in (py python) do (
  if not defined PY (
    for /f "delims=" %%E in ('%%P -c "import sys, tkinter; print(sys.executable)" 2^>nul') do set "PY=%%E"
  )
)
if defined PY exit /b
rem winget --scope user instala aqui, e o PATH desta janela ainda nao sabe
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do (
  if not defined PY (
    if exist "%%D\python.exe" (
      "%%D\python.exe" -c "import tkinter" >nul 2>nul && set "PY=%%D\python.exe"
    )
  )
)
exit /b

:autostart
set "R2="
set /p R2=  Quer que ele inicie junto com o Windows? (S/N) 
if /i not "%R2%"=="S" exit /b
set "CDIR=%USERPROFILE%\.claude\claudinho"
set /p PYW=<"%CDIR%\python.txt"
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v Claudinho /t REG_SZ /d "\"%PYW%\" \"%CDIR%\claudinho.pyw\"" /f >nul
if errorlevel 1 (echo  Nao consegui ligar o inicio automatico.) else (echo  Feito! Ele vai abrir sozinho quando o PC ligar.)
exit /b
