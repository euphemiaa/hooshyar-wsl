"""وب‌سرور محلی هوشیار — صفحهٔ UI + کانال WebSocket زنده + استریم دوربین."""
import asyncio
import json
import os
import sys

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response, StreamingResponse

import config as C
import skills
from assistant import Assistant, DemoAssistant
from camera import camera, start as cam_start

BASE = os.path.dirname(os.path.abspath(__file__))
DEMO = "--demo" in sys.argv

app = FastAPI()


class Hub:
    """همهٔ رویدادهای موتور را به همهٔ مرورگرهای باز می‌فرستد."""

    def __init__(self):
        self.conns = set()
        self.loop = None

    def broadcast(self, ev, data=None):
        if not self.loop or not self.conns:
            return
        payload = json.dumps({"ev": ev, "data": data}, ensure_ascii=False)
        for ws in list(self.conns):
            asyncio.run_coroutine_threadsafe(self._send(ws, payload), self.loop)

    async def _send(self, ws, payload):
        try:
            await ws.send_text(payload)
        except Exception:
            self.conns.discard(ws)


hub = Hub()
assistant = DemoAssistant(hub.broadcast) if DEMO else Assistant(hub.broadcast)


# ---------- تنظیمات ماندگار (صدا و زبان) ----------
def load_settings():
    try:
        with open(C.SETTINGS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(s):
    os.makedirs(C.DATA_DIR, exist_ok=True)
    with open(C.SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)


def apply_settings():
    s = load_settings()
    if s.get("voice_fa"):
        assistant.command("voice", s["voice_fa"])
    if s.get("stt_langs"):
        assistant.command("lang", s["stt_langs"])


def handle_settings(key, val):
    """صدا، زبان و مغز از همین‌جا واقعاً عوض می‌شوند."""
    s = load_settings()
    val = str(val or "")
    if key == "voice":
        v = C.TTS_VOICE_FARID if "فرید" in val else C.TTS_VOICE_FA
        assistant.command("voice", v)
        s["voice_fa"] = v
        save_settings(s)
        hub.broadcast("toast", "صدا: " + ("فرید (مرد)" if "فرید" in val else "دلاوه (زن)"))
    elif key == "lang":
        langs = {"فارسی": ["fa-IR"], "انگلیسی": ["en-US"],
                 "دوزبانه": ["fa-IR", "en-US"]}.get(val, C.STT_LANGS)
        assistant.command("lang", langs)
        s["stt_langs"] = langs
        save_settings(s)
        hub.broadcast("toast", "زبان ورودی: " + val)
    elif key == "brain":
        hub.broadcast("toast", "مغز آفلاین در مایل ۴ وصل می‌شود (فعلاً ابری GLM)")


@app.on_event("startup")
async def _startup():
    hub.loop = asyncio.get_running_loop()
    skills.start_reminder_checker(hub.broadcast)
    apply_settings()
    cam_start(hub.broadcast)


@app.get("/")
def index():
    return FileResponse(os.path.join(BASE, "ui", "index.html"))


@app.get("/cam.mjpeg")
def cam():
    """استریم زندهٔ دوربین — اگر دوربین وصل نباشد ۵۰۱ و UI جای‌نگه‌دار می‌ماند."""
    if not camera.alive:
        return Response(status_code=501,
                        content="camera disabled — CAM_ENABLED/CAM_URL را در config.py تنظیم کن")
    return StreamingResponse(camera.mjpeg(),
                             media_type="multipart/x-mixed-replace; boundary=frame")


@app.websocket("/ws")
async def ws_sock(ws: WebSocket):
    await ws.accept()
    hub.conns.add(ws)
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            cmd = msg.get("cmd")
            if cmd == "start":
                assistant.command("start")
            elif cmd == "stop":
                assistant.command("stop")
            elif cmd == "mute":
                assistant.command("mute", msg.get("val"))
            elif cmd == "settings":
                handle_settings(msg.get("key"), msg.get("val"))
            elif cmd == "enroll":
                result = camera.enroll()
                hub.broadcast("toast", result)
                if "ثبت شد" in result:
                    hub.broadcast("face_enrolled", True)
    except WebSocketDisconnect:
        hub.conns.discard(ws)
    except Exception:
        hub.conns.discard(ws)
