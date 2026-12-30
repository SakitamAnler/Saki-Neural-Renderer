@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem This entry runs UE's own Python directly. It does not invoke PowerShell.
set "SNR_PY="
if defined SAKI_ENGINE goto locate
set "SAKI_ENGINE=%USERPROFILE%\Epic Games\UE_5.9\Engine"
if exist "%SAKI_ENGINE%\Build\Build.version" goto locate
set "SAKI_ENGINE=%ProgramFiles%\Epic Games\UE_5.9\Engine"
:locate
if exist "%SAKI_ENGINE%\Engine\Build\Build.version" set "SAKI_ENGINE=%SAKI_ENGINE%\Engine"
if not exist "%SAKI_ENGINE%\Build\Build.version" goto missing
for %%V in (3.11 3.12 3.13) do if exist "%SAKI_ENGINE%\Binaries\ThirdParty\Python3\%%V\Win64\python.exe" set "SNR_PY=%SAKI_ENGINE%\Binaries\ThirdParty\Python3\%%V\Win64\python.exe"
if not defined SNR_PY if exist "%SAKI_ENGINE%\Binaries\ThirdParty\Python3\Win64\python.exe" set "SNR_PY=%SAKI_ENGINE%\Binaries\ThirdParty\Python3\Win64\python.exe"
if not defined SNR_PY goto missing
if "%~1"=="" goto open
"%SNR_PY%" -B "%~dp0saki.py" %*
exit /b %ERRORLEVEL%
:open
"%SNR_PY%" -B "%~dp0saki.py" report --open --workflow
if errorlevel 1 pause
exit /b %ERRORLEVEL%
:missing
if not "%~1"=="" goto help
start "" "%~dp0Lab\Plugins\SakiProbe\Content\Report\index.html"
exit /b 0
:help
echo Set SAKI_ENGINE to a trusted UE Engine folder with bundled Python, or run saki.py with Python 3.11+.
exit /b 2
