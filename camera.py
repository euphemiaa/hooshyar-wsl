"""مایل ۲ — دوربین شبکه (RTSP) + تشخیص و شناسایی چهره، همه با OpenCV.

- جریان RTSP دوربین (HiLook/Hikvision) در یک ترد پشت‌صحنه خوانده می‌شود؛
  همیشه فقط آخرین فریم نگه داشته می‌شود تا تأخیر پیش‌نمایش کم بماند.
- با YuNet چهره‌ها پیدا و روی فریم کادر سبز/نارنجی کشیده می‌شود.
- با SFace چهرهٔ ثبت‌شدهٔ مالک شناسایی می‌شود؛ برچسب فارسی از طریق
  WebSocket به مرورگر می‌رود و کنار کادر نشان داده می‌شود.
- اگر مدل‌ها یا دوربین در دسترس نباشد، برنامه نمی‌شکند؛ فقط وضعیت اعلام می‌شود.
"""
import json
import os
import threading
import time

import cv2
import numpy as np

import config as C

# YuNet/SFace در ۳۲۰px سبک‌اند؛ تک‌نخی هم پایدارتر است هم روی WSL کافی است
cv2.setNumThreads(1)

YUNET_PATH = os.path.join(C.MODELS_DIR, "face_detection_yunet_2023mar.onnx")
SFACE_PATH = os.path.join(C.MODELS_DIR, "face_recognition_sface_2021dec.onnx")

# برچسب‌ها فقط از طریق WebSocket به مرورگر می‌روند (فارسی در مرورگر رندر می‌شود)


