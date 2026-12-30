@echo off
title FaceSculptorPro — Busto Humano Realista (CG Boost Workflow)
echo.
echo ==========================================================
echo   FaceSculptorPro v2 — Busto Humano Realista (Blender 5.1)
echo ==========================================================
echo   1. Reproducir video animado (120f @ 24fps + parpadeo)
echo   2. Abrir escena 3D en Blender (RealisticHead_Bust.blend)
echo   3. Abrir carpeta de renders (Clay + Skin + Mapas 2K)
echo.
set /p opt="Elegi una opcion [1-3] (Enter = 1): "
if "%opt%"=="" set opt=1
if "%opt%"=="1" start "" "%~dp0RealisticHead_Bust_animation.mp4"
if "%opt%"=="2" start "" "E:\blender.exe" "%~dp0RealisticHead_Bust.blend"
if "%opt%"=="3" explorer "%~dp0"
