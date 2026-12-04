"""شروع هوشیار — python3 main.py [--demo]"""
import os
import sys
import threading
import time

import config as C


def _open_browser_later():
    """بعد از بالا آمدن سرور، مرورگر ویندوز را باز می‌کند (بی‌سروصدا)."""
    def try_open():
        time.sleep(1.2)
        url = "http://127.0.0.1:{}".format(C.PORT)
        for cmd in (
            ["explorer.exe", url],
            ["cmd.exe", "/c", "start", "", url],
            ["xdg-open", url],
        ):
            try:
                import subprocess
                if subprocess.run(cmd, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,
                                  timeout=5).returncode == 0:
                    return
            except Exception:
                continue
    if os.environ.get("HOOSHYAR_NO_OPEN"):
        return
    threading.Thread(target=try_open, daemon=True).start()


def main():
    demo = "--demo" in sys.argv
    if not C.API_KEY and not demo:
        print("!! کلید GLM_API_KEY تنظیم نشده — مهارت‌های آفلاین کار می‌کنند ولی گفتگوی آزاد نه.")
        print("   راه: export GLM_API_KEY=... یا کلید را داخل config.py بگذار.")
    import uvicorn
    from server import app
    print("=" * 50)
    if demo:
        print("  حالت دمو — بدون میکروفون؛ سناریوی نمایشی با صدای واقعی")
    print("  هوشیار روشن شد:  http://127.0.0.1:{}".format(C.PORT))
    print("  مرورگر ویندوز خودکار باز می‌شود (اگر نشد، آدرس را دستی باز کن)")
    print("=" * 50)
    _open_browser_later()
    uvicorn.run(app, host=C.HOST, port=C.PORT, log_level="warning")


if __name__ == "__main__":
    main()
