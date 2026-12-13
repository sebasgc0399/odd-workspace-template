@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "nombre=python"
set "resto="
for /f "tokens=1,*" %%A in ("%*") do set "resto=%%B"
set "interprete="
setlocal EnableDelayedExpansion
for %%D in ("%PATH:;=" "%") do if not defined interprete if not "%%~D"=="" (
    set "carpeta=%%~D"
    set "carpeta=!carpeta:/=\!"
    if not "!carpeta:~-1!"=="\" set "carpeta=!carpeta!\"
    set "candidato=!carpeta!!nombre!.exe"
    if "!candidato:\Microsoft\WindowsApps\=!"=="!candidato!" if exist "!candidato!" set "interprete=!candidato!"
)
set "objetivo=!LOCALAPPDATA!\Python\bin\!nombre!.exe.__target__"
set "lanzador="
if not defined interprete if defined LOCALAPPDATA if exist "!objetivo!" set "lanzador=!LOCALAPPDATA!\Python\bin\!nombre!.exe"
if defined lanzador set /p interprete=<"!objetivo!"
if defined interprete set "candidato=!interprete:/=\!"
if defined interprete if not "!candidato:\Microsoft\WindowsApps\=!"=="!candidato!" set "interprete="
if defined interprete if not exist "!interprete!" if defined lanzador if exist "!lanzador!" set "interprete=!lanzador!"
if defined interprete if not exist "!interprete!" set "interprete="
if not defined interprete if defined LOCALAPPDATA for /d %%P in ("%LOCALAPPDATA%\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.*") do if not defined interprete if exist "%%~fP\!nombre!.exe" set "interprete=%%~fP\!nombre!.exe"
endlocal & set "interprete=%interprete%"
if not defined interprete >&2 echo odd-python.cmd: no hay un %nombre% fuera del alias de WindowsApps, ni en el PATH ni en %%LOCALAPPDATA%%\Python\bin; /odd-ws:doctor lo revisa (item python)
if not defined interprete exit /b 1
"%interprete%" "%~dp0%~1" %resto%
exit /b %errorlevel%
