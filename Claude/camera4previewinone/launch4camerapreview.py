#!/usr/bin/env python3
"""launch4camerapreview - Jetson CSI 攝影機全螢幕 2x2 四分割預覽

    /dev/video0 | /dev/video1
    ------------+------------
    /dev/video2 | /dev/video3

* 自動抓取桌面解析度, 以螢幕原生解析度 1:1 合成全螢幕畫面 (4K 亦同, 不依賴視窗放大)
* 依每格大小自動挑選最適合的感測器模式 (解析度/fps/影像格式); 視窗大小改變時自動重選
* Bayer 感測器 (RG10 等) 走 nvarguscamerasrc (ISP), YUV 感測器走 v4l2src
* 縮放/色彩轉換由 nvvidconv (VIC 硬體) 完成, CPU 只負責拼接畫面
* 偵測不到攝影機 / 權限不足 / 預覽失敗 / 影像中斷 皆會在對應格子顯示狀態並自動重試

按鍵: ESC / Q 離開, F 切換全螢幕/視窗
滑鼠: 點右上角「離開」按鈕 (視窗沒有鍵盤焦點、按 ESC 無反應時也能離開)
"""
import argparse
import errno
import fcntl
import glob
import logging
import math
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import threading
import time
from fractions import Fraction

APP_NAME = "launch4camerapreview"
DEVICES = ["/dev/video0", "/dev/video1", "/dev/video2", "/dev/video3"]
CACHE_DIR = os.path.join(os.path.expanduser("~"), ".cache", APP_NAME)
LOG_FILE = os.path.join(CACHE_DIR, APP_NAME + ".log")

log = logging.getLogger(APP_NAME)

# 延遲載入 (import 失敗時要能顯示錯誤對話框)
np = cv2 = Gst = GLib = GstVideo = None


# --------------------------------------------------------------------------
# 錯誤對話框 / 記錄
# --------------------------------------------------------------------------
def fatal(title, message):
    """在 UI 建立前發生致命錯誤時, 用桌面對話框告知使用者 (從 .desktop 啟動看不到終端機)."""
    log.error("%s: %s", title, message)
    full = f"{message}\n\n詳細記錄: {LOG_FILE}"
    for cmd in (["zenity", "--error", "--no-wrap", "--title", title, "--text", full],
                ["notify-send", "-u", "critical", title, full]):
        try:
            subprocess.run(cmd, timeout=3600)
            break
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
        except Exception:
            continue
    else:
        try:
            import tkinter
            from tkinter import messagebox
            root = tkinter.Tk()
            root.withdraw()
            messagebox.showerror(title, full)
            root.destroy()
        except Exception:
            pass
    sys.exit(1)


