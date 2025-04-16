import argparse
import random
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from playwright.sync_api import BrowserContext, Page, Response, sync_playwright

from config import (
    BROWSER_PROFILE_DIR,
    DATA_DIR,
    DB_PATH,
    DEFAULT_POLL_INTERVAL_SECONDS,
    DISTANCE_THRESHOLD_METERS,
    TARGET_GAIA_ID,
    TARGET_NAME,
    TARGET_URL,
)
from db import LocationDB, LocationSample
from geocoder import ensure_chinese_address
from parser import parse_coords_from_url, parse_locationsharing_rpc


class AuthExpiredError(RuntimeError):
    """Raised when Google session is expired or requires manual verification."""

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path.home() / r"AppData\Local\Google\Chrome\Application\chrome.exe",
]


def _find_chrome_exe() -> Optional[Path]:
    for path in CHROME_CANDIDATES:
        if path.exists():
            return path
    found = shutil.which("chrome") or shutil.which("google-chrome")
    return Path(found) if found else None


def run_login_flow(profile_dir: Path = BROWSER_PROFILE_DIR) -> int:
    chrome_exe = _find_chrome_exe()
    if chrome_exe is None:
        print("找不到 Google Chrome，請確認系統已安裝 Chrome 瀏覽器。")
        return 1

    profile_dir.mkdir(parents=True, exist_ok=True)
    print("=" * 64)
    print("即將使用獨立設定檔開啟 Google Chrome：")
    print(f"  設定檔目錄: {profile_dir}")
    print("操作步驟：")
    print(f"  1. 在開啟的 Chrome 視窗中登入已被 {TARGET_NAME} 分享位置的 Google 帳號。")
    print(f"  2. 確認地圖上已顯示 {TARGET_NAME} 的即時位置。")
    print("  3. 確認無誤後，直接關閉該 Chrome 視窗即可完成登入設定。")
    print("=" * 64)

    subprocess.run(
        [
            str(chrome_exe),
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            TARGET_URL,
        ],
        check=False,
    )
    print("Chrome 已關閉。登入設定檔已儲存在 browser_profile/，現在可以開始執行追蹤！")
    return 0


def _log(msg: str, log_callback: Optional[Callable[[str], None]] = None) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    if log_callback is not None:
        log_callback(line)
    else:
        print(line, flush=True)


def fetch_target_location(
    page: Page,
    target_url: str = TARGET_URL,
    target_name: str = TARGET_NAME,
    target_gaia_id: str = TARGET_GAIA_ID,
    debug_dump: bool = False,
    wait_seconds: float = 20.0,
) -> LocationSample:
    """Navigate to Google Maps location sharing page and extract target's LocationSample."""
    captured_sample: dict[str, Optional[LocationSample]] = {"sample": None}
    captured_raw: dict[str, Optional[str]] = {"text": None}

    def on_response(response: Response) -> None:
        url = response.url
        if "Qt4aBe" not in url and "locationsharing/read" not in url:
            return
        try:
            text = response.text()
        except Exception:
            return
        captured_raw["text"] = text
        sample = parse_locationsharing_rpc(
            text, target_name=target_name, target_gaia_id=target_gaia_id
        )
        if sample is not None:
            captured_sample["sample"] = sample

    page.on("response", on_response)
    try:
        page.goto(target_url, wait_until="domcontentloaded", timeout=45000)

        deadline = time.monotonic() + wait_seconds
        while time.monotonic() < deadline:
            if captured_sample["sample"] is not None:
                break
            if "accounts.google.com" in page.url:
                raise AuthExpiredError(
                    "Google 登入已過期或觸發安全驗證，請重新點擊「登入 Google 帳號」（或執行 tracker.py --login）。"
                )
            page.wait_for_timeout(500)

        if debug_dump and captured_raw["text"]:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            (DATA_DIR / "last_rpc_debug.txt").write_text(
                captured_raw["text"], encoding="utf-8"
            )

        if captured_sample["sample"] is not None:
            return captured_sample["sample"]

        # Fallback: verify target name is visible on page and read coordinates from URL
        body_text = ""
        try:
            body_text = page.locator("body").inner_text(timeout=5000)
        except Exception:
            pass

        if "登入" in body_text and target_name.lower() not in body_text.lower():
            raise AuthExpiredError(
                "尚未登入或帳號沒有檢視權限，請重新登入並確認地圖能看到目標位置。"
            )

        raise RuntimeError(
            f"未收到 Google 即時位置資料回應（Qt4aBe / locationsharing），"
            f"為避免誤記地圖畫面中心座標已略過本次抓取。請確認 {target_name} 仍有分享即時位置。"
        )
    finally:
        page.remove_listener("response", on_response)


def _open_persistent_context(
    playwright_instance, profile_dir: Path, headed: bool
) -> BrowserContext:
    return playwright_instance.chromium.launch_persistent_context(
        user_data_dir=str(profile_dir),
        channel="chrome",
        headless=not headed,
        locale="zh-TW",
        extra_http_headers={"Accept-Language": "zh-TW,zh;q=0.9"},
        viewport={"width": 1280, "height": 800},
        args=["--disable-blink-features=AutomationControlled", "--lang=zh-TW"],
    )


