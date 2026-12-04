"""حلقهٔ گفتگوی هوشیار — نیم‌دوپلکس: هرگز همزمان ضبط و پخش نمی‌کنیم.

مسیر هر نوبت: گوش‌دادن → گفتار‌به‌متن → (مهارت یا مغز ابری با استریم)
→ جمله‌جمله ساخت صدا و پخش → آمار تأخیر → نوبت بعدی.
"""
import os
import re
import threading
import time
import tempfile

import config as C
from audio import record_utterance
import stt as stt_mod
from brain import Brain
from tts import text_to_wav, Player
import skills

SENT_END = ".!؟?؛\n…"


class Assistant:
    def __init__(self, emit):
        self.emit = emit or (lambda ev, data=None: None)
        self.brain = Brain()
        self.player = Player()
        self.state = "idle"
        self.call_active = False
        self.abort = False
        self.muted = False
        self.voice_fa = C.TTS_VOICE_FA          # از تنظیمات UI عوض می‌شود
        self.stt_langs = list(C.STT_LANGS)      # ترتیب زبان‌های استت
        self._last_stt_ms = 0
        self._tmp = os.path.join(tempfile.gettempdir(), "hooshyar_tts")
        os.makedirs(self._tmp, exist_ok=True)

    # ---------- فرمان‌های بیرونی ----------
    def command(self, cmd, val=None):
        if cmd == "start":
            if self.call_active:
                return
            self.thread = threading.Thread(target=self._call_loop, daemon=True)
            self.thread.start()
        elif cmd == "stop":
            self.abort = True
            self.player.clear()
        elif cmd == "mute":
            self.muted = bool(val)
        elif cmd == "voice":
            if val:
                self.voice_fa = val
        elif cmd == "lang":
            if val:
                self.stt_langs = list(val)

    def _emit_state(self, s):
        self.state = s
        self.emit("state", s)

    # ---------- حلقهٔ تماس (واقعی) ----------
    def _call_loop(self):
        self._call_init()
        self._say_text("سلام! من هوشیارم؛ تماس برقرار شد و گوشی را برداشتی. با من حرف بزن.")
        while not self.abort:
            line = self._listen()
            if line is None or self.abort:
                break
            if line == "":
                continue          # نویز بود؛ دوباره گوش می‌دهیم
            if not self._process(line):
                break
        self._end_call()

    def _call_init(self):
        self.call_active = True
        self.abort = False
        self.brain.reset()                 # هر تماس، حافظهٔ تازه
        self.msgs = 0
        self.lat = []
        self.skills_used = set()
        self.call_start = time.time()
        self.emit("call_started", {})

    def _listen(self):
        """خروجی: متن کاربر / "" یعنی نویز / None یعنی قطع تماس."""
        self._emit_state("listening")
        while self.muted and not self.abort:
            self.emit("level", 0)
            time.sleep(0.2)
        if self.abort:
            return None
        try:
            pcm = record_utterance(
                on_level=lambda lv: self.emit("level", min(255, lv // 60)),
                abort=lambda: self.abort,
            )
        except FileNotFoundError:
            self.emit("toast", "میکروفون در دسترس نیست — pulseaudio-utils را نصب کن")
            self.abort = True
            return None
        if self.abort:
            return None
        if not pcm:
            return ""
        self._emit_state("thinking")
        t0 = time.time()
        try:
            text, lang = stt_mod.recognize(pcm, langs=self.stt_langs)
        except ConnectionError as e:
            self.emit("toast", str(e))
            return ""
        except Exception as e:
            self.emit("toast", "گفتار به متن خطا داد: " + str(e)[:60])
            return ""
        self._last_stt_ms = int((time.time() - t0) * 1000)
        if not text:
            self.emit("toast", "صدا واضح نبود — نزدیک‌تر بگو")
            return ""
        return text

    # ---------- یک نوبت گفتگو ----------
    def _process(self, text, canned=None):
        """جواب کاربر را می‌سازد و می‌گوید؛ خروجی False یعنی پایان تماس."""
        self.msgs += 1
        self.emit("user", text)
        stt_ms = self._last_stt_ms
        self._emit_state("thinking")
        t0 = time.time()
        lat = {"stt": stt_ms, "llm": None, "tts": None}
        end = False

        sk = skills.run(text)
        if sk:
            if sk.get("skill"):
                self.skills_used.add(sk["skill"])
            self.emit("skill", sk.get("skill", ""))
            if sk.get("event"):
                self.emit("toast", sk["event"])
            time.sleep(0.22)
            src = iter([sk["reply"]])
            end = sk.get("end", False)
        elif canned is not None:
            time.sleep(0.3)
            src = iter([canned])
        else:
            src = self.brain.stream(text)   # استریم واقعی مغز ابری

        def timed():
            for d in src:
                if lat["llm"] is None:
                    lat["llm"] = int((time.time() - t0) * 1000)
                    self.emit("llm_first", lat["llm"])
                yield d

        self._speak_stream(timed(), lat)
        return not end

    # ---------- جمله‌جمله صدا ----------
    def _speak_stream(self, toks, lat):
        self._emit_state("speaking")
        t0 = time.time()
        buf = ""
        no_tts = bool(os.environ.get("HOOSHYAR_NO_TTS"))

        def flush(sent):
            if not sent.strip():
                return
            def work():
                wav = None
                if not no_tts:
                    try:
                        wav = text_to_wav(sent, self._tmp, voice_fa=self.voice_fa)
                    except Exception as e:
                        print("[tts]", e)
                if lat["tts"] is None:
                    lat["tts"] = int((time.time() - t0) * 1000)
                    self.emit("tts_first", lat["tts"])
                self.player.play(wav, sent)
            threading.Thread(target=work, daemon=True).start()

        try:
            for tok in toks:
                if self.abort:
                    break
                self.emit("delta", tok)
                buf += tok
                while True:
                    idx = next((i for i, ch in enumerate(buf) if ch in SENT_END), None)
                    if idx is None:
                        break
                    sent, buf = buf[:idx + 1], buf[idx + 1:]
                    flush(sent.strip())
            if buf.strip():
                flush(buf.strip())
        except Exception as e:
            self.emit("toast", "مغز پاسخ نداد: " + str(e)[:70])
        self.player.wait_idle()
        self.emit("latency", lat)
        self.lat.append((lat["stt"] or 0) + (lat["llm"] or 0) + (lat["tts"] or 0))

    def _say_text(self, text):
        self._speak_stream(iter([text]), {"stt": 0, "llm": None, "tts": None})

    # ---------- پایان تماس ----------
    def _end_call(self):
        self.call_active = False
        self.player.clear()
        dur = int(time.time() - self.call_start)
        avg = round(sum(self.lat) / len(self.lat) / 1000, 2) if self.lat else None
        self.emit("call_ended", {
            "dur": dur, "msgs": self.msgs, "avg": avg,
            "skills": sorted(self.skills_used),
        })
        self._emit_state("idle")


# ---------- حالت دمو: بدون میکروفون، با مهارت و صدای واقعی ----------
DEMO_SCRIPT = [
    ("هوشیار، ساعت چنده؟", None),
    ("امروز چندمه به شمسی؟", None),
    ("منو می‌بینی؟",
     "هنوز چشم ندارم! در مایل ۲ دوربین شبکه‌ات وصل می‌شود و چهره‌ات را "
     "می‌شناسم؛ کارت دوربین در مرورگرت همین حالا آماده است."),
    ("یه یادداشت بگذار: فردا ساعت ۸ بیدارم کن", None),
    ("برای پروژه یه ایده تازه بده",
     "چند پیشنهاد: یکی، حالت صبحانه که هر روز هوا و برنامه روزت را بگوید. "
     "دو، حافظه چهره تا آشناهایی که دوربین می‌بیند را با اسم صدا بزنم. "
     "سه، کلید آفلاین با Ollama تا بدون اینترنت هم کنارت بمانم."),
    ("خداحافظ", None),
]


class DemoAssistant(Assistant):
    """تماس نمایشی: ورودی از سناریو می‌آید؛ مهارت‌ها و صدا واقعی‌اند."""

    def _call_loop(self):
        import random
        self._call_init()
        self._say_text("سلام! من هوشیارم؛ تماس برقرار شد و گوشی را برداشتی. با من حرف بزن.")
        for text, canned in DEMO_SCRIPT:
            if self.abort:
                break
            self._emit_state("listening")
            for _ in range(6):
                if self.abort:
                    break
                self.emit("level", random.randint(20, 220))
                time.sleep(0.12)
            self._last_stt_ms = random.randint(430, 640)
            if not self._process(text, canned):
                break
        self._end_call()