def setup_logging():
    os.makedirs(CACHE_DIR, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s [%(threadName)s] %(message)s")
    log.setLevel(logging.INFO)
    fh = logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8")
    fh.setFormatter(fmt)
    log.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    log.addHandler(sh)


def single_instance_lock():
    """避免重複點擊開啟第二個實例 (第二個實例必定搶不到攝影機)."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    f = open(os.path.join(CACHE_DIR, APP_NAME + ".lock"), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fatal("launch4camerapreview", "四分割預覽已經在執行中。")
    return f


def load_dependencies():
    global np, cv2, Gst, GLib, GstVideo
    missing = []
    try:
        import numpy
        np = numpy
    except ImportError:
        missing.append("python3-numpy")
    try:
        import cv2 as _cv2
        cv2 = _cv2
    except ImportError:
        missing.append("OpenCV (python3-opencv)")
    try:
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst as _Gst, GLib as _GLib
        Gst, GLib = _Gst, _GLib
        try:
            gi.require_version("GstVideo", "1.0")
            from gi.repository import GstVideo as _GstVideo
            GstVideo = _GstVideo
        except (ValueError, ImportError):
            GstVideo = None
    except (ImportError, ValueError):
        missing.append("GStreamer Python 綁定 (python3-gi gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0)")
    if missing:
        fatal("launch4camerapreview - 缺少套件",
              "無法啟動, 缺少以下套件:\n  • " + "\n  • ".join(missing) + "\n\n請執行 install.sh 安裝。")
    Gst.init(None)


# --------------------------------------------------------------------------
# V4L2 裝置探測 (直接 ioctl, 不依賴 v4l2-ctl)
# --------------------------------------------------------------------------
def _ioc(direction, nr, size):
    return (direction << 30) | (size << 16) | (ord("V") << 8) | nr


VIDIOC_QUERYCAP = _ioc(2, 0, 104)
VIDIOC_ENUM_FMT = _ioc(3, 2, 64)
VIDIOC_ENUM_FRAMESIZES = _ioc(3, 74, 44)
VIDIOC_ENUM_FRAMEINTERVALS = _ioc(3, 75, 52)
BUF_TYPE_CAPTURE, BUF_TYPE_CAPTURE_MPLANE = 1, 9

BAYER_RE = re.compile(r"^(RG|BG|GB|GR|BA|pR|pB|pG|pg)[A-Z0-9]{2}$|^(RGGB|BGGR|GBRG|GRBG|BYR2)$")
# V4L2 fourcc -> GStreamer format, 依偏好排序
YUV_FORMATS = {"UYVY": "UYVY", "YUYV": "YUY2", "VYUY": "VYUY", "YVYU": "YVYU",
               "NV16": "NV16", "NV12": "NV12", "GREY": "GRAY8"}


class Mode:
    def __init__(self, fourcc, width, height, rates):
        self.fourcc, self.width, self.height = fourcc, width, height
        self.rates = sorted(set(rates)) or [Fraction(30)]  # 可用 fps (Fraction)

    @property
    def max_fps(self):
        return self.rates[-1]

    def __repr__(self):
        return f"{self.fourcc} {self.width}x{self.height}@{float(self.max_fps):.0f}"


class ProbeResult:
    def __init__(self, device):
        self.device = device
        self.exists = os.path.exists(device)
        self.errno = None
        self.card = ""
        self.driver = ""
        self.modes = []  # [Mode]

    @property
    def is_bayer(self):
        return any(BAYER_RE.match(m.fourcc) for m in self.modes)


def _fourcc_str(v):
    return struct.pack("<I", v).decode("ascii", "replace")


def probe_device(device):
    res = ProbeResult(device)
    if not res.exists:
        return res
    try:
        fd = os.open(device, os.O_RDWR | os.O_NONBLOCK)
    except OSError as e:
        res.errno = e.errno
        return res
    try:
        try:
            buf = bytearray(104)
            fcntl.ioctl(fd, VIDIOC_QUERYCAP, buf, True)
            res.driver = buf[0:16].split(b"\0")[0].decode(errors="replace")
            res.card = buf[16:48].split(b"\0")[0].decode(errors="replace")
        except OSError:
            pass
        for buf_type in (BUF_TYPE_CAPTURE, BUF_TYPE_CAPTURE_MPLANE):
            for fi in range(64):
                buf = bytearray(struct.pack("<III32sII3I", fi, buf_type, 0, b"", 0, 0, 0, 0, 0))
                try:
                    fcntl.ioctl(fd, VIDIOC_ENUM_FMT, buf, True)
                except OSError:
                    break
                pix = struct.unpack_from("<I", buf, 44)[0]
                res.modes.extend(_enum_sizes(fd, pix))
            if res.modes:
                break
    finally:
        os.close(fd)
    return res


def _enum_sizes(fd, pix):
    modes = []
    for si in range(64):
        buf = bytearray(struct.pack("<III6I2I", si, pix, 0, *([0] * 8)))
        try:
            fcntl.ioctl(fd, VIDIOC_ENUM_FRAMESIZES, buf, True)
        except OSError:
            break
        ftype = struct.unpack_from("<I", buf, 8)[0]
        u = struct.unpack_from("<6I", buf, 12)
        sizes = [(u[0], u[1])] if ftype == 1 else [(u[1], u[4]), (u[0], u[3])]  # stepwise: max & min
        for w, h in sizes:
            if w and h:
                modes.append(Mode(_fourcc_str(pix), w, h, _enum_rates(fd, pix, w, h)))
        if ftype != 1:
            break
    return modes


def _enum_rates(fd, pix, w, h):
    rates = []
    for ii in range(32):
        buf = bytearray(struct.pack("<IIIII6I2I", ii, pix, w, h, 0, *([0] * 8)))
        try:
            fcntl.ioctl(fd, VIDIOC_ENUM_FRAMEINTERVALS, buf, True)
        except OSError:
            break
        ftype = struct.unpack_from("<I", buf, 16)[0]
        u = struct.unpack_from("<6I", buf, 20)
        pairs = [(u[0], u[1])] if ftype == 1 else [(u[0], u[1]), (u[2], u[3])]  # stepwise: min/max interval
        for num, den in pairs:
            if num and den:
                rates.append(Fraction(den, num))
        if ftype != 1:
            break
    return rates


# --------------------------------------------------------------------------
# 模式挑選
# --------------------------------------------------------------------------
def nice_fps(fps):
    """29.9997 -> 30/1, 保留真正的分數如 30000/1001."""
    if abs(fps - round(fps)) < Fraction(1, 20):
        return Fraction(round(fps))
    return Fraction(fps).limit_denominator(1001)


def choose_mode(modes, cell_w, cell_h, max_fps):
    """挑最適合 cell_w x cell_h 格子的模式:
    1. fps 足夠 (>= 24 或該裝置能給的最高值)
    2. 解析度能完整覆蓋格子 (避免放大失真) 中面積最小者 (省頻寬/ISP 負載), 並偏好長寬比接近者
    3. 都無法覆蓋時, 取最大解析度
    """
    if not modes:
        return None
    eff = lambda m: min(m.max_fps, max_fps)
    best = max(eff(m) for m in modes)
    pool = [m for m in modes if eff(m) >= min(24, best)]
    cell_ar = cell_w / cell_h
    ar_pen = lambda m: abs(math.log((m.width / m.height) / cell_ar))
    covering = [m for m in pool if m.width >= cell_w and m.height >= cell_h]
    if covering:
        return min(covering, key=lambda m: (m.width * m.height * (1 + ar_pen(m)), -eff(m)))
    return max(pool, key=lambda m: (m.width * m.height, eff(m)))


def fit_size(src_w, src_h, cell_w, cell_h):
    s = min(cell_w / src_w, cell_h / src_h)
    return max(2, int(src_w * s) // 2 * 2), max(2, int(src_h * s) // 2 * 2)


def has_element(name):
    return Gst.ElementFactory.find(name) is not None


APPSINK = "appsink name=sink max-buffers=1 drop=true sync=false enable-last-sample=false"


def build_pipeline(index, probe, args, cell_w, cell_h):
    """回傳 (pipeline 字串, 說明文字). 失敗時 raise RuntimeError((zh, en))."""
    if args.test_pattern:
        ow, oh = fit_size(1280, 720, cell_w, cell_h)
        return (f"videotestsrc is-live=true pattern={[0, 18, 24, 1][index % 4]} ! "
                "video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! "
                f"video/x-raw,format=BGRx,width={ow},height={oh} ! {APPSINK}",
                f"test 1280x720@30 -> {ow}x{oh}")

    scaler = "nvvidconv" if has_element("nvvidconv") and not args.no_nvvidconv else "videoconvert ! videoscale"
    backend = args.backend
    if backend == "auto":
        if probe.is_bayer or not probe.modes:
            backend = "argus"   # Jetson CSI Bayer 感測器 (或無法列舉時的預設)
        else:
            backend = "v4l2"

    if backend == "argus":
        if not has_element("nvarguscamerasrc"):
            raise RuntimeError(("缺少 nvarguscamerasrc 元件",
                                "nvarguscamerasrc element not found"))
        modes = probe.modes or [Mode("RG10", 1920, 1080, [Fraction(30)])]
        mode = choose_mode(modes, cell_w, cell_h, args.max_fps)
        fps = nice_fps(min(mode.max_fps, Fraction(args.max_fps)))
        ow, oh = fit_size(mode.width, mode.height, cell_w, cell_h)
        sensor_id = args.sensor_ids[index]
        desc = (f"nvarguscamerasrc sensor-id={sensor_id} ! "
                f"video/x-raw(memory:NVMM),width={mode.width},height={mode.height},"
                f"framerate={fps.numerator}/{fps.denominator},format=NV12 ! "
                f"nvvidconv ! video/x-raw,format=BGRx,width={ow},height={oh} ! {APPSINK}")
        return desc, f"Argus sensor-id={sensor_id} {mode.width}x{mode.height}@{float(fps):.0f} -> {ow}x{oh}"

    # v4l2 (YUV 輸出的 CSI 感測器 / 解串器)
    yuv = [m for m in probe.modes if m.fourcc in YUV_FORMATS]
    if not yuv:
        fmts = ", ".join(sorted({m.fourcc for m in probe.modes})) or "?"
        raise RuntimeError((f"不支援的影像格式: {fmts}", f"Unsupported pixel format: {fmts}"))
    order = list(YUV_FORMATS)
    best_fmt = min({m.fourcc for m in yuv}, key=order.index)
    mode = choose_mode([m for m in yuv if m.fourcc == best_fmt], cell_w, cell_h, args.max_fps)
    ok_rates = [r for r in mode.rates if r <= args.max_fps]
    fps = max(ok_rates) if ok_rates else min(mode.rates)
    ow, oh = fit_size(mode.width, mode.height, cell_w, cell_h)
    desc = (f"v4l2src device={probe.device} ! "
            f"video/x-raw,format={YUV_FORMATS[best_fmt]},width={mode.width},height={mode.height},"
            f"framerate={fps.numerator}/{fps.denominator} ! "
            f"{scaler} ! video/x-raw,format=BGRx,width={ow},height={oh} ! {APPSINK}")
    return desc, f"V4L2 {best_fmt} {mode.width}x{mode.height}@{float(fps):.0f} -> {ow}x{oh}"


# --------------------------------------------------------------------------
# 攝影機工作執行緒
# --------------------------------------------------------------------------
def explain_gst_error(text):
    t = text.lower()
    if "no element" in t:
        return (("缺少 GStreamer 元件", "Missing GStreamer element"),
                ("請確認已安裝 JetPack 多媒體套件 (nvidia-l4t-gstreamer)",
                 "Install JetPack multimedia (nvidia-l4t-gstreamer)"))
    if "busy" in t:
        return (("攝影機被其他程式佔用", "Camera is busy"),
                ("請關閉其他正在使用攝影機的程式", "Close other apps using the camera"))
    if any(k in t for k in ("capturesession", "no cameras available", "argus", "nvargus", "timeout")):
        return (("Argus 無法開啟攝影機", "Argus failed to open camera"),
                ("檢查排線, 或執行 sudo systemctl restart nvargus-daemon",
                 "Check cable or: sudo systemctl restart nvargus-daemon"))
    if "not-negotiated" in t or "negotiat" in t or "caps" in t:
        return (("影像格式協商失敗", "Format negotiation failed"),
                ("感測器不支援所選的模式", "Sensor does not support selected mode"))
    return (("攝影機預覽失敗", "Camera preview failed"),
            ("請檢查攝影機連接與驅動", "Check camera connection and driver"))


class CameraWorker(threading.Thread):
    START_TIMEOUT = 10.0   # 啟動後多久沒收到第一張影像視為失敗
    STALL_TIMEOUT = 3.0    # 串流中多久沒新影像視為中斷

    def __init__(self, index, device, args, cell_w, cell_h):
        super().__init__(name=f"cam{index}", daemon=True)
        self.index, self.device, self.args = index, device, args
        self.cell_w, self.cell_h = cell_w, cell_h
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.restart_event = threading.Event()  # 格子大小改變 -> 以新大小重建 pipeline
        self.frame = None
        self.state = "opening"     # opening | streaming | not_found | no_permission | error
        self.title = self.detail = self.hint = None
        self.mode_desc = ""
        self.card = ""
        self.fps = 0.0
        self.attempt = 0
        self.retry_at = 0.0
        self.pipeline = None

    # ---- 給 UI 執行緒讀取 ----
    def snapshot(self):
        with self.lock:
            return dict(frame=self.frame, state=self.state, title=self.title, detail=self.detail,
                        hint=self.hint, mode=self.mode_desc, card=self.card, fps=self.fps,
                        attempt=self.attempt, retry_at=self.retry_at)

    def _set(self, **kw):
        with self.lock:
            for k, v in kw.items():
                setattr(self, k, v)

    def _fail(self, state, title, detail, hint):
        delay = min(3.0 + 2.0 * (self.attempt - 1), 10.0)
        self._set(state=state, title=title, detail=detail, hint=hint, frame=None, fps=0.0,
                  retry_at=time.time() + delay)
        log.warning("%s: %s | %s", self.device, title[1], detail[1] if detail else "")
        self.stop_event.wait(delay)

    def stop(self):
        self.stop_event.set()

    def set_cell(self, cell_w, cell_h):
        """顯示區域改變時呼叫: 依新格子大小重新挑選感測器模式與輸出大小."""
        with self.lock:
            if (cell_w, cell_h) == (self.cell_w, self.cell_h):
                return
            self.cell_w, self.cell_h = cell_w, cell_h
        self.restart_event.set()

    def run(self):
        # Argus 同時啟動多支攝影機偶爾會失敗, 錯開啟動時間
        if self.stop_event.wait(self.index * 0.8):
            return
        while not self.stop_event.is_set():
            if self.restart_event.is_set():  # 格子大小改變造成的重建, 不算重試
                self.restart_event.clear()
                self.attempt = 0
            self.attempt += 1
            self._set(state="opening", title=None, detail=None, hint=None, attempt=self.attempt)
            try:
                self._run_once()
            except Exception as e:  # 不讓任何意外錯誤殺掉執行緒
                log.exception("%s: unexpected error", self.device)
                self._fail("error", ("發生未預期的錯誤", "Unexpected error"), (str(e), str(e)),
                           ("詳見記錄檔", "See log file"))

    def _run_once(self):
        args = self.args
        probe = None
        if not args.test_pattern:
            probe = probe_device(self.device)
            self._set(card=probe.card)
            if not probe.exists:
                return self._fail("not_found", ("偵測不到攝影機", "Camera not detected"),
                                  (f"{self.device} 不存在", f"{self.device} does not exist"),
                                  ("請確認排線、攝影機驅動與 device tree 設定",
                                   "Check cable, driver and device-tree overlay"))
            if probe.errno in (errno.EACCES, errno.EPERM):
                return self._fail("no_permission", ("沒有攝影機存取權限", "Permission denied"),
                                  (f"無法開啟 {self.device}", f"Cannot open {self.device}"),
                                  ("請將使用者加入 video 群組後重新登入",
                                   "Add user to 'video' group and re-login"))
            if probe.errno == errno.EBUSY:
                return self._fail("error", ("攝影機被其他程式佔用", "Camera is busy"),
                                  (f"{self.device} busy", f"{self.device} busy"),
                                  ("請關閉其他正在使用攝影機的程式", "Close other apps using the camera"))
            if probe.errno is not None:
                msg = os.strerror(probe.errno)
                return self._fail("error", ("無法開啟攝影機裝置", "Cannot open camera device"),
                                  (msg, msg), ("請檢查攝影機驅動", "Check camera driver"))
            log.info("%s: card=%r driver=%r modes=%s", self.device, probe.card, probe.driver, probe.modes)

        try:
            with self.lock:
                cell_w, cell_h = self.cell_w, self.cell_h
            desc, mode_desc = build_pipeline(self.index, probe, args, cell_w, cell_h)
        except RuntimeError as e:
            return self._fail("error", ("無法建立預覽", "Cannot build preview"), e.args[0],
                              ("請確認 JetPack 多媒體套件與攝影機驅動", "Check JetPack multimedia & driver"))
        self._set(mode_desc=mode_desc)
        log.info("%s: pipeline: %s", self.device, desc)

        try:
            pipeline = Gst.parse_launch(desc)
        except GLib.Error as e:
            title, hint = explain_gst_error(e.message)
            return self._fail("error", title, (e.message, e.message), hint)

        self.pipeline = pipeline
        sink = pipeline.get_by_name("sink")
        bus = pipeline.get_bus()
        try:
            if pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
                msg = bus.timed_pop_filtered(Gst.SECOND, Gst.MessageType.ERROR)
                text = msg.parse_error()[0].message if msg else "set_state(PLAYING) failed"
                title, hint = explain_gst_error(text)
                return self._fail("error", title, (text, text), hint)

            start = last = time.time()
            got_any = False
            n, t0 = 0, time.time()
            while not self.stop_event.is_set():
                if self.restart_event.is_set():
                    log.info("%s: display size changed, rebuilding pipeline", self.device)
                    return
                sample = sink.emit("try-pull-sample", Gst.SECOND // 5)
                now = time.time()
                if sample is not None:
                    frame = self._to_array(sample)
                    if frame is not None:
                        got_any, last = True, now
                        n += 1
                        upd = dict(frame=frame, state="streaming")
                        if now - t0 >= 1.0:
                            upd["fps"] = n / (now - t0)
                            n, t0 = 0, now
                        self._set(**upd)

                msg = bus.pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS)
                if msg is not None:
                    if msg.type == Gst.MessageType.EOS:
                        return self._fail("error", ("影像串流結束", "Stream ended"), None,
                                          ("將自動重新連線", "Reconnecting"))
                    err, dbg = msg.parse_error()
                    log.error("%s: %s (%s)", self.device, err.message, dbg)
                    title, hint = explain_gst_error(f"{err.message} {dbg}")
                    return self._fail("error", title, (err.message, err.message), hint)

                if not got_any and now - start > self.START_TIMEOUT:
                    return self._fail("error", ("攝影機啟動逾時", "Camera start timeout"),
                                      (f"{self.START_TIMEOUT:.0f} 秒內未收到影像",
                                       f"No frame within {self.START_TIMEOUT:.0f}s"),
                                      ("檢查排線, 或執行 sudo systemctl restart nvargus-daemon",
                                       "Check cable or: sudo systemctl restart nvargus-daemon"))
                if got_any and now - last > self.STALL_TIMEOUT:
                    return self._fail("error", ("影像中斷", "Video stalled"),
                                      (f"超過 {self.STALL_TIMEOUT:.0f} 秒沒有新影像",
                                       f"No frame for {self.STALL_TIMEOUT:.0f}s"),
                                      ("將自動重新連線", "Reconnecting"))
        finally:
            t_rel = time.time()
            pipeline.set_state(Gst.State.NULL)  # 一定要釋放, 否則 Argus 可能卡住攝影機
            ret = pipeline.get_state(3 * Gst.SECOND)[0]
            self.pipeline = None
            log.info("%s: pipeline released in %.2fs (%s)", self.device, time.time() - t_rel, ret.value_nick)

    @staticmethod
    def _to_array(sample):
        buf = sample.get_buffer()
        s = sample.get_caps().get_structure(0)
        w, h = s.get_value("width"), s.get_value("height")
        stride = None
        if GstVideo is not None:
            meta = GstVideo.buffer_get_video_meta(buf)
            if meta is not None:
                stride = meta.stride[0]
        ok, mi = buf.map(Gst.MapFlags.READ)
        if not ok:
            return None
        try:
            data = np.frombuffer(mi.data, np.uint8)
            stride = stride or len(data) // h
            if stride < w * 4 or len(data) < stride * (h - 1) + w * 4:
                return None
            data = np.lib.stride_tricks.as_strided(data, (h, w, 3), (stride, 4, 1))
            return data.copy()  # BGRx -> BGR (連續記憶體)
        finally:
            buf.unmap(mi)


# --------------------------------------------------------------------------
# 文字繪製 (中文用 PIL + CJK 字型, 找不到時退回 OpenCV 英文)
# --------------------------------------------------------------------------
def find_cjk_font():
    try:
        out = subprocess.run(["fc-list", ":lang=zh-tw", "file"], capture_output=True,
                             text=True, timeout=3).stdout
        files = [l.split(":")[0].strip() for l in out.splitlines() if l.strip()]
        files.sort(key=lambda f: ("Noto" not in f, "Bold" in f, f))
        for f in files:
            if os.path.isfile(f):
                return f
    except Exception:
        pass
    for pat in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                "/usr/share/fonts/**/*CJK*.tt[cf]", "/usr/share/fonts/**/DroidSansFallback*.ttf",
                "/usr/share/fonts/**/wqy*.tt[cf]"):
        hits = glob.glob(pat, recursive=True)
        if hits:
            return hits[0]
    return None


def find_latin_font():
    for query in ("DejaVu Sans", "Noto Sans", "sans-serif"):
        try:
            f = subprocess.run(["fc-match", "-f", "%{file}", query], capture_output=True,
                               text=True, timeout=3).stdout.strip()
            if f and os.path.isfile(f) and f.lower().endswith((".ttf", ".otf", ".ttc")):
                return f
        except Exception:
            break
    hits = glob.glob("/usr/share/fonts/**/DejaVuSans.ttf", recursive=True)
    return hits[0] if hits else None


class TextRenderer:
    def __init__(self):
        self.font_path = None
        try:
            from PIL import Image, ImageDraw, ImageFont
            self.Image, self.ImageDraw, self.ImageFont = Image, ImageDraw, ImageFont
            self.font_path = find_cjk_font()
        except ImportError:
            pass
        self.latin_path = find_latin_font() if self.font_path else None
        self.cjk = self.font_path is not None
        self.fonts, self.cache = {}, {}
        log.info("text font: %s / %s", self.font_path or "OpenCV Hershey (English only)", self.latin_path)

    def pick(self, t):
        if t is None:
            return ""
        if isinstance(t, str):
            return t
        return t[0] if self.cjk else t[1]

    def _font(self, path, size):
        if (path, size) not in self.fonts:
            self.fonts[(path, size)] = self.ImageFont.truetype(path, size)
        return self.fonts[(path, size)]

    @staticmethod
    def _text_w(font, s):
        try:
            return font.getlength(s)
        except AttributeError:  # Pillow < 8
            return font.getsize(s)[0]

    def _masks(self, text, size):
        key = (text, size)
        if key in self.cache:
            return self.cache[key]
        if len(self.cache) > 400:
            self.cache.clear()
        stroke = max(1, size // 14)
        if self.cjk:
            # 依字元分段: 英數字用拉丁字型, 其他用 CJK 字型 (部分 CJK 字型沒有英數字形)
            runs = []
            for c in text:
                path = self.font_path if (ord(c) > 0x2000 or not self.latin_path) else self.latin_path
                if runs and runs[-1][0] == path:
                    runs[-1][1] += c
                else:
                    runs.append([path, c])
            fonts = [self._font(p, size) for p, _ in runs]
            asc = max(f.getmetrics()[0] for f in fonts)
            desc = max(f.getmetrics()[1] for f in fonts)
            widths = [self._text_w(f, s) for f, (_, s) in zip(fonts, runs)]
            w, h = int(sum(widths)) + 2 * stroke + 1, asc + desc + 2 * stroke
            outer, inner = self.Image.new("L", (w, h)), self.Image.new("L", (w, h))
            do, di = self.ImageDraw.Draw(outer), self.ImageDraw.Draw(inner)
            x = stroke
            for f, (_, s), rw in zip(fonts, runs, widths):
                pos = (x, stroke + asc - f.getmetrics()[0])
                do.text(pos, s, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
                di.text(pos, s, font=f, fill=255)
                x += rw
            res = (np.asarray(outer, np.float32) / 255, np.asarray(inner, np.float32) / 255)
        else:
            scale = size / 30.0
            th = max(1, int(round(scale * 2)))
            (tw, tth), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, th + 2 * stroke)
            w, h = tw + 2 * stroke + 2, tth + base + 2 * stroke + 2
            outer, inner = np.zeros((h, w), np.uint8), np.zeros((h, w), np.uint8)
            org = (stroke + 1, tth + stroke + 1)
            cv2.putText(outer, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, 255, th + 2 * stroke, cv2.LINE_AA)
            cv2.putText(inner, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, 255, th, cv2.LINE_AA)
            res = (outer.astype(np.float32) / 255, inner.astype(np.float32) / 255)
        self.cache[key] = res
        return res

    def width(self, text, size):
        return self._masks(self.pick(text), size)[0].shape[1]

    def fit(self, text, size, max_w):
        """太長的文字截斷並加上省略號."""
        text = self.pick(text)
        if self.width(text, size) <= max_w:
            return text
        while len(text) > 1 and self.width(text + "…", size) > max_w:
            text = text[:-1]
        return text + "…"

    def draw(self, img, text, x, y, size, color=(255, 255, 255), align="left", outline=(0, 0, 0)):
        text = self.pick(text)
        if not text:
            return 0
        outer, inner = self._masks(text, size)
        h, w = outer.shape
        if align == "center":
            x -= w // 2
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(img.shape[1], x + w), min(img.shape[0], y + h)
        if x1 <= x0 or y1 <= y0:
            return h
        mo = outer[y0 - y:y1 - y, x0 - x:x1 - x, None]
        mi = inner[y0 - y:y1 - y, x0 - x:x1 - x, None]
        roi = img[y0:y1, x0:x1].astype(np.float32)
        roi = roi * (1 - mo) + np.array(outline, np.float32) * mo
        roi = roi * (1 - mi) + np.array(color, np.float32) * mi
        img[y0:y1, x0:x1] = roi.astype(np.uint8)
        return h


# --------------------------------------------------------------------------
# 畫面組合
# --------------------------------------------------------------------------
RED, ORANGE, GRAY, WHITE, GREEN = (60, 60, 230), (0, 150, 255), (150, 150, 150), (255, 255, 255), (80, 200, 80)


def draw_icon(cell, kind, cx, cy, r, t):
    if kind == "opening":  # 旋轉的讀取圈
        a = int(t * 360) % 360
        cv2.circle(cell, (cx, cy), r, (70, 70, 70), max(2, r // 8), cv2.LINE_AA)
        cv2.ellipse(cell, (cx, cy), (r, r), a, 0, 90, WHITE, max(2, r // 8), cv2.LINE_AA)
    elif kind == "not_found":  # 攝影機圖示 + 斜線
        bw, bh = int(r * 1.6), int(r * 1.1)
        cv2.rectangle(cell, (cx - bw // 2, cy - bh // 2), (cx + bw // 2, cy + bh // 2), GRAY, max(2, r // 10), cv2.LINE_AA)
        cv2.circle(cell, (cx, cy), int(r * 0.35), GRAY, max(2, r // 10), cv2.LINE_AA)
        cv2.line(cell, (cx - r, cy + r), (cx + r, cy - r), RED, max(3, r // 7), cv2.LINE_AA)
    else:  # 驚嘆號
        color = ORANGE if kind == "no_permission" else RED
        cv2.circle(cell, (cx, cy), r, color, max(2, r // 8), cv2.LINE_AA)
        cv2.line(cell, (cx, cy - r // 2), (cx, cy + r // 6), color, max(3, r // 6), cv2.LINE_AA)
        cv2.circle(cell, (cx, cy + r // 2), max(2, r // 10), color, -1, cv2.LINE_AA)


def draw_cell(cell, index, dev, snap, text, t):
    ch, cw = cell.shape[:2]
    big, mid, small = max(14, ch // 13), max(12, ch // 24), max(11, ch // 30)
    pad = max(8, cw // 60)
    frame = snap["frame"]
    if frame is not None:
        fh, fw = frame.shape[:2]
        if fw > cw or fh > ch:
            nw, nh = fit_size(fw, fh, cw, ch)
            frame = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_AREA)
            fh, fw = nh, nw
        if (fw, fh) != (cw, ch):  # 影像沒填滿格子才需清黑邊 (4K 時省下大量 CPU)
            cell[:] = 0
        x, y = (cw - fw) // 2, (ch - fh) // 2
        cell[y:y + fh, x:x + fw] = frame
        text.draw(cell, f"CAM{index}  {dev}", pad, pad, mid)
        text.draw(cell, f"{snap['mode']}   {snap['fps']:.1f} fps", pad, pad + int(mid * 1.5), small, (200, 230, 200))
        return

    cell[:] = 32
    state = snap["state"]
    cx, cy, r = cw // 2, int(ch * 0.33), max(12, ch // 11)
    draw_icon(cell, state, cx, cy, r, t)
    y = cy + r + big // 2
    if state == "opening":
        attempt = snap["attempt"]
        msg = ("正在啟動攝影機…", "Starting camera...") if attempt <= 1 else \
              (f"正在重新連線… (第 {attempt} 次)", f"Reconnecting... (attempt {attempt})")
        text.draw(cell, msg, cx, y, big, WHITE, "center")
        if snap["mode"]:
            text.draw(cell, snap["mode"], cx, y + int(big * 1.6), small, GRAY, "center")
    else:
        color = ORANGE if state == "no_permission" else (GRAY if state == "not_found" else RED)
        y += text.draw(cell, snap["title"], cx, y, big, color, "center") + mid // 2
        if snap["detail"]:
            y += text.draw(cell, text.fit(snap["detail"], small, cw - 2 * pad), cx, y, small, (210, 210, 210), "center") + mid // 2
        if snap["hint"]:
            y += text.draw(cell, text.fit(snap["hint"], small, cw - 2 * pad), cx, y, small, (170, 170, 170), "center") + mid
        remain = max(0, int(math.ceil(snap["retry_at"] - time.time())))
        text.draw(cell, (f"{remain} 秒後自動重試", f"Retry in {remain}s"), cx, y, small, GRAY, "center")
        cv2.rectangle(cell, (1, 1), (cw - 2, ch - 2), color, 2)
    text.draw(cell, f"CAM{index}  {dev}", pad, pad, mid)


def draw_global_banner(canvas, text, title, lines, color):
    h, w = canvas.shape[:2]
    big, mid = max(18, h // 18), max(13, h // 40)
    bw, bh = int(w * 0.7), int(big * 1.8 + len(lines) * mid * 1.7 + big)
    x0, y0 = (w - bw) // 2, (h - bh) // 2
    roi = canvas[y0:y0 + bh, x0:x0 + bw]
    roi[:] = (roi * 0.25).astype(np.uint8)
    cv2.rectangle(canvas, (x0, y0), (x0 + bw, y0 + bh), color, 3)
    y = y0 + big // 2
    y += text.draw(canvas, title, w // 2, y, big, color, "center") + big // 2
    for line in lines:
        y += text.draw(canvas, text.fit(line, mid, bw - 40), w // 2, y, mid, WHITE, "center") + mid // 2


def compose(canvas, workers, devices, text, t, started):
    h, w = canvas.shape[:2]
    cw, ch = w // 2, h // 2
    snaps = [wk.snapshot() for wk in workers]
    for i, snap in enumerate(snaps):
        r, c = divmod(i, 2)
        cell = canvas[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
        draw_cell(cell, i, devices[i], snap, text, t)
    cv2.line(canvas, (cw, 0), (cw, h), (90, 90, 90), 2)
    cv2.line(canvas, (0, ch), (w, ch), (90, 90, 90), 2)

    states = [s["state"] for s in snaps]
    if all(s == "not_found" for s in states):
        draw_global_banner(canvas, text, ("偵測不到任何 CSI 攝影機", "No CSI camera detected"), [
            (f"{', '.join(devices)} 皆不存在", f"{', '.join(devices)} not found"),
            ("請確認攝影機排線方向/連接, 以及 jetson-io 的攝影機 overlay 設定",
             "Check ribbon cables and camera overlay (jetson-io)"),
            ("確認後程式會自動重新偵測, 按 ESC 離開", "Auto-retrying. Press ESC to quit"),
        ], RED)
    elif all(s == "no_permission" for s in states):
        draw_global_banner(canvas, text, ("沒有攝影機存取權限", "No permission to access cameras"), [
            ("請執行: sudo usermod -aG video $USER  然後重新登入", "Run: sudo usermod -aG video $USER and re-login"),
        ], ORANGE)
    elif all(s in ("error", "not_found", "no_permission") for s in states):
        draw_global_banner(canvas, text, ("所有攝影機預覽皆失敗", "All camera previews failed"), [
            ("請檢查各畫面的錯誤訊息, 或嘗試: sudo systemctl restart nvargus-daemon",
             "See each panel, or try: sudo systemctl restart nvargus-daemon"),
            (f"詳細記錄: {LOG_FILE}", f"Log: {LOG_FILE}"),
        ], RED)

    if t - started < 6:
        hint = ("ESC / Q 或點右上角「離開」    F 切換全螢幕",
                "ESC / Q or click EXIT (top-right)    F: toggle fullscreen")
        size = max(12, h // 45)
        text.draw(canvas, hint, w - text.width(hint, size) - 16, h - size * 2, size, (220, 220, 220))


def exit_button_rect(w, h):
    """右上角「離開」按鈕位置 (x0, y0, x1, y1), 以合成畫面座標表示."""
    bw, bh = max(130, w // 9), max(40, h // 16)
    m = max(8, h // 90)
    return w - bw - m, m, w - m, m + bh


def in_rect(rect, x, y):
    x0, y0, x1, y1 = rect
    return x0 <= x < x1 and y0 <= y < y1


def draw_exit_button(canvas, text, rect, hover):
    x0, y0, x1, y1 = rect
    cv2.rectangle(canvas, (x0, y0), (x1, y1), (60, 60, 235) if hover else (40, 40, 180), -1)
    cv2.rectangle(canvas, (x0, y0), (x1, y1), WHITE, 2)
    size = max(14, (y1 - y0) // 2)
    label = text.fit(("離開 (ESC)", "EXIT (ESC)"), size, x1 - x0 - 12)
    th = text._masks(label, size)[0].shape[0]
    text.draw(canvas, label, (x0 + x1) // 2, y0 + (y1 - y0 - th) // 2, size, WHITE, "center")


def request_focus(win):
    """從桌面圖示啟動時, 視窗有時拿不到鍵盤焦點 (按 ESC 沒反應).
    若系統有 xdotool 就主動要求焦點; 沒有也沒關係, 可點畫面或「離開」按鈕."""
    xdotool = shutil.which("xdotool")
    if not xdotool:
        return

    def run():
        try:
            subprocess.run([xdotool, "search", "--name", f"^{win}$", "windowactivate"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        except Exception:
            pass
    threading.Thread(target=run, name="focus", daemon=True).start()


# --------------------------------------------------------------------------
# 桌面解析度
# --------------------------------------------------------------------------
def detect_screen():
    try:
        out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True, timeout=3).stdout
        m = re.search(r" connected primary (\d+)x(\d+)\+", out) or re.search(r" connected (\d+)x(\d+)\+", out)
        if m:
            return int(m.group(1)), int(m.group(2)), "xrandr"
    except Exception:
        pass
    try:
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        size = root.winfo_screenwidth(), root.winfo_screenheight()
        root.destroy()
        return size[0], size[1], "tkinter"
    except Exception:
        pass
    return 1920, 1080, "default"


def render_size(dw, dh, max_w):
    """合成畫面大小. 預設與顯示區域 1:1 (dw x dh).
    不可依賴 OpenCV 視窗自動放大: 部分 OpenCV/GTK 版本全螢幕時不會放大影像, 只畫在左上角
    (4K 螢幕只顯示 1/4 的原因). 指定 --max-render-width 時以較小解析度合成以省 CPU,
    但顯示前由程式自行放大到 dw x dh, 一樣填滿全螢幕."""
    if max_w and dw > max_w:
        return max_w // 2 * 2, int(dh * max_w / dw) // 2 * 2
    return dw, dh


def window_size(win):
    """視窗實際可顯示的大小 (全螢幕時即螢幕解析度); 取不到時回傳 None."""
    try:
        _, _, w, h = cv2.getWindowImageRect(win)
        if w >= 160 and h >= 120:
            return w, h
    except (cv2.error, AttributeError):
        pass
    return None


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def parse_args():
    ap = argparse.ArgumentParser(description="Jetson CSI 攝影機全螢幕四分割預覽")
    ap.add_argument("--devices", nargs=4, default=DEVICES, metavar="DEV")
    ap.add_argument("--sensor-ids", nargs=4, type=int, default=[0, 1, 2, 3], metavar="ID",
                    help="各節點對應的 nvarguscamerasrc sensor-id (預設 0 1 2 3)")
    ap.add_argument("--backend", choices=["auto", "argus", "v4l2"], default="auto",
                    help="auto: Bayer 感測器用 Argus, YUV 感測器用 v4l2src (預設)")
    ap.add_argument("--max-fps", type=int, default=30, help="預覽 fps 上限 (預設 30)")
    ap.add_argument("--max-render-width", type=int, default=0,
                    help="合成畫面最大寬度, 超過時以較低解析度合成再放大顯示以省 CPU (預設 0 = 不限制, 1:1 原生解析度)")
    ap.add_argument("--windowed", action="store_true", help="以視窗模式啟動")
    ap.add_argument("--no-nvvidconv", action="store_true", help="v4l2 模式改用 CPU 轉換")
    ap.add_argument("--test-pattern", action="store_true", help="不使用攝影機, 以測試圖樣驗證畫面")
    ap.add_argument("--probe", action="store_true", help="只列出偵測結果與將使用的 pipeline, 不開視窗")
    return ap.parse_args()


def main():
    args = parse_args()
    # 先取得單一實例鎖, 再開記錄檔 (避免第二個實例清空正在執行中的記錄)
    lock = None if args.probe else single_instance_lock()  # noqa: F841 保持鎖定直到結束
    setup_logging()
    log.info("start: %s", " ".join(sys.argv))
    # HiDPI (例如 4K 螢幕開了 200% 縮放): 強制 GTK/Qt 以實體像素繪圖, 讓合成畫面與螢幕像素 1:1
    os.environ["GDK_SCALE"] = "1"
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "0"
    os.environ["QT_SCALE_FACTOR"] = "1"
    load_dependencies()

    sw, sh, src = detect_screen()
    fullscreen = not args.windowed
    disp_w, disp_h = (sw, sh) if fullscreen else (sw * 2 // 3, sh * 2 // 3)  # 視窗實際顯示大小
    rw, rh = render_size(disp_w, disp_h, args.max_render_width)               # 合成畫面大小
    cw, ch = rw // 2, rh // 2                                                 # 每格大小
    log.info("screen %dx%d (%s), display %dx%d, render %dx%d, cell %dx%d",
             sw, sh, src, disp_w, disp_h, rw, rh, cw, ch)

    if args.probe:
        print(f"螢幕解析度 {sw}x{sh} ({src}), 合成畫面 {rw}x{rh}, 每格 {cw}x{ch}")
        for i, dev in enumerate(args.devices):
            p = probe_device(dev)
            print(f"\n[{i}] {dev}  exists={p.exists} errno={p.errno} card={p.card!r} bayer={p.is_bayer}")
            if not p.exists:
                print("    -> 裝置不存在 (偵測不到攝影機)")
                continue
            for m in p.modes:
                print(f"      {m.fourcc} {m.width}x{m.height} fps={[float(r) for r in m.rates]}")
            try:
                desc, md = build_pipeline(i, p, args, cw, ch)
                print(f"    -> {md}\n    gst-launch-1.0 {desc.replace(APPSINK, 'fakesink')}")
            except RuntimeError as e:
                print(f"    -> 無法建立: {e.args[0][0]}")
        return

    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        fatal("launch4camerapreview", "找不到桌面顯示 (DISPLAY 未設定), 請在桌面環境中執行。")
    if not has_element("appsink"):
        fatal("launch4camerapreview", "GStreamer 缺少 appsink 元件, 請安裝 gstreamer1.0-plugins-base。")

    text = TextRenderer()
    win = APP_NAME
    quit_flag = threading.Event()
    # btn: 「離開」按鈕 (合成畫面座標); sx/sy: 顯示座標 -> 合成畫面座標 (有 --max-render-width 時 != 1)
    view = dict(btn=exit_button_rect(rw, rh), sx=rw / disp_w, sy=rh / disp_h)
    mouse = {"pos": (-1, -1)}

    def on_mouse(event, x, y, flags, param):
        x, y = int(x * view["sx"]), int(y * view["sy"])
        mouse["pos"] = (x, y)
        if event == cv2.EVENT_LBUTTONDOWN and in_rect(view["btn"], x, y):
            log.info("quit: exit button clicked")
            quit_flag.set()

    try:
        cv2.namedWindow(win, cv2.WINDOW_NORMAL)
        if fullscreen:
            cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        else:
            cv2.resizeWindow(win, disp_w, disp_h)
        cv2.setMouseCallback(win, on_mouse)
    except cv2.error as e:
        fatal("launch4camerapreview", f"無法建立視窗 (OpenCV 可能未編入 GUI 支援):\n{e}")

    workers = [CameraWorker(i, d, args, cw, ch) for i, d in enumerate(args.devices)]
    for wk in workers:
        wk.start()

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda signum, _f: (log.info("quit: signal %d", signum), quit_flag.set()))

    canvas = np.zeros((rh, rw, 3), np.uint8)
    started = time.time()
    frames = 0
    pending, next_check = None, started + 0.5
    try:
        while not quit_flag.is_set():
            t = time.time()
            # 每 0.5 秒確認視窗實際大小 (全螢幕生效、F 切換、換螢幕);
            # 新大小穩定 1 秒後才套用, 並通知各攝影機依新格子大小重選模式
            if t >= next_check:
                next_check = t + 0.5
                ws = window_size(win)
                if ws and abs(ws[0] - sw) <= 8 and abs(ws[1] - sh) <= 8:
                    ws = (sw, sh)  # 與螢幕解析度只差幾個像素 (全螢幕) -> 對齊螢幕, 避免邊緣留縫
                if ws and (abs(ws[0] - disp_w) > 8 or abs(ws[1] - disp_h) > 8):
                    if pending and pending[0] == ws and t - pending[1] >= 1.0:
                        disp_w, disp_h = ws
                        rw, rh = render_size(disp_w, disp_h, args.max_render_width)
                        cw, ch = rw // 2, rh // 2
                        canvas = np.zeros((rh, rw, 3), np.uint8)
                        view.update(btn=exit_button_rect(rw, rh), sx=rw / disp_w, sy=rh / disp_h)
                        log.info("display size changed: display %dx%d, render %dx%d, cell %dx%d",
                                 disp_w, disp_h, rw, rh, cw, ch)
                        for wk in workers:
                            wk.set_cell(cw, ch)
                        pending = None
                    elif not pending or pending[0] != ws:
                        pending = (ws, t)
                else:
                    pending = None

            compose(canvas, workers, args.devices, text, t, started)
            draw_exit_button(canvas, text, view["btn"], in_rect(view["btn"], *mouse["pos"]))
            if (rw, rh) == (disp_w, disp_h):
                cv2.imshow(win, canvas)
            else:  # --max-render-width: 自行放大到顯示大小, 不依賴視窗縮放
                cv2.imshow(win, cv2.resize(canvas, (disp_w, disp_h), interpolation=cv2.INTER_LINEAR))
            frames += 1
            if frames == 3:
                request_focus(win)
            raw = cv2.waitKey(10)
            if raw != -1:
                log.info("key pressed: code=%d", raw)  # 診斷用: 確認按鍵是否有送到視窗
            key = raw & 0xFF
            if key in (27, ord("q"), ord("Q")):
                log.info("quit: key %d", key)
                break
            if key in (ord("f"), ord("F")):
                fullscreen = not fullscreen
                cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN,
                                      cv2.WINDOW_FULLSCREEN if fullscreen else cv2.WINDOW_NORMAL)
            # 使用者按了視窗的 X: 視窗被銷毀後屬性回傳 -1
            # (部分 GTK 版 OpenCV 的 WND_PROP_VISIBLE 永遠回傳 -1, 故以 AUTOSIZE 判斷)
            if frames > 5 and (cv2.getWindowProperty(win, cv2.WND_PROP_AUTOSIZE) < 0 or
                               cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) == 0):
                log.info("quit: window closed")
                break
    finally:
        log.info("shutting down")
        # 1. 先通知所有攝影機執行緒停止 (各自在背景並行釋放 pipeline)
        for wk in workers:
            wk.stop()
        # 2. 立刻關閉視窗, 讓使用者馬上看到程式已退出; 需處理幾次事件視窗才會真的消失
        try:
            cv2.destroyAllWindows()
            for _ in range(5):
                cv2.waitKey(1)
        except cv2.error:
            pass
        # 3. 等待攝影機釋放 (全部共用 5 秒期限, 而不是每支各等 5 秒)
        deadline = time.time() + 5
        for wk in workers:
            wk.join(timeout=max(0.1, deadline - time.time()))
        alive = [wk.device for wk in workers if wk.is_alive()]
        if alive:
            log.warning("not released within 5s: %s (process exit will close the devices)", ", ".join(alive))
        else:
            log.info("all cameras released, exit")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        log.exception("fatal")
        fatal("launch4camerapreview - 發生錯誤", f"{type(e).__name__}: {e}")
