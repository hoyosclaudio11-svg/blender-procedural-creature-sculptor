@echo off
title Pack de 5 Mini-Jefes RPG - Videos y Blender
color 0B
:MENU
cls
echo ============================================================
echo        PACK DE 5 MINI-JEFES DE RPG DE ACCION (MP4 / 3D)
echo ============================================================
echo  1. Ver Video - Boss 01: Tejedora del Abismo (Aracnido)
echo  2. Ver Video - Boss 02: Coloso de Magma (Golem Volcanico)
echo  3. Ver Video - Boss 03: Guiverno de Ceniza (Dragon Alado)
echo  4. Ver Video - Boss 04: Leviatan Tentacular (Kraken Abisal)
echo  5. Ver Video - Boss 05: Segador Osario (Demonio Esqueletico)
echo  6. Abrir carpeta de TODOS los videos (Videos_MP4)
echo  0. Salir
echo ============================================================
set /p op=Elegi una opcion (0-6): 
if "%op%"=="1" start "" "%~dp0Videos_MP4\Boss01_AbyssalArachnid_animation.mp4" & goto MENU
if "%op%"=="2" start "" "%~dp0Videos_MP4\Boss02_ObsidianGolem_animation.mp4" & goto MENU
if "%op%"=="3" start "" "%~dp0Videos_MP4\Boss03_AshboneWyvern_animation.mp4" & goto MENU
if "%op%"=="4" start "" "%~dp0Videos_MP4\Boss04_AbyssalKraken_animation.mp4" & goto MENU
if "%op%"=="5" start "" "%~dp0Videos_MP4\Boss05_HollowBoneReaper_animation.mp4" & goto MENU
if "%op%"=="6" explorer "%~dp0Videos_MP4" & goto MENU
if "%op%"=="0" exit /b
goto MENU
