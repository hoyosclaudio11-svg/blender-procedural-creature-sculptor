@echo off
title Crested Stalker VFX v4 - Generador Procedural (Blender 5.1)
set BLENDER="E:\blender.exe"

echo ============================================================
echo   GENERANDO Y ANIMANDO CRESTED STALKER VFX EN BLENDER 5.1
echo ============================================================
%BLENDER% --factory-startup --background --python "%~dp0sculpt_crested_stalker.py"
if errorlevel 1 (
    echo [ERROR] Fallo en el esculpido.
    pause
    exit /b 1
)

%BLENDER% --factory-startup --background --python "%~dp0animate_crested_stalker.py"
if errorlevel 1 (
    echo [ERROR] Fallo en la animacion.
    pause
    exit /b 1
)

echo.
echo Listo! Abriendo proyecto animado en Blender...
start "" %BLENDER% "%~dp0output\CrestedStalker_VFX.blend"
