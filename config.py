"""تنظیمات هوشیار — همه‌چیز از یک جا."""
import os

# ---------- مغز ابری (GLM) ----------
# کلید را یا با export GLM_API_KEY=... بده یا همین‌جا داخل گیومه بنویس
API_KEY = os.environ.get("GLM_API_KEY", "")
BASE_URL = "https://api.z.ai/api/paas/v4"
MODEL = "glm-4.5-flash"

# ---------- گفتار به متن (Google، دوزبانه) ----------
STT_LANGS = ["fa-IR", "en-US"]

# ---------- متن به گفتار (edge-tts) ----------
TTS_VOICE_FA = "fa-IR-DilaraNeural"      # دلاوه (زن)
TTS_VOICE_FARID = "fa-IR-FaridNeural"    # فرید (مرد)
TTS_VOICE_EN = "en-US-JennyNeural"

# ---------- میکروفون (PulseAudio / WSLg) ----------
MIC_RATE = 16000        # نمونه بر ثانیه
RMS_SPEECH = 800        # آستانهٔ شروع گفتار (حساسیت میک؛ کم/زیادش کن تا جور شود)
SILENCE_MS = 1300       # این‌قدر سکوت یعنی حرفت تمام شده
MAX_UTTER_S = 15        # سقف طول یک جملهٔ گفتاری

# ---------- وب‌سرور محلی ----------
HOST = "127.0.0.1"
PORT = 8765

# ---------- دوربین شبکه (مایل ۲) — HiLook / Hikvision ----------
# ۱) آی‌پی دوربین را پیدا کن (اپ SADP ویندوز، یا لیست دستگاه‌های مودم)
#    پیش‌فرض کارخانه: 192.168.1.64 — کاربر: admin و پسوردی که موقع فعال‌سازی ساختی
# ۲) تست سریع قبل از هر چیز:
#    ffplay "rtsp://admin:پسورد@آی‌پی:554/Streaming/Channels/102"
# ۳) بعد CAM_ENABLED را True کن و برنامه را دوباره اجرا کن
CAM_ENABLED = os.environ.get("HOOSHYAR_CAM", "") == "1"
CAM_USER = "admin"
CAM_PASS = ""                # پسورد دوربین را اینجا بگذار
CAM_IP = "192.168.1.64"      # آی‌پی دوربین
CAM_PORT = 554
CAM_CHANNEL = "102"          # 101 = جریان اصلی ۵MP (سنگین) — 102 = جریان سبک (پیشنهادی)
CAM_URL = os.environ.get("HOOSHYAR_CAM_URL", "")   # اگر آدرس کامل RTSP داری مستقیم همین‌جا

# تشخیص و شناسایی چهره
FACE_MATCH_THRESHOLD = 0.363   # آستانهٔ شباهت SFace (کاسموسین) — بزرگ‌تر = سخت‌گیرتر
OWNER_LABEL = "مالک"
STRANGER_LABEL = "غریبه"

# ---------- مسیر داده‌ها ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
MODELS_DIR = os.path.join(BASE_DIR, "models")
NOTES_FILE = os.path.join(DATA_DIR, "notes.json")
REMINDERS_FILE = os.path.join(DATA_DIR, "reminders.json")
FACES_FILE = os.path.join(DATA_DIR, "faces.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")


def cam_url():
    """آدرس RTSP نهایی — اگر CAM_URL دستی پر شده باشد همان برنده است."""
    if CAM_URL:
        return CAM_URL
    return "rtsp://{}:{}@{}:{}/Streaming/Channels/{}".format(
        CAM_USER, CAM_PASS, CAM_IP, CAM_PORT, CAM_CHANNEL)
