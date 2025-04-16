"""Claude usage overlay: 置頂、半透明、不搶焦點、不接受鍵盤，滑鼠只能拖曳移動。
每分鐘執行 `claude -p /usage` 與 `claude -p /model`，顯示模型與 5 小時 / 每週用量。
"""
import ctypes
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


def run_claude(arg):
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("找不到 claude 指令")
    p = subprocess.run(
        [exe, "-p", "--no-session-persistence", arg],  # 不把這些查詢存成對話紀錄
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=120, creationflags=CREATE_NO_WINDOW,
        cwd=os.path.expanduser("~"),
    )
    return (p.stdout or "") + (p.stderr or "")


def fmt(pct):
    if pct is None:
        return "N/A"
    return f"{pct}% / {100 - pct}%"


def query():
    usage = run_claude("/usage")
    model_out = run_claude("/model")
    m = re.search(r"Current model:\s*`?([^`\r\n]+)`?", model_out)
    model = m.group(1).strip() if m else "?"
    s = re.search(r"Current session:\s*(\d+)%[^\r\n]*", usage)
    w = re.search(r"Current week \(all models\):\s*(\d+)%[^\r\n]*", usage)
    return {
        "model": model,
        "five": fmt(int(s.group(1)) if s else None) + reset_time(s, with_date=False),
        "week": fmt(int(w.group(1)) if w else None) + reset_time(w, with_date=True),
    }


MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def reset_time(match, with_date):
    """從 'resets Nov 30, 3:10pm (Asia/Taipei)' 取出重置時間，回傳 ' (15:10)' 或 ' (12/6 07:00)'。"""
    if not match:
        return ""
    r = re.search(r"resets\s+([A-Za-z]{3})\w*\s+(\d+),?\s+(\d+)(?::(\d+))?\s*([ap]m)", match.group(0), re.I)
    if not r:
        return ""
    mon, day, hh, mm, ap = r.groups()
    hh = int(hh) % 12 + (12 if ap.lower() == "pm" else 0)
    t = f"{hh:02d}:{int(mm or 0):02d}"
    if with_date:
        t = f"{MONTHS.get(mon.title(), 0)}/{int(day)} {t}"
    return f" ({t})"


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
            x, y = self.root.winfo_screenwidth() - 260, 20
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
            stamp = time.strftime('%H:%M')
            try:
                d = query()
                text = (f"模型：{d['model']}\n"
                        f"5 小時：{d['five']}\n"
                        f"每週：{d['week']}\n"
                        f"更新：{stamp}")
            except Exception as ex:
                text = f"查詢失敗：{ex}\n{stamp}"
            self.root.after(0, self.label.config, {"text": text})
            # 睡到下一個整數分鐘（hh:mm:00）
            time.sleep(INTERVAL_SEC - time.time() % INTERVAL_SEC + 0.05)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Overlay().run()
