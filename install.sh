#!/usr/bin/env bash
# نصب هوشیار روی WSL (اوبونتو) — یک بار اجرا کن
set -e
cd "$(dirname "$0")"

echo "[1/4] بسته‌های سیستمی (ffmpeg و pulseaudio-utils)…"
sudo apt-get install -y ffmpeg pulseaudio-utils >/dev/null 2>&1 \
  || { sudo apt update -qq && sudo apt install -y ffmpeg pulseaudio-utils; }

echo "[2/4] محیط مجازی پایتون…"
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo "[3/4] تست صدا…"
command -v parecord >/dev/null && echo "      میکروفون: OK" || echo "      هشدار: parecord پیدا نشد"
command -v paplay   >/dev/null && echo "      اسپیکر:   OK" || echo "      هشدار: paplay پیدا نشد"
command -v ffmpeg   >/dev/null && echo "      ffmpeg:   OK" || echo "      هشدار: ffmpeg پیدا نشد"

echo "[4/4] تمام."
echo ""
echo "قدم بعدی — کلید مغز ابری:"
echo "      export GLM_API_KEY=کلید-تو"
echo "یا کلید را داخل فایل config.py بنویس."
echo ""
echo "اجرا:"
echo "      bash run.sh          # حالت واقعی (میکروفون + دوربین‌مانیتور)"
echo "      bash run.sh --demo   # حالت دمو (بدون میکروفون، سناریوی نمایشی)"
