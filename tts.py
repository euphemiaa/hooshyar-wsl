"""متن به گفتار — edge-tts + پخش ترتیبی با paplay.

جمله‌ها جدا ساخته و جدا پخش می‌شوند تا اولین صدا با کمترین تأخیر بیرون بیاید.
اگر ffmpeg یا paplay نبود، برنامه نمی‌شکند: جمله با تأخیر شبیه‌سازی‌شده می‌گذرد.
"""
import asyncio
import os
import queue
import subprocess
import threading
import time

import edge_tts

import config as C

_PAPLAY_WARNED = False


def pick_voice(text: str, voice_fa=None) -> str:
    """متن لاتین‌زبان → صدای انگلیسی، متن فارسی → صدای فارسی انتخابی کاربر."""
    ascii_n = sum(1 for ch in text if ord(ch) < 128)
    return C.TTS_VOICE_EN if ascii_n > len(text) * 0.5 else (voice_fa or C.TTS_VOICE_FA)


def text_to_wav(text: str, tmp_dir: str, voice_fa=None):
    """ساخت فایل wav از متن؛ اگر صدا ساختنی نبود None برمی‌گرداند."""
    name = os.path.join(tmp_dir, "t%d.wav" % time.time_ns())
    mp3 = name + ".mp3"
    try:
        asyncio.run(edge_tts.Communicate(text, pick_voice(text, voice_fa)).save(mp3))
    except Exception as e:
        print("[tts] ساخت صدا ناموفق:", e)
        return None
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", mp3,
             "-ar", "24000", "-ac", "1", "-vn", name],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        print("[tts] ffmpeg پیدا نشد — بستهٔ ffmpeg را نصب کن")
        try:
            os.remove(mp3)
        except OSError:
            pass
        return None
    except subprocess.CalledProcessError as e:
        print("[tts] ffmpeg خطا داد:", e)
        try:
            os.remove(mp3)
        except OSError:
            pass
        return None
    try:
        os.remove(mp3)
    except OSError:
        pass
    return name


class Player:
    """صفٔ پخش ترتیبی — هرگز دو صدا همزمان پخش نمی‌شوند."""

    def __init__(self):
        self.q = queue.Queue()
        self.playing = False
        self._t = None

    def play(self, wav, sent=""):
        self.q.put((wav, sent))
        if not (self._t and self._t.is_alive()):
            self._t = threading.Thread(target=self._loop, daemon=True)
            self._t.start()

    def _loop(self):
        global _PAPLAY_WARNED
        while True:
            item = self.q.get()
            if item is None:
                return
            wav, sent = item
            self.playing = True
            if wav:
                try:
                    subprocess.run(
                        ["paplay", wav],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        check=False,
                    )
                except FileNotFoundError:
                    if not _PAPLAY_WARNED:
                        print("[player] paplay پیدا نشد — صدا پخش نمی‌شود، فقط شبیه‌سازی می‌شود")
                        _PAPLAY_WARNED = True
                    time.sleep(min(2.5, len(sent) / 12))
                except Exception as e:
                    print("[player]", e)
                try:
                    os.remove(wav)
                except OSError:
                    pass
            else:
                # صدا ساخته نشده؛ حداقل ریتم مکالمه حفظ شود
                time.sleep(min(2.5, len(sent) / 12))
            self.playing = False

    def busy(self):
        return self.playing or not self.q.empty()

    def wait_idle(self):
        while self.busy():
            time.sleep(0.04)

    def clear(self):
        while True:
            try:
                wav, _ = self.q.get_nowait()
            except queue.Empty:
                return
            if wav:
                try:
                    os.remove(wav)
                except OSError:
                    pass
