@echo off
title Hidra Serpiente 3 Cabezas - Generador Procedural (Blender 5.1)
set BLENDER="E:\blender.exe"

echo ============================================================
echo   GENERANDO Y ANIMANDO HIDRA SERPIENTE 3 CABEZAS EN BLENDER
echo ============================================================
%BLENDER% --factory-startup --background --python "%~dp0sculpt_hydra_serpent.py"
if errorlevel 1 (
    echo [ERROR] Fallo en el esculpido.
    pause
    exit /b 1
)

%BLENDER% --factory-startup --background --python "%~dp0animate_hydra_serpent.py"
if errorlevel 1 (
    echo [ERROR] Fallo en la animacion.
    pause
    exit /b 1
)

echo.
echo Listo! Abriendo proyecto animado en Blender...
start "" %BLENDER% "%~dp0output\HydraSerpent_VFX.blend"
