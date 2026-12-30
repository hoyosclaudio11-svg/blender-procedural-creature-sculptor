@echo off
title Ver Animacion VFX - Hidra Serpiente 3 Cabezas
set MP4="%~dp0output\preview_animation_hydra.mp4"
set BLEND="%~dp0output\HydraSerpent_VFX.blend"
set BLENDER="E:\blender.exe"

echo Abriendo video MP4 de la Hidra de 3 Cabezas con Motion Blur...
if exist %MP4% start "" %MP4%

echo.
echo Quieres abrir tambien el proyecto animado en Blender 5.1 (pulsa Espacio para reproducir)?
choice /C SN /M "Abrir en Blender? [S/N]"
if errorlevel 2 exit /b 0
start "" %BLENDER% %BLEND%
