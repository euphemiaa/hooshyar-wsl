"""مغز ابری — GLM با استریم توکن‌به‌توکن (سازگار با OpenAI API)."""
import json

import requests

import config as C

SYSTEM = (
    "تو «هوشیار» هستی، دستیار صوتی فارسی‌زبان روی کامپیوتر کاربر. "
    "لحن دوستانه و کوتاه داشته باش؛ جواب‌ها برای شنیدن هستند نه خواندن: "
    "حداکثر دو سه جمله، بدون مارک‌داون، بدون ایموجی، بدون فهرست شماره‌دار. "
    "اگر کاربر انگلیسی حرف زد انگلیسی جواب بده، وگرنه فارسی. "
    "اگر چیزی را نمی‌دانی صادقانه بگو."
)


class Brain:
    def __init__(self):
        self.history = []

    def reset(self):
        self.history = []

    def stream(self, user_text):
        """هر بار که یک تکه از جواب آمد، همان را می‌دهد (generator)."""
        msgs = (
            [{"role": "system", "content": SYSTEM}]
            + self.history[-12:]
            + [{"role": "user", "content": user_text}]
        )
        url = C.BASE_URL.rstrip("/") + "/chat/completions"
        r = requests.post(
            url,
            headers={"Authorization": "Bearer " + C.API_KEY},
            json={"model": C.MODEL, "messages": msgs, "stream": True, "temperature": 0.6},
            stream=True,
            timeout=(6, 60),
        )
        r.raise_for_status()
        full = []
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            try:
                obj = json.loads(payload)
            except json.JSONDecodeError:
                continue
            choices = obj.get("choices") or [{}]
            delta = (choices[0].get("delta") or {}).get("content")
            if delta:
                full.append(delta)
                yield delta
        text = "".join(full)
        if text:
            self.history += [
                {"role": "user", "content": user_text},
                {"role": "assistant", "content": text},
            ]
            self.history = self.history[-12:]