class Camera:
    def __init__(self, emit=None):
        self.emit = emit or (lambda ev, data=None: None)
        self.cap = None
        self.frame = None                 # آخرین فریم خام
        self.lock = threading.Lock()
        self.net_lock = threading.Lock()  # شبکه‌های عصبی همزمان استفاده نشوند
        self.det = None                   # YuNet
        self.rec = None                   # SFace
        self.owner_feats = []             # بردارهای چهرهٔ ثبت‌شدهٔ مالک
        self.thread = None
        self.alive = False
        self.running = False              # دوربین واقعاً وصل است
        self._last_face_ev = 0.0
        self._warned = 0
        self._load_faces()

    # ---------- ابزار ----------
    def _load_faces(self):
        try:
            with open(C.FACES_FILE, encoding="utf-8") as f:
                self.owner_feats = [np.array(x, dtype=np.float32).reshape(1, -1)
                                    for x in json.load(f)]
        except Exception:
            self.owner_feats = []

    def _save_faces(self):
        os.makedirs(C.DATA_DIR, exist_ok=True)
        with open(C.FACES_FILE, "w", encoding="utf-8") as f:
            json.dump([x.tolist() for x in self.owner_feats], f)

    def _models_ready(self):
        return os.path.exists(YUNET_PATH) and os.path.exists(SFACE_PATH)

    def _open(self):
        url = C.cam_url()
        cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap if cap.isOpened() else None

    def _warn(self, msg, every=30):
        now = time.time()
        if now - self._warned > every:
            self._warned = now
            self.emit("toast", msg)

    # ---------- چرخهٔ حیات ----------
    def start(self):
        if self.alive:
            return
        if not self._models_ready():
            self.emit("toast", "مدل‌های چهره نیستند — bash install.sh را دوباره اجرا کن")
            return
        self.det = cv2.FaceDetectorYN.create(YUNET_PATH, "", (320, 320),
                                             score_threshold=0.65)
        self.rec = cv2.FaceRecognizerSF.create(SFACE_PATH, "")
        self.alive = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.alive = False
        self.running = False
        if self.cap:
            self.cap.release()
            self.cap = None

    def _loop(self):
        fails = 0
        while self.alive:
            if self.cap is None:
                self.cap = self._open()
                if self.cap is None:
                    self.running = False
                    self._warn("دوربین وصل نشد — CAM_IP و CAM_PASS در config.py را چک کن")
                    time.sleep(3)
                    continue
            ok, frame = self.cap.read()
            if not ok:
                fails += 1
                if fails > 20:
                    self.cap.release()
                    self.cap = None
                    fails = 0
                time.sleep(0.15)
                continue
            fails = 0
            self.running = True
            with self.lock:
                self.frame = frame
            self._process(frame)

    # ---------- بینایی ----------
    def _process(self, frame):
        h, w = frame.shape[:2]
        rgb = cv2.resize(frame, (320, max(1, int(320 * h / w))))
        with self.net_lock:
            self.det.setInputSize((rgb.shape[1], rgb.shape[0]))
            _, faces = self.det.detect(rgb)
        best = None
        if faces is not None and len(faces) > 0:
            best = max(faces.tolist(), key=lambda f: f[2] * f[3])
            fx, fy, fw, fh = best[:4]
            scale = w / rgb.shape[1]
            # مختصات جعبه + لندمارک‌ها همه به مقیاس فریم کامل (نمره، آخری، مقیاس نمی‌شود)
            face_full = list(best)
            face_full[0:14] = [v * scale for v in best[0:14]]
            box = (int(fx * scale), int(fy * scale),
                   int(fw * scale), int(fh * scale))
            label, conf = self._identify(frame, face_full)
            x, y, bw, bh = box
            # کادر و برچسب را مرورگر با رویداد face می‌کشد؛ اینجا فقط استریم تصویر
            self._emit_face(box, label, conf, w, h)
        else:
            self._emit_face(None, None, None, w, h)

    def _identify(self, frame, face):
        """خروجی: (برچسب، درصد شباهت یا None)."""
        if not self.owner_feats:
            return None, None
        try:
            with self.net_lock:
                aligned = self.rec.alignCrop(frame, np.array(face, dtype=np.float32))
                feat = self.rec.feature(aligned)
                scores = [float(self.rec.match(feat, np.asarray(f, dtype=np.float32).reshape(1, -1),
                                               cv2.FaceRecognizerSF_FR_COSINE))
                          for f in self.owner_feats]
            s = max(scores)
            if s >= C.FACE_MATCH_THRESHOLD:
                return C.OWNER_LABEL, min(99.9, 50 + s * 55)
            return C.STRANGER_LABEL, min(99.9, 50 + s * 55) if s > 0 else None
        except Exception:
            return None, None

    def _emit_face(self, box, label, conf, w, h):
        now = time.time()
        if box is None and now - self._last_face_ev < 1.0:
            return
        if box is not None and now - self._last_face_ev < 0.25:
            return
        self._last_face_ev = now
        if box is None:
            self.emit("face", None)
            return
        x, y, bw, bh = box
        self.emit("face", {
            "x": round(100 * x / w, 1), "y": round(100 * y / h, 1),
            "w": round(100 * bw / w, 1), "h": round(100 * bh / h, 1),
            "label": label or "", "conf": round(conf) if conf else None,
        })

    # ---------- ثبت چهرهٔ مالک ----------
    def enroll(self):
        """چهرهٔ بزرگ‌ترین شخص فعلی را به‌عنوان مالک ثبت می‌کند."""
        if not self._models_ready():
            return "مدل‌های چهره نیستند — bash install.sh را دوباره اجرا کن"
        if self.det is None or self.rec is None:
            return "دوربین آماده نیست"
        with self.lock:
            frame = None if self.frame is None else self.frame.copy()
        if frame is None:
            return "هنوز تصویری از دوربین نرسیده — چند ثانیه بعد دوباره"
        h, w = frame.shape[:2]
        rgb = cv2.resize(frame, (320, max(1, int(320 * h / w))))
        with self.net_lock:
            self.det.setInputSize((rgb.shape[1], rgb.shape[0]))
            _, faces = self.det.detect(rgb)
        if faces is None or len(faces) == 0:
            return "چهره‌ای دیده نشد — روبه‌روی دوربین بایست و دوباره بزن"
        best = max(faces.tolist(), key=lambda f: f[2] * f[3])
        scale = w / rgb.shape[1]
        big = list(best)
        big[0:14] = [v * scale for v in best[0:14]]   # جعبه + لندمارک‌ها
        big = np.array(big, dtype=np.float32)
        try:
            with self.net_lock:
                aligned = self.rec.alignCrop(frame, big)
                feat = self.rec.feature(aligned)
                if self.owner_feats:
                    s = max(float(self.rec.match(feat, np.asarray(f, dtype=np.float32).reshape(1, -1),
                                                 cv2.FaceRecognizerSF_FR_COSINE))
                            for f in self.owner_feats)
                    if s >= C.FACE_MATCH_THRESHOLD and len(self.owner_feats) >= 3:
                        return "این چهره قبلاً ثبت شده است"
            self.owner_feats.append(np.asarray(feat, dtype=np.float32).reshape(1, -1))
            if len(self.owner_feats) > 5:
                self.owner_feats = self.owner_feats[-5:]
            self._save_faces()
            return "چهرهٔ مالک ثبت شد — از این به بعد با اسم صدا می‌زنمت"
        except Exception as e:
            return "ثبت چهره ناموفق: " + str(e)[:50]

    # ---------- استریم MJPEG ----------
    def latest(self):
        with self.lock:
            return None if self.frame is None else self.frame.copy()

    def mjpeg(self):
        boundary = b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
        while self.alive:
            frame = self.latest()
            if frame is None:
                time.sleep(0.2)
                continue
            ok, jpg = cv2.imencode(".jpg", frame,
                                   [cv2.IMWRITE_JPEG_QUALITY, 80])
            if ok:
                yield boundary + jpg.tobytes() + b"\r\n"
            time.sleep(0.08)          # حداکثر ~۱۲ فریم برای مرورگر کافی است


camera = Camera()


def start(emit):
    """دوربین را در صورت فعال‌بودن config روشن می‌کند."""
    if C.CAM_ENABLED or C.CAM_URL or os.environ.get("HOOSHYAR_CAM") == "1":
        camera.emit = emit or camera.emit
        camera.start()