def run_tracker(
    interval_seconds: int = DEFAULT_POLL_INTERVAL_SECONDS,
    threshold_meters: float = DISTANCE_THRESHOLD_METERS,
    once: bool = False,
    force_record: bool = False,
    headed: bool = False,
    debug_dump: bool = False,
    profile_dir: Path = BROWSER_PROFILE_DIR,
    db_path: Path = DB_PATH,
    stop_event: Optional[threading.Event] = None,
    trigger_now_event: Optional[threading.Event] = None,
    log_callback: Optional[Callable[[str], None]] = None,
    stop_on_auth_error: bool = True,
) -> int:
    if not profile_dir.exists() or not any(profile_dir.iterdir()):
        _log("尚未設定 Google 登入設定檔，請先登入 Google 帳號。", log_callback)
        return 1

    db = LocationDB(db_path=db_path)
    interval_min = interval_seconds / 60.0
    interval_label = (
        f"{int(interval_min)} 分鐘"
        if interval_min.is_integer()
        else f"{interval_min:.1f} 分鐘"
    )
    mode_desc = "即時強制紀錄" if (once and force_record) else ("單次" if once else "持續監控")
    _log(
        f"啟動追蹤器 | 目標: {TARGET_NAME} | 門檻: {threshold_meters:.0f}m | "
        f"間隔: {interval_label} | 模式: {mode_desc}",
        log_callback,
    )

    next_force = force_record

    with sync_playwright() as p:
        context: Optional[BrowserContext] = None
        try:
            while not (stop_event and stop_event.is_set()):
                is_forced_now = next_force
                next_force = False
                try:
                    if context is None:
                        context = _open_persistent_context(p, profile_dir, headed=headed)
                    page = context.pages[0] if context.pages else context.new_page()

                    sample = fetch_target_location(page, debug_dump=debug_dump)
                    sample.address = ensure_chinese_address(
                        sample.lat, sample.lng, sample.address
                    )
                    recorded, dist_m, point_id = db.record_if_moved(
                        sample,
                        threshold_meters=threshold_meters,
                        force_record=is_forced_now,
                    )
                    latest_st = db.get_latest_status()
                    gap_sec = (
                        latest_st.get("check_interval_sec")
                        if latest_st is not None
                        else None
                    )
                    gap_str = (
                        f" | 更新間距 {gap_sec / 60.0:.1f} 分鐘"
                        if gap_sec is not None
                        else ""
                    )

                    battery_str = (
                        f" | 電量 {sample.battery_pct}%"
                        if sample.battery_pct is not None
                        else ""
                    )
                    addr_str = f" | {sample.address}" if sample.address else ""

                    if recorded:
                        tag = f"[即時強制紀錄 #{point_id}]" if is_forced_now else f"[已紀錄 #{point_id}]"
                        reason = "（忽略距離門檻）" if is_forced_now else f"(>= {threshold_meters:.0f}m)"
                        _log(
                            f"{tag} {sample.name} 移動 {dist_m:.1f}m "
                            f"{reason} -> ({sample.lat:.6f}, {sample.lng:.6f})"
                            f"{addr_str}{battery_str}{gap_str}",
                            log_callback,
                        )
                    else:
                        _log(
                            f"[未達門檻] {sample.name} 移動 {dist_m:.1f}m "
                            f"(< {threshold_meters:.0f}m) -> ({sample.lat:.6f}, {sample.lng:.6f})"
                            f"{addr_str}{battery_str}{gap_str}",
                            log_callback,
                        )
                except KeyboardInterrupt:
                    raise
                except AuthExpiredError as exc:
                    err_msg = str(exc)
                    _log(f"[驗證錯誤] {err_msg}", log_callback)
                    db.record_error(err_msg)
                    if context is not None:
                        try:
                            context.close()
                        except Exception:
                            pass
                        context = None
                    if stop_on_auth_error:
                        _log("已自動停止輪詢，避免重複觸發 Google 安全驗證。", log_callback)
                        return 2
                except Exception as exc:
                    err_msg = str(exc)
                    _log(f"[錯誤] {err_msg}", log_callback)
                    db.record_error(err_msg)
                    if context is not None:
                        try:
                            context.close()
                        except Exception:
                            pass
                        context = None

                if once:
                    break

                jitter = random.uniform(
                    -min(15.0, interval_seconds * 0.1),
                    min(15.0, interval_seconds * 0.1),
                )
                sleep_sec = max(30.0, interval_seconds + jitter)
                deadline = time.monotonic() + sleep_sec
                while time.monotonic() < deadline:
                    if stop_event is not None and stop_event.is_set():
                        break
                    if trigger_now_event is not None and trigger_now_event.is_set():
                        trigger_now_event.clear()
                        next_force = True
                        _log("收到即時更新指令，立即抓取並強制記錄...", log_callback)
                        break
                    time.sleep(0.25)
        except KeyboardInterrupt:
            _log("收到中斷訊號，正在停止追蹤器...", log_callback)
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass
            _log("追蹤器已停止。", log_callback)

    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Google 地圖即時位置分享追蹤器（超過指定距離自動記錄）"
    )
    parser.add_argument(
        "--login",
        action="store_true",
        help="開啟獨立 Chrome 視窗讓使用者手動登入 Google 帳號",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="只執行一次抓取後結束",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="忽略移動距離門檻，強制記錄此次抓取的位置",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="顯示瀏覽器視窗（方便除錯或觀察畫面）",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_POLL_INTERVAL_SECONDS,
        help=f"抓取間隔秒數（預設 {DEFAULT_POLL_INTERVAL_SECONDS} 秒）",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=DISTANCE_THRESHOLD_METERS,
        help=f"位置變動記錄門檻，單位公尺（預設 {DISTANCE_THRESHOLD_METERS:.0f} 公尺）",
    )
    parser.add_argument(
        "--debug-dump",
        action="store_true",
        help="將最後一次收到的 RPC 原始回應寫入 data/last_rpc_debug.txt",
    )
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()
    if args.login:
        return run_login_flow()
    return run_tracker(
        interval_seconds=max(15, args.interval),
        threshold_meters=max(1.0, args.threshold),
        once=args.once,
        force_record=args.force,
        headed=args.headed,
        debug_dump=args.debug_dump,
    )


if __name__ == "__main__":
    sys.exit(main())
