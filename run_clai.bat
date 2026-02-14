@echo off
Title Forge AI Launcher
echo =====================
echo  STARTING FORGE AI
echo =====================

REM Provjeri postoji li Python virtualno okruženje
if not exist ".venv" (
    echo [!] Virtualno okruzenje nije pronadeno.
    echo [!] Pokreni 'install_scripts/setup.ps1' prvo!
    pause
    exit /b
)

REM Aktiviraj venv i pokreni skriptu
call .venv\Scripts\activate
python clai.py chat
pause
