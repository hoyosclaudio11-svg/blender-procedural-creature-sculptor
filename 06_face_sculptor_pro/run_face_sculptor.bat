@echo off
title FaceSculptorPro v2 — Generar Busto Humano Realista
set BLENDER=E:\blender.exe
echo Esculpiendo cabeza y busto realista (CG Boost Workflow + Piel + Video MP4)...
"%BLENDER%" --factory-startup --background --python "%~dp0sculpt_realistic_head.py"
echo.
echo Listo! Archivos en output\RealisticHead_Bust\
pause
