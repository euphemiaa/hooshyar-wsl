#!/usr/bin/env bash
# نصب هوشیار روی WSL (اوبونتو) — یک بار اجرا کن
set -e
cd "$(dirname "$0")"

echo "[1/5] بسته‌های سیستمی (ffmpeg و pulseaudio-utils)…"
sudo apt-get install -y ffmpeg pulseaudio-utils >/dev/null 2>&1 \
  || { sudo apt update -qq && sudo apt install -y ffmpeg pulseaudio-utils; }

echo "[2/5] محیط مجازی پایتون…"
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo "[3/5] مدل‌های تشخیص و شناسایی چهره…"
mkdir -p models
[ -s models/face_detection_yunet_2023mar.onnx ] || curl -sL -o models/face_detection_yunet_2023mar.onnx \
  https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
[ -s models/face_recognition_sface_2021dec.onnx ] || curl -sL -o models/face_recognition_sface_2021dec.onnx \
  https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx
ls -la models | grep onnx >/dev/null && echo "      مدل‌ها: OK" || echo "      هشدار: دانلود مدل ناموفق — اینترنت را چک کن"

echo "[4/5] تست صدا…"
command -v parecord >/dev/null && echo "      میکروفون: OK" || echo "      هشدار: parecord پیدا نشد"
command -v paplay   >/dev/null && echo "      اسپیکر:   OK" || echo "      هشدار: paplay پیدا نشد"
command -v ffmpeg   >/dev/null && echo "      ffmpeg:   OK" || echo "      هشدار: ffmpeg پیدا نشد"

echo "[5/5] تمام."
echo ""
echo "قدم بعدی — کلید مغز ابری:"
echo "      export GLM_API_KEY=کلید-تو"
echo "یا کلید را داخل فایل config.py بنویس."
echo ""
echo "اجرا:"
echo "      bash run.sh          # حالت واقعی (میکروفون + دوربین‌مانیتور)"
echo "      bash run.sh --demo   # حالت دمو (بدون میکروفون، سناریوی نمایشی)"
