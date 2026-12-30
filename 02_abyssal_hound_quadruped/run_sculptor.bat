@echo off
title Bestia Abisal Cuadrupeda - Generador Procedural (Blender 5.1)
set BLENDER="E:\blender.exe"

echo ============================================================
echo   GENERANDO Y ANIMANDO BESTIA ABISAL CUADRUPEDA EN BLENDER
echo ============================================================
%BLENDER% --factory-startup --background --python "%~dp0sculpt_abyssal_hound.py"
if errorlevel 1 (
    echo [ERROR] Fallo en el esculpido.
    pause
    exit /b 1
)

%BLENDER% --factory-startup --background --python "%~dp0animate_abyssal_hound.py"
if errorlevel 1 (
    echo [ERROR] Fallo en la animacion.
    pause
    exit /b 1
)

echo.
echo Listo! Abriendo proyecto animado en Blender...
start "" %BLENDER% "%~dp0output\AbyssalHound.blend"
