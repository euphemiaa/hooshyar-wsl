"""ضبط صدا از PulseAudio (WSLg) + تشخیص پایان حرف با آستانهٔ بلندی صدا.

نیم‌دوپلکس: parecord فقط موقع گوش‌دادن باز می‌شود و بلافاصله بسته می‌شود،
پس صدای خود اسپیکر هرگز وارد ضبط نمی‌شود.
"""
import audioop
import subprocess
import time

import config as C

CHUNK_MS = 60
CHUNK_BYTES = C.MIC_RATE * CHUNK_MS // 1000 * 2   # s16le تک‌کانال
PREROLL_CHUNKS = 10                                # ~۰٫۶ ثانیه پیش‌زمینه


def _rms(data: bytes) -> int:
    try:
        return audioop.rms(data, 2)
    except Exception:
        return 0


def record_utterance(on_level=None, abort=None):
    """تا شروع صدا گوش می‌دهد، بعد تا سکوت ادامه می‌دهد.

    خروجی: بایت‌های خام PCM (s16le، مونو، ۱۶ کیلوهرتز).
    اگر فقط نویز بود رشتهٔ خالی برمی‌گردد.
    """
    proc = subprocess.Popen(
        ["parecord", "--raw", "--format=s16le", f"--rate={C.MIC_RATE}", "--channels=1"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        preroll = []
        started = False
        chunks = []
        last_voice = time.time()
        t_open = time.time()
        while True:
            if abort and abort():
                return b""
            data = proc.stdout.read(CHUNK_BYTES)
            if not data or len(data) < CHUNK_BYTES:
                break
            level = _rms(data)
            if on_level:
                on_level(level)
            if not started:
                preroll.append(data)
                if len(preroll) > PREROLL_CHUNKS:
                    preroll.pop(0)
                if level >= C.RMS_SPEECH:
                    started = True
                    chunks = list(preroll)
                    last_voice = time.time()
            else:
                chunks.append(data)
                if level >= C.RMS_SPEECH:
                    last_voice = time.time()
                elif (time.time() - last_voice) * 1000 >= C.SILENCE_MS:
                    break
            if time.time() - t_open > C.MAX_UTTER_S + 5:
                break
        return b"".join(chunks) if started else b""
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=1)
        except Exception:
            proc.kill()
