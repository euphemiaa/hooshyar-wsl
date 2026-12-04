"""گفتار به متن — Google Web Speech، دوزبانه (فارسی و انگلیسی)."""
import speech_recognition as sr

import config as C

_rec = sr.Recognizer()


def recognize(pcm: bytes, langs=None):
    """خروجی: (متن، زبان). اگر چیزی شنیده نشد: ("", None).
    langs: ترتیب امتحان زبان‌ها (از تنظیمات UI)."""
    if not pcm:
        return "", None
    audio = sr.AudioData(pcm, C.MIC_RATE, 2)
    for lang in (langs or C.STT_LANGS):
        try:
            text = _rec.recognize_google(audio, language=lang)
        except sr.UnknownValueError:
            continue
        except sr.RequestError:
            raise ConnectionError("سرویس گفتار به متن در دسترس نیست — اینترنت را چک کن")
        if text and text.strip():
            return text.strip(), lang
    return "", None
