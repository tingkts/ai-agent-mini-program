"""Antigravity (agy) usage overlay: 置頂、半透明、不搶焦點、不接受鍵盤，滑鼠只能拖曳移動。
每分鐘執行 `agy -p /usage` 與 `agy -p /model`，顯示目前預設模型與各模型群組的 5 小時 / 每週用量。
"""
import ctypes
from datetime import datetime
import json
import os
import re
import shutil
import subprocess
import threading
import time
import tkinter as tk

INTERVAL_SEC = 60
ALPHA = 0.75
POS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "overlay_pos.json")
CREATE_NO_WINDOW = 0x08000000

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000

GROUP_LABELS = {
    "Gemini Models": "Gemini",
    "Claude and GPT models": "Claude / GPT",
}


def run_agy(arg):
    exe = shutil.which("agy")
    if not exe:
        raise RuntimeError("找不到 agy 指令")
    p = subprocess.run(
        [exe, "-p", arg],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=120, creationflags=CREATE_NO_WINDOW,
        cwd=os.path.expanduser("~"),
    )
    out = (p.stdout or "").strip()
    err = (p.stderr or "").strip()
    if p.returncode != 0 and not out:
        raise RuntimeError(err or f"agy 執行失敗 (exit {p.returncode})")
    return out or err


def fmt_remaining(remaining_pct):
    if remaining_pct is None:
        return "N/A"
    used_pct = 100 - remaining_pct
    return f"{used_pct}% / {remaining_pct}%"


def fmt_reset_time(iso_str, with_date):
    """將 UTC ISO 時間（如 '2026-12-01T11:15:20Z'）轉為本機時間，回傳 ' (19:15)' 或 ' (12/8 14:15)'。"""
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str.strip().replace("Z", "+00:00")).astimezone()
    except ValueError:
        return ""
    if dt.year <= 1970:
        return ""
    t = f"{dt.hour:02d}:{dt.minute:02d}"
    if with_date:
        t = f"{dt.month}/{dt.day} {t}"
    return f" ({t})"


def parse_model(model_out):
    for line in model_out.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split("\t")
        if len(parts) >= 2 and parts[1].strip():
            return parts[1].strip()
        return line
    return "?"


def parse_usage(usage_out):
    """解析 `agy -p /usage` 的 TSV 輸出。
    格式範例：
      Gemini Models\tWeekly Limit Remaining\t96%\t2026-12-08T06:15:20Z
      Gemini Models\tFive Hour Limit Remaining\t88%\t2026-12-01T11:15:20Z
    """
    groups = {}
    for line in usage_out.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [c.strip() for c in line.split("\t")]
        if len(parts) < 3:
            continue
        group_raw, kind, pct_str = parts[0], parts[1], parts[2]
        reset_iso = parts[3] if len(parts) >= 4 else ""

        m = re.search(r"(\d+)%", pct_str)
        rem = int(m.group(1)) if m else None

        entry = groups.setdefault(group_raw, {"five": "N/A", "week": "N/A"})
        kind_lower = kind.lower()
        if "five hour" in kind_lower or "5 hour" in kind_lower:
            entry["five"] = fmt_remaining(rem) + fmt_reset_time(reset_iso, with_date=False)
        elif "weekly" in kind_lower or "week" in kind_lower:
            entry["week"] = fmt_remaining(rem) + fmt_reset_time(reset_iso, with_date=True)
    return groups


def query():
    usage_out = run_agy("/usage")
    model_out = run_agy("/model")
    return {
        "model": parse_model(model_out),
        "groups": parse_usage(usage_out),
    }


def format_display(data, stamp):
    lines = [f"模型：{data['model']}"]
    groups = data["groups"]
    if not groups:
        lines.append("用量：N/A")
    else:
        for group_raw, info in groups.items():
            label = GROUP_LABELS.get(group_raw, group_raw)
            lines.append(label)
            lines.append(f"  5 小時：{info['five']}")
            lines.append(f"  每週：{info['week']}")
    lines.append(f"更新：{stamp}")
    return "\n".join(lines)


class Overlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", ALPHA)
        self.root.configure(bg="#1e1e1e")
        self.label = tk.Label(
            self.root, text="讀取中…", justify="left", fg="#e8e8e8", bg="#1e1e1e",
            font=("Microsoft JhengHei UI", 10), padx=10, pady=6,
        )
        self.label.pack()

        # 位置：讀上次存的，否則放右上角
        x, y = None, None
        try:
            with open(POS_FILE, encoding="utf-8") as f:
                d = json.load(f)
                x, y = int(d["x"]), int(d["y"])
        except Exception:
            pass
        if x is None:
            x, y = self.root.winfo_screenwidth() - 280, 20
        self.root.geometry(f"+{x}+{y}")

        # 滑鼠只用來拖曳
        for w in (self.root, self.label):
            w.bind("<ButtonPress-1>", self.start_drag)
            w.bind("<B1-Motion>", self.on_drag)
            w.bind("<ButtonRelease-1>", self.end_drag)

        self.root.after(100, self.set_noactivate)
        self.root.after(1000, self.keep_on_top)
        threading.Thread(target=self.loop, daemon=True).start()

    def set_noactivate(self):
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style = (style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)

    def keep_on_top(self):
        self.root.attributes("-topmost", True)
        self.root.after(5000, self.keep_on_top)

    def start_drag(self, e):
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def on_drag(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def end_drag(self, _e):
        try:
            with open(POS_FILE, "w", encoding="utf-8") as f:
                json.dump({"x": self.root.winfo_x(), "y": self.root.winfo_y()}, f)
        except Exception:
            pass

    def loop(self):
        while True:
            stamp = time.strftime("%H:%M")
            try:
                d = query()
                text = format_display(d, stamp)
            except Exception as ex:
                text = f"查詢失敗：{ex}\n{stamp}"
            self.root.after(0, self.label.config, {"text": text})
            # 睡到下一個整數分鐘（hh:mm:00）
            time.sleep(INTERVAL_SEC - time.time() % INTERVAL_SEC + 0.05)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Overlay().run()
