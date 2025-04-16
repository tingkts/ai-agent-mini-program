import queue
import threading
import tkinter as tk
import webbrowser
from datetime import datetime, timezone
from tkinter import messagebox, scrolledtext, ttk
from typing import Optional

from config import (
    BROWSER_PROFILE_DIR,
    DB_PATH,
    DEFAULT_POLL_INTERVAL_SECONDS,
    DEFAULT_VIEWER_HOST,
    DEFAULT_VIEWER_PORT,
    DISTANCE_THRESHOLD_METERS,
    TARGET_NAME,
)
from db import LocationDB
from tracker import run_login_flow, run_tracker
from viewer import ViewerServer


class TrackerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("mumuloctracker")
        self.root.geometry("760x580")
        self.root.minsize(680, 500)

        self.db = LocationDB(db_path=DB_PATH)
        self.viewer = ViewerServer(
            host=DEFAULT_VIEWER_HOST,
            port=DEFAULT_VIEWER_PORT,
            db_path=DB_PATH,
            on_force_refresh=self._trigger_force_refresh_from_web,
            get_runtime_settings=self._get_runtime_settings_for_web,
            on_history_saved=self._on_history_saved_from_web,
        )

        self.log_queue: queue.Queue[str] = queue.Queue()
        self.ui_queue: queue.Queue[tuple] = queue.Queue()

        self.stop_event: Optional[threading.Event] = None
        self.trigger_now_event: Optional[threading.Event] = None
        self.tracker_thread: Optional[threading.Thread] = None
        self.login_thread: Optional[threading.Thread] = None

        self.interval_var = tk.StringVar(
            value=str(max(1, round(DEFAULT_POLL_INTERVAL_SECONDS / 60)))
        )
        self.threshold_var = tk.StringVar(value=str(int(DISTANCE_THRESHOLD_METERS)))
        self.headed_var = tk.BooleanVar(value=False)
        self.stop_on_auth_var = tk.BooleanVar(value=True)

        self.login_status_var = tk.StringVar()
        self.tracker_status_var = tk.StringVar(value="已停止")
        self.viewer_status_var = tk.StringVar(value="已停止")
        self.db_summary_var = tk.StringVar(value="已記錄 0 個軌跡點")
        self.last_update_var = tk.StringVar(value="尚無更新")
        self.update_interval_var = tk.StringVar(value="—")

        self._build_ui()
        self._refresh_profile_status()
        self._refresh_db_summary()
        self._start_viewer_server()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(150, self._poll_queues)
        self.root.after(5000, self._periodic_summary_refresh)

    def _build_ui(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass

        main = ttk.Frame(self.root, padding=14)
        main.pack(fill=tk.BOTH, expand=True)

        # Header
        header = ttk.Frame(main)
        header.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(
            header,
            text="mumuloctracker",
            font=("Microsoft JhengHei UI", 9),
        ).pack(side=tk.LEFT)
        ttk.Label(
            header,
            textvariable=self.db_summary_var,
            font=("Microsoft JhengHei UI", 9),
            foreground="#2563eb",
        ).pack(side=tk.RIGHT)

        # Status panel
        status_frame = ttk.LabelFrame(main, text="目前狀態", padding=10)
        status_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(status_frame, text="Google 登入設定檔：").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 6)
        )
        ttk.Label(
            status_frame, textvariable=self.login_status_var, font=("Microsoft JhengHei UI", 9, "bold")
        ).grid(row=0, column=1, sticky=tk.W, padx=(0, 20))

        ttk.Label(status_frame, text="追蹤器：").grid(
            row=0, column=2, sticky=tk.W, padx=(0, 6)
        )
        self.lbl_tracker_status = ttk.Label(
            status_frame,
            textvariable=self.tracker_status_var,
            font=("Microsoft JhengHei UI", 9, "bold"),
            foreground="#64748b",
        )
        self.lbl_tracker_status.grid(row=0, column=3, sticky=tk.W, padx=(0, 20))

        ttk.Label(status_frame, text="軌跡圖網頁：").grid(
            row=0, column=4, sticky=tk.W, padx=(0, 6)
        )
        ttk.Label(
            status_frame,
            textvariable=self.viewer_status_var,
            font=("Microsoft JhengHei UI", 9, "bold"),
            foreground="#16a34a",
        ).grid(row=0, column=5, sticky=tk.W)

        ttk.Label(status_frame, text="上次更新：").grid(
            row=1, column=0, sticky=tk.W, padx=(0, 6), pady=(6, 0)
        )
        ttk.Label(
            status_frame,
            textvariable=self.last_update_var,
            font=("Microsoft JhengHei UI", 9, "bold"),
            foreground="#0f172a",
        ).grid(row=1, column=1, columnspan=2, sticky=tk.W, padx=(0, 20), pady=(6, 0))

        ttk.Label(status_frame, text="每次更新間距：").grid(
            row=1, column=3, sticky=tk.W, padx=(0, 6), pady=(6, 0)
        )
        ttk.Label(
            status_frame,
            textvariable=self.update_interval_var,
            font=("Microsoft JhengHei UI", 9, "bold"),
            foreground="#2563eb",
        ).grid(row=1, column=4, columnspan=2, sticky=tk.W, pady=(6, 0))

        # Settings panel
        cfg_frame = ttk.LabelFrame(main, text="追蹤參數設定", padding=10)
        cfg_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(cfg_frame, text="輪詢間隔（分鐘，建議 ≥ 3）：").grid(
            row=0, column=0, sticky=tk.W
        )
        self.entry_interval = ttk.Entry(cfg_frame, textvariable=self.interval_var, width=8)
        self.entry_interval.grid(row=0, column=1, sticky=tk.W, padx=(4, 18))

        ttk.Label(cfg_frame, text="變動記錄門檻（公尺）：").grid(
            row=0, column=2, sticky=tk.W
        )
        self.entry_threshold = ttk.Entry(cfg_frame, textvariable=self.threshold_var, width=8)
        self.entry_threshold.grid(row=0, column=3, sticky=tk.W, padx=(4, 18))

        self.chk_headed = ttk.Checkbutton(
            cfg_frame, text="顯示瀏覽器視窗（除錯）", variable=self.headed_var
        )
        self.chk_headed.grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(8, 0))

        self.chk_stop_auth = ttk.Checkbutton(
            cfg_frame,
            text="遇到 Google 登入過期／驗證時自動停止（防風控）",
            variable=self.stop_on_auth_var,
        )
        self.chk_stop_auth.grid(row=1, column=2, columnspan=3, sticky=tk.W, pady=(8, 0))

        # Action buttons
        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill=tk.X, pady=(0, 10))

        self.btn_login = ttk.Button(
            btn_frame, text="1. 登入 Google 帳號", command=self._on_login_click
        )
        self.btn_login.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_force = ttk.Button(
            btn_frame, text="⚡ 即時更新並記錄", command=self._on_force_update_click
        )
        self.btn_force.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_start = ttk.Button(
            btn_frame, text="▶ 開始持續追蹤", command=self._on_start_click
        )
        self.btn_start.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_stop = ttk.Button(
            btn_frame, text="■ 停止追蹤", command=self._on_stop_click, state=tk.DISABLED
        )
        self.btn_stop.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_map = ttk.Button(
            btn_frame, text="🗺 開啟軌跡圖網頁", command=self._on_open_map_click
        )
        self.btn_map.pack(side=tk.RIGHT)

        # Log area
        log_frame = ttk.LabelFrame(main, text="即時執行紀錄", padding=8)
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            state=tk.DISABLED,
            font=("Consolas", 10),
            wrap=tk.WORD,
            height=14,
        )
        self.log_text.tag_configure(
            "recorded",
            background="#dcfce7",
            foreground="#166534",
            font=("Consolas", 10, "bold"),
        )
        self.log_text.tag_configure("skipped", foreground="#64748b")
        self.log_text.tag_configure(
            "error",
            background="#fee2e2",
            foreground="#991b1b",
            font=("Consolas", 10, "bold"),
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

        bottom_bar = ttk.Frame(log_frame)
        bottom_bar.pack(fill=tk.X, pady=(6, 0))
        ttk.Label(
            bottom_bar,
            text="提示：關閉本視窗會自動安全停止追蹤器與本機網頁伺服器。",
            foreground="#64748b",
            font=("Microsoft JhengHei UI", 9),
        ).pack(side=tk.LEFT)
        ttk.Button(bottom_bar, text="清除日誌", command=self._clear_log).pack(
            side=tk.RIGHT
        )

    def _append_log(self, line: str) -> None:
        self.log_queue.put(line)

    def _log_local(self, msg: str) -> None:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._append_log(f"[{ts}] {msg}")

    def _clear_log(self) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _has_profile(self) -> bool:
        return BROWSER_PROFILE_DIR.exists() and any(BROWSER_PROFILE_DIR.iterdir())

    def _refresh_profile_status(self) -> None:
        if self._has_profile():
            self.login_status_var.set("已設定（browser_profile）")
        else:
            self.login_status_var.set("尚未登入")

    @staticmethod
    def _format_minutes_ago(iso_str: Optional[str]) -> str:
        if not iso_str:
            return "尚無更新"
        try:
            dt = datetime.fromisoformat(iso_str)
            now = datetime.now(timezone.utc).astimezone()
            diff_sec = max(0.0, (now - dt).total_seconds())
            mins = diff_sec / 60.0
            hhmmss = dt.strftime("%H:%M:%S")
            if mins < 1.0:
                return f"剛剛（< 1 分鐘前，{hhmmss}）"
            if mins < 60.0:
                return f"{mins:.1f} 分鐘前（{hhmmss}）"
            hours = int(mins // 60)
            rem_mins = int(round(mins % 60))
            return f"{hours} 小時 {rem_mins} 分鐘前（{hhmmss}）"
        except Exception:
            return iso_str

    @staticmethod
    def _format_interval_minutes(seconds: Optional[float]) -> str:
        if seconds is None:
            return "—"
        mins = max(0.0, float(seconds)) / 60.0
        if mins < 60.0:
            return f"{mins:.1f} 分鐘"
        hours = int(mins // 60)
        rem_mins = int(round(mins % 60))
        return f"{hours} 小時 {rem_mins} 分鐘"

    def _refresh_db_summary(self) -> None:
        try:
            pts = self.db.get_points()
            total_km = sum(float(p.get("distance_from_prev_m") or 0.0) for p in pts) / 1000.0
            self.db_summary_var.set(f"已記錄 {len(pts)} 個軌跡點（累計 {total_km:.2f} km）")

            st = self.db.get_latest_status()
            if st and st.get("checked_at"):
                self.last_update_var.set(self._format_minutes_ago(st.get("checked_at")))
                self.update_interval_var.set(
                    self._format_interval_minutes(st.get("check_interval_sec"))
                )
            else:
                self.last_update_var.set("尚無更新")
                self.update_interval_var.set("—")
        except Exception:
            pass

    def _periodic_summary_refresh(self) -> None:
        self._refresh_db_summary()
        self.root.after(5000, self._periodic_summary_refresh)

    def _start_viewer_server(self) -> None:
        try:
            url = self.viewer.start()
            self.viewer_status_var.set(url)
            self._log_local(f"本機軌跡圖伺服器已啟動：{url}")
        except OSError as exc:
            self.viewer_status_var.set("啟動失敗")
            self._log_local(f"[錯誤] 無法啟動軌跡圖伺服器（埠號可能已被佔用）：{exc}")

    def _parse_params(self) -> Optional[tuple[int, float]]:
        try:
            interval_min = float(self.interval_var.get().strip())
            threshold = float(self.threshold_var.get().strip())
        except ValueError:
            messagebox.showerror("參數錯誤", "輪詢間隔與變動門檻必須是數字。")
            return None
        if interval_min < 1:
            messagebox.showwarning("間隔過短", "為避免觸發 Google 風控，輪詢間隔請至少設定 1 分鐘（建議 5 分鐘以上）。")
            return None
        if threshold < 1:
            messagebox.showwarning("門檻無效", "變動門檻請至少設定 1 公尺。")
            return None
        return int(round(interval_min * 60)), threshold

    def _set_running_ui(
        self, running: bool, mode_label: str = "執行中", is_continuous: bool = False
    ) -> None:
        if running:
            self.tracker_status_var.set(mode_label)
            self.lbl_tracker_status.configure(foreground="#16a34a")
            self.btn_start.configure(state=tk.DISABLED)
            # Keep force-update enabled during continuous tracking so user can trigger anytime!
            self.btn_force.configure(state=tk.NORMAL if is_continuous else tk.DISABLED)
            self.btn_login.configure(state=tk.DISABLED)
            self.btn_stop.configure(state=tk.NORMAL)
            self.entry_interval.configure(state=tk.DISABLED)
            self.entry_threshold.configure(state=tk.DISABLED)
        else:
            self.tracker_status_var.set("已停止")
            self.lbl_tracker_status.configure(foreground="#64748b")
            self.btn_start.configure(state=tk.NORMAL)
            self.btn_force.configure(state=tk.NORMAL)
            self.btn_login.configure(state=tk.NORMAL)
            self.btn_stop.configure(state=tk.DISABLED)
            self.entry_interval.configure(state=tk.NORMAL)
            self.entry_threshold.configure(state=tk.NORMAL)

    def _on_login_click(self) -> None:
        if self.tracker_thread and self.tracker_thread.is_alive():
            messagebox.showinfo("提示", "請先停止追蹤再重新登入。")
            return
        if self.login_thread and self.login_thread.is_alive():
            return

        self._log_local("正在開啟 Chrome 獨立設定檔，請登入 Google 帳號確認看到位置後關閉 Chrome 視窗...")
        self.btn_login.configure(state=tk.DISABLED)
        self.btn_start.configure(state=tk.DISABLED)
        self.btn_force.configure(state=tk.DISABLED)

        def worker() -> None:
            code = run_login_flow()
            self.ui_queue.put(("login_done", code))

        self.login_thread = threading.Thread(target=worker, daemon=True)
        self.login_thread.start()

    def _start_tracker_worker(self, once: bool, force_record: bool = False) -> None:
        if not self._has_profile():
            messagebox.showwarning("尚未登入", "請先點擊「1. 登入 Google 帳號」完成登入設定。")
            return

        params = self._parse_params()
        if params is None:
            return
        interval, threshold = params

        self.stop_event = threading.Event()
        self.trigger_now_event = threading.Event()
        label = "即時強制更新中..." if (once and force_record) else ("單次抓取中..." if once else "持續追蹤中")
        self._set_running_ui(True, mode_label=label, is_continuous=not once)

        headed = self.headed_var.get()
        stop_on_auth = self.stop_on_auth_var.get()

        def worker() -> None:
            code = run_tracker(
                interval_seconds=interval,
                threshold_meters=threshold,
                once=once,
                force_record=force_record,
                headed=headed,
                stop_event=self.stop_event,
                trigger_now_event=self.trigger_now_event,
                log_callback=self._append_log,
                stop_on_auth_error=stop_on_auth,
            )
            self.ui_queue.put(("tracker_done", code))

        self.tracker_thread = threading.Thread(target=worker, daemon=True)
        self.tracker_thread.start()

    def _on_force_update_click(self) -> None:
        if self.tracker_thread and self.tracker_thread.is_alive():
            if self.trigger_now_event is not None:
                self.trigger_now_event.set()
                self._log_local("已發送「即時更新」指令（將忽略間隔與距離門檻立即記錄）...")
            return
        self._start_tracker_worker(once=True, force_record=True)

    def _get_runtime_settings_for_web(self) -> tuple[int, float]:
        try:
            interval_sec = max(60, int(round(float(self.interval_var.get().strip()) * 60)))
        except Exception:
            interval_sec = DEFAULT_POLL_INTERVAL_SECONDS
        try:
            threshold_m = max(1.0, float(self.threshold_var.get().strip()))
        except Exception:
            threshold_m = DISTANCE_THRESHOLD_METERS
        return interval_sec, threshold_m

    def _on_history_saved_from_web(self, history: dict) -> None:
        self.ui_queue.put(("history_saved", history))

    def _trigger_force_refresh_from_web(self) -> tuple[bool, str]:
        if not self._has_profile():
            return False, "尚未登入 Google 帳號，請先在控制台完成登入。"
        if self.login_thread and self.login_thread.is_alive():
            return False, "目前正在執行登入流程，請稍後再試。"
        self.ui_queue.put(("web_force_refresh", None))
        return True, "已觸發即時更新（忽略間隔與距離門檻），請稍候幾秒地圖將自動刷新。"

    def _on_start_click(self) -> None:
        self._start_tracker_worker(once=False, force_record=False)

    def _on_stop_click(self) -> None:
        if self.stop_event is not None:
            self._log_local("正在停止追蹤器（若正在抓取頁面，將於數秒內結束）...")
            self.btn_stop.configure(state=tk.DISABLED)
            self.tracker_status_var.set("停止中...")
            self.stop_event.set()

    def _on_open_map_click(self) -> None:
        if not self.viewer.is_running:
            self._start_viewer_server()
        if self.viewer.is_running:
            webbrowser.open(self.viewer.url)

    def _poll_queues(self) -> None:
        while True:
            try:
                line = self.log_queue.get_nowait()
            except queue.Empty:
                break
            tag = None
            if any(k in line for k in ("[已紀錄", "[已記錄", "[即時強制紀錄", "[即時強制記錄")):
                tag = "recorded"
            elif "[未達門檻]" in line:
                tag = "skipped"
            elif "[錯誤]" in line or "[驗證錯誤]" in line:
                tag = "error"

            self.log_text.configure(state=tk.NORMAL)
            if tag:
                self.log_text.insert(tk.END, line + "\n", tag)
            else:
                self.log_text.insert(tk.END, line + "\n")
            self.log_text.see(tk.END)
            self.log_text.configure(state=tk.DISABLED)
            if tag in ("recorded", "skipped"):
                self._refresh_db_summary()

        while True:
            try:
                event, payload = self.ui_queue.get_nowait()
            except queue.Empty:
                break
            if event == "login_done":
                self._refresh_profile_status()
                self._set_running_ui(False)
                if payload == 0:
                    self._log_local("Chrome 已關閉，登入設定檔已更新。")
                else:
                    self._log_local("[錯誤] 找不到 Google Chrome，請確認系統已安裝 Chrome。")
            elif event == "web_force_refresh":
                self._on_force_update_click()
            elif event == "history_saved":
                self._clear_log()
                self._refresh_db_summary()
                h_name = payload.get("name", "") if isinstance(payload, dict) else ""
                h_cnt = payload.get("point_count", 0) if isinstance(payload, dict) else 0
                self._log_local(
                    f"已將 {h_cnt} 筆軌跡儲存至 History「{h_name}」，並清空視窗與目前軌跡紀錄。"
                )
                if self._has_profile() and not (
                    self.login_thread and self.login_thread.is_alive()
                ):
                    self._log_local("正在自動抓取並記錄新的起點...")
                    self._on_force_update_click()
            elif event == "tracker_done":
                self._set_running_ui(False)
                self._refresh_db_summary()
                if payload == 2:
                    messagebox.showwarning(
                        "需要重新登入 Google",
                        "偵測到 Google 登入過期或安全驗證，追蹤器已自動停止。\n"
                        "請點擊「1. 登入 Google 帳號」重新驗證後再開始追蹤。",
                    )

        self.root.after(150, self._poll_queues)

    def _on_close(self) -> None:
        if self.tracker_thread and self.tracker_thread.is_alive():
            if not messagebox.askyesno(
                "確認關閉", "追蹤器仍在執行中，確定要停止所有服務並關閉視窗嗎？"
            ):
                return
            if self.stop_event is not None:
                self.stop_event.set()
            self.tracker_thread.join(timeout=5.0)
        self.viewer.stop()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    TrackerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
