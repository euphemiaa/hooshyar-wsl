"""وب‌سرور محلی هوشیار — صفحهٔ UI + کانال WebSocket زنده."""
import asyncio
import json
import os
import sys

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response

import skills
from assistant import Assistant, DemoAssistant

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


@app.on_event("startup")
async def _startup():
    hub.loop = asyncio.get_running_loop()
    skills.start_reminder_checker(hub.broadcast)


@app.get("/")
def index():
    return FileResponse(os.path.join(BASE, "ui", "index.html"))


@app.get("/cam.mjpeg")
def cam():
    # مایل ۲: پیش‌نمایش RTSP دوربین شبکه اینجا سرو می‌شود
    return Response(status_code=501, content="camera not connected yet (M2)")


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
                # فعلاً نمایشی؛ در مایل ۴ کلید مغز آفلاین همین‌جا وصل می‌شود
                hub.broadcast("toast", "تنظیمات ذخیره شد (اعمال در مایل ۴)")
    except WebSocketDisconnect:
        hub.conns.discard(ws)
    except Exception:
        hub.conns.discard(ws)
