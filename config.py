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
TTS_VOICE_FA = "fa-IR-DilaraNeural"
TTS_VOICE_EN = "en-US-JennyNeural"

# ---------- میکروفون (PulseAudio / WSLg) ----------
MIC_RATE = 16000        # نمونه بر ثانیه
RMS_SPEECH = 800        # آستانهٔ شروع گفتار (حساسیت میک؛ کم/زیادش کن تا جور شود)
SILENCE_MS = 1300       # این‌قدر سکوت یعنی حرفت تمام شده
MAX_UTTER_S = 15        # سقف طول یک جملهٔ گفتاری

# ---------- وب‌سرور محلی ----------
HOST = "127.0.0.1"
PORT = 8765

# ---------- مسیر داده‌ها ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
NOTES_FILE = os.path.join(DATA_DIR, "notes.json")
REMINDERS_FILE = os.path.join(DATA_DIR, "reminders.json")
