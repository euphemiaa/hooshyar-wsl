"""مهارت‌های آفلاین هوشیار — ساعت، تاریخ شمسی، یادداشت، یادآور، وضعیت سیستم، بازی.

اگر این‌جا جواب پیدا نشد، حرف به مغز ابری می‌رود.
"""
import datetime
import json
import os
import random
import re
import threading
import time

import jdatetime

import config as C

FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(x):
    return str(x).translate(FA)


JMONTH = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
          "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
JWEEK = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنج‌شنبه", "جمعه", "شنبه", "یکشنبه"]

os.makedirs(C.DATA_DIR, exist_ok=True)


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def gregorian_to_jalali(gy, gm, gd):
    """تبدیل تاریخ میلادی به شمسی — با کتابخانهٔ استاندارد jdatetime."""
    j = jdatetime.date.fromgregorian(date=datetime.date(gy, gm, gd))
    return j.year, j.month, j.day


def _date_reply():
    n = datetime.datetime.now()
    jy, jm, jd = gregorian_to_jalali(n.year, n.month, n.day)
    return "امروز {}، {} {} {} است.".format(
        JWEEK[n.weekday()], fa(jd), JMONTH[jm - 1], fa(jy))


def _sysinfo():
    try:
        load = open("/proc/loadavg").read().split()[0]
        mem = {}
        for line in open("/proc/meminfo"):
            k, _, v = line.partition(":")
            mem[k.strip()] = int(v.strip().split()[0])
        pct = (mem["MemTotal"] - mem["MemAvailable"]) * 100 // mem["MemTotal"]
        return "بار پردازنده {} و حافظه {} درصد پر است.".format(fa(load), fa(pct))
    except Exception:
        return "حالا نمی‌توانم وضعیت سیستم را بخوانم."


def run(text):
    """اگر مهارت آفلاین جواب داشت: دیکشنری جواب؛ وگرنه None."""
    t = (text or "").strip()
    tl = t.lower()

    # پایان تماس
    if re.search(r"خداحافظ|خدافیس|بای بای|goodbye|bye ?bye", tl):
        return {"reply": "خداحافظ! هر وقت خواستی تماس بگیر.",
                "end": True, "skill": "پایان تماس"}

    # ساعت
    if re.search(r"ساعت چنده|ساعت چند|چند شد|چند وقت شد|what.?s the time|what time", tl):
        n = datetime.datetime.now()
        return {"reply": "ساعت {} است.".format(fa(n.strftime("%H:%M"))),
                "skill": "ساعت"}

    # تاریخ شمسی
    if re.search(r"تاریخ|چندمه|چه روزی|چند شنبه|چه شنبه|what date|what day", tl):
        return {"reply": _date_reply(), "skill": "تاریخ شمسی"}

    # یادداشت جدید
    m = re.search(r"یادداشت (?:کن|بگذار|بساز)\s*:?\s*(.*)", t)
    if m and m.group(1).strip():
        notes = _load(C.NOTES_FILE, [])
        notes.append({"text": m.group(1).strip(),
                      "ts": datetime.datetime.now().isoformat(timespec="seconds")})
        _save(C.NOTES_FILE, notes)
        return {"reply": "ثبت شد؛ یادداشتت محفوظ است.",
                "event": "یادداشت ذخیره شد", "skill": "یادداشت"}

    # خواندن یادداشت‌ها
    if re.search(r"یادداشت", tl):
        notes = _load(C.NOTES_FILE, [])
        if not notes:
            return {"reply": "فعلاً یادداشتی نداری.", "skill": "یادداشت"}
        body = "، ".join(n["text"] for n in notes[-5:])
        return {"reply": "{} یادداشت داری؛ آخرین‌ها: {}".format(fa(len(notes)), body),
                "skill": "یادداشت"}

    # یادآور
    m = re.search(r"(?:یادم بنداز|یادآور|یاداوری کن|بیدارم کن)\s*:?\s*(.*)", t)
    if m:
        rest = (m.group(1) or t).strip()
        hour = re.search(r"ساعت\s+(\d{1,2})(?::(\d{2}))?", rest)
        if hour:
            hh = int(hour.group(1))
            mm = int(hour.group(2) or 0)
            if "فردا" in rest:
                day = 1
            elif "پسفردا" in rest or "پس فردا" in rest:
                day = 2
            else:
                day = 0
            now = datetime.datetime.now()
            due = now.replace(hour=hh % 24, minute=mm, second=0, microsecond=0) \
                     + datetime.timedelta(days=day)
            if due <= now:
                due += datetime.timedelta(days=1)
            rems = _load(C.REMINDERS_FILE, [])
            rems.append({"text": rest, "due": due.isoformat(timespec="seconds"),
                         "fired": False})
            _save(C.REMINDERS_FILE, rems)
            return {"reply": "ثبت شد؛ یادآور {} فعال است.".format(fa("%02d:%02d" % (hh, mm))),
                    "event": "یادآور ذخیره شد: {}".format(rest), "skill": "یادآور"}
        return {"reply": "ساعتش را هم بگو؛ مثلاً: یادم بنداز فردا ساعت ۸ بیدارم کن.",
                "skill": "یادآور"}

    # وضعیت سیستم
    if re.search(r"وضعیت سیستم|حالت سیستم|حافظه چقدر|سیستم چطوره", tl):
        return {"reply": _sysinfo(), "skill": "وضعیت سیستم"}

    # بازی‌ها
    if re.search(r"تاس", tl):
        return {"reply": "تاس انداختم: {}".format(fa(random.randint(1, 6))),
                "skill": "تاس"}
    if re.search(r"سکه|شیر یا خط", tl):
        return {"reply": "شیر آمد!" if random.random() < 0.5 else "خط آمد!",
                "skill": "سکه"}

    return None


def start_reminder_checker(emit):
    """هر ۱۵ ثانیه یادآورهای سررسید را از روی فایل چک و اعلام می‌کند."""
    def loop():
        while True:
            try:
                rems = _load(C.REMINDERS_FILE, [])
                changed = False
                now = datetime.datetime.now()
                for r in rems:
                    if not r.get("fired"):
                        due = datetime.datetime.fromisoformat(r["due"])
                        if due <= now:
                            r["fired"] = True
                            changed = True
                            emit("toast", "یادآور: " + r["text"])
                if changed:
                    _save(C.REMINDERS_FILE, rems)
            except Exception as e:
                print("[reminders]", e)
            time.sleep(15)
    threading.Thread(target=loop, daemon=True).start()
