@echo off
title Alien Monster Procedural Sculptor (Blender 5.1)
set BLENDER="E:\blender.exe"
set SCRIPT="%~dp0sculpt_alien_monster.py"
set BLEND="%~dp0output\AlienMonster_4Arms.blend"

echo ============================================================
echo   GENERANDO MONSTRUO ALIENIGENA DE 4 BRAZOS EN BLENDER 5.1
echo ============================================================
%BLENDER% --factory-startup --background --python %SCRIPT%
if errorlevel 1 (
    echo [ERROR] Hubo un problema ejecutando el script.
    pause
    exit /b 1
)

echo.
echo Listo! Abriendo proyecto en Blender...
start "" %BLENDER% %BLEND%
