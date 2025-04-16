import argparse
import sys
import threading

from config import (
    DEFAULT_POLL_INTERVAL_SECONDS,
    DEFAULT_VIEWER_HOST,
    DEFAULT_VIEWER_PORT,
    DISTANCE_THRESHOLD_METERS,
)
from tracker import run_tracker
from viewer import run_viewer


def main() -> int:
    parser = argparse.ArgumentParser(
        description="同時啟動位置追蹤器與軌跡圖網頁伺服器"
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
        "--port",
        type=int,
        default=DEFAULT_VIEWER_PORT,
        help=f"軌跡圖網頁埠號（預設 {DEFAULT_VIEWER_PORT}）",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="顯示追蹤器瀏覽器視窗",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="啟動後自動開啟軌跡圖網頁",
    )
    args = parser.parse_args()

    viewer_thread = threading.Thread(
        target=run_viewer,
        kwargs={
            "host": DEFAULT_VIEWER_HOST,
            "port": args.port,
            "open_browser": args.open,
        },
        daemon=True,
    )
    viewer_thread.start()

    return run_tracker(
        interval_seconds=max(15, args.interval),
        threshold_meters=max(1.0, args.threshold),
        headed=args.headed,
    )


if __name__ == "__main__":
    sys.exit(main())
