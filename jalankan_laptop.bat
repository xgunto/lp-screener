@echo off
REM Jalankan screener Strat A sekali (dipakai oleh Windows Task Scheduler).
cd /d "%~dp0"
if "%TELEGRAM_BOT_TOKEN%"=="" (
  echo TELEGRAM_BOT_TOKEN belum diisi. Lihat PANDUAN.md bagian laptop.
)
python screener_strat_a.py >> log_screener.txt 2>&1
