@echo off
REM Cadangan sederhana: jalankan screener Strat A setiap 1 jam terus-menerus.
REM Biarkan jendela ini tetap terbuka. Tutup jendela untuk berhenti.
cd /d "%~dp0"
:loop
echo [%date% %time%] Menjalankan screener...
python screener_strat_a.py
echo Menunggu 1 jam...
timeout /t 3600 /nobreak > nul
goto loop
