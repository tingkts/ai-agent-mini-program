import argparse
import csv
import io
import json
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import parse_qs, urlparse

from config import (
    DB_PATH,
    DEFAULT_POLL_INTERVAL_SECONDS,
    DEFAULT_VIEWER_HOST,
    DEFAULT_VIEWER_PORT,
    DISTANCE_THRESHOLD_METERS,
    TARGET_NAME,
    WEB_DIR,
)
from db import LocationDB


def _points_to_csv_bytes(points: list[dict]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "recorded_at",
            "reported_at",
            "name",
            "lat",
            "lng",
            "distance_from_prev_m",
            "accuracy_m",
            "battery_pct",
            "address",
            "source",
        ]
    )
    for p in points:
        writer.writerow(
            [
                p["id"],
                p["recorded_at"],
                p["reported_at"] or "",
                p["name"],
                p["lat"],
                p["lng"],
                p["distance_from_prev_m"],
                p["accuracy_m"] if p["accuracy_m"] is not None else "",
                p["battery_pct"] if p["battery_pct"] is not None else "",
                p["address"] or "",
                p["source"],
            ]
        )
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def create_handler(
    db_path: Path = DB_PATH,
    web_dir: Path = WEB_DIR,
    on_force_refresh: Optional[Callable[[], tuple[bool, str]]] = None,
    get_runtime_settings: Optional[Callable[[], tuple[int, float]]] = None,
    on_history_saved: Optional[Callable[[dict], None]] = None,
):
    db = LocationDB(db_path=db_path)

    class TrajectoryRequestHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            # Keep terminal output clean
            return

        def _send_bytes(
            self,
            data: bytes,
            content_type: str,
            status: int = HTTPStatus.OK,
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, obj: dict, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self._send_bytes(body, "application/json; charset=utf-8", status=status)

        def _read_json_body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
                return data if isinstance(data, dict) else {}
            except Exception:
                return {}

        def _get_settings(self) -> tuple[int, float]:
            return (
                get_runtime_settings()
                if get_runtime_settings is not None
                else (DEFAULT_POLL_INTERVAL_SECONDS, DISTANCE_THRESHOLD_METERS)
            )

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)
            start_date = (query.get("start") or [None])[0] or None
            end_date = (query.get("end") or [None])[0] or None

            if path in ("/", "/index.html"):
                index_file = web_dir / "index.html"
                if not index_file.exists():
                    self._send_bytes(
                        b"index.html not found",
                        "text/plain; charset=utf-8",
                        HTTPStatus.NOT_FOUND,
                    )
                    return
                self._send_bytes(
                    index_file.read_bytes(), "text/html; charset=utf-8"
                )
                return

            if path in ("/history", "/history.html"):
                history_file = web_dir / "history.html"
                if not history_file.exists():
                    self._send_bytes(
                        b"history.html not found",
                        "text/plain; charset=utf-8",
                        HTTPStatus.NOT_FOUND,
                    )
                    return
                self._send_bytes(
                    history_file.read_bytes(), "text/html; charset=utf-8"
                )
                return

            if path in ("/vendor/leaflet/leaflet.css", "/vendor/leaflet/leaflet.js"):
                asset_file = (web_dir / path.lstrip("/")).resolve()
                if not asset_file.exists() or not asset_file.is_relative_to(web_dir.resolve()):
                    self._send_bytes(
                        b"Not Found", "text/plain; charset=utf-8", HTTPStatus.NOT_FOUND
                    )
                    return
                ctype = (
                    "text/css; charset=utf-8"
                    if path.endswith(".css")
                    else "application/javascript; charset=utf-8"
                )
                self._send_bytes(asset_file.read_bytes(), ctype)
                return

            if path == "/api/points":
                points = db.get_points(start_date=start_date, end_date=end_date)
                total_dist = round(
                    sum(float(p.get("distance_from_prev_m") or 0.0) for p in points), 2
                )
                latest_status = db.get_latest_status()
                poll_sec, threshold_m = self._get_settings()
                self._send_json(
                    {
                        "target_name": TARGET_NAME,
                        "poll_interval_seconds": poll_sec,
                        "threshold_meters": threshold_m,
                        "count": len(points),
                        "total_distance_m": total_dist,
                        "points": points,
                        "latest_status": latest_status,
                        "is_history": False,
                    }
                )
                return

            if path == "/api/histories":
                self._send_json({"histories": db.list_histories()})
                return

            if path.startswith("/api/histories/"):
                parts = [p for p in path[len("/api/histories/") :].split("/") if p]
                if len(parts) == 2 and parts[0].isdigit() and parts[1] == "points":
                    hid = int(parts[0])
                    hist = db.get_history(hid)
                    if hist is None:
                        self._send_json(
                            {"ok": False, "message": f"找不到歷史紀錄 #{hid}"},
                            status=HTTPStatus.NOT_FOUND,
                        )
                        return
                    points = db.get_history_points(hid)
                    poll_sec, threshold_m = self._get_settings()
                    self._send_json(
                        {
                            "target_name": TARGET_NAME,
                            "poll_interval_seconds": poll_sec,
                            "threshold_meters": threshold_m,
                            "count": len(points),
                            "total_distance_m": hist["total_distance_m"],
                            "points": points,
                            "latest_status": None,
                            "is_history": True,
                            "history": hist,
                        }
                    )
                    return

                if len(parts) == 2 and parts[0].isdigit() and parts[1] == "export.csv":
                    hid = int(parts[0])
                    hist = db.get_history(hid)
                    if hist is None:
                        self._send_bytes(
                            b"Not Found",
                            "text/plain; charset=utf-8",
                            HTTPStatus.NOT_FOUND,
                        )
                        return
                    points = db.get_history_points(hid)
                    csv_bytes = _points_to_csv_bytes(points)
                    fname = f"history_{hist['name']}.csv"
                    self._send_bytes(
                        csv_bytes,
                        "text/csv; charset=utf-8",
                        extra_headers={
                            "Content-Disposition": f'attachment; filename="{fname}"'
                        },
                    )
                    return

            if path == "/api/export.csv":
                points = db.get_points(start_date=start_date, end_date=end_date)
                csv_bytes = _points_to_csv_bytes(points)
                self._send_bytes(
                    csv_bytes,
                    "text/csv; charset=utf-8",
                    extra_headers={
                        "Content-Disposition": 'attachment; filename="trajectory.csv"'
                    },
                )
                return

            self._send_bytes(
                b"Not Found", "text/plain; charset=utf-8", HTTPStatus.NOT_FOUND
            )

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/refresh-now":
                if on_force_refresh is None:
                    self._send_json(
                        {
                            "ok": False,
                            "message": "目前為純檢視模式，請透過 GUI 控制台使用即時更新功能。",
                        },
                        status=HTTPStatus.SERVICE_UNAVAILABLE,
                    )
                    return
                ok, msg = on_force_refresh()
                self._send_json(
                    {"ok": ok, "message": msg},
                    status=HTTPStatus.OK if ok else HTTPStatus.CONFLICT,
                )
                return

            if parsed.path == "/api/histories/save":
                history = db.save_current_to_history()
                if history is None:
                    self._send_json(
                        {"ok": False, "message": "目前沒有可儲存的軌跡點。"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
                if on_history_saved is not None:
                    try:
                        on_history_saved(history)
                    except Exception:
                        pass
                self._send_json({"ok": True, "history": history})
                return

            if parsed.path == "/api/histories/batch-delete":
                body = self._read_json_body()
                raw_ids = body.get("ids")
                if not isinstance(raw_ids, list):
                    self._send_json(
                        {"ok": False, "message": "請提供要刪除的 ID 清單。"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
                valid_ids = [int(x) for x in raw_ids if str(x).isdigit()]
                deleted_count = db.delete_histories(valid_ids)
                self._send_json({"ok": True, "deleted_count": deleted_count})
                return

            self._send_bytes(
                b"Not Found", "text/plain; charset=utf-8", HTTPStatus.NOT_FOUND
            )

        def do_DELETE(self) -> None:
            parsed = urlparse(self.path)
            prefix = "/api/points/"
            if parsed.path.startswith(prefix):
                raw_id = parsed.path[len(prefix) :].strip("/")
                if not raw_id.isdigit():
                    self._send_json(
                        {"ok": False, "message": "無效的點位 ID"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
                point_id = int(raw_id)
                deleted = db.delete_point(point_id)
                if not deleted:
                    self._send_json(
                        {"ok": False, "message": f"找不到點位 #{point_id}"},
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                self._send_json({"ok": True, "deleted_id": point_id})
                return

            if parsed.path == "/api/histories":
                deleted_count = db.clear_all_histories()
                self._send_json({"ok": True, "deleted_count": deleted_count})
                return

            hist_prefix = "/api/histories/"
            if parsed.path.startswith(hist_prefix):
                raw_id = parsed.path[len(hist_prefix) :].strip("/")
                if not raw_id.isdigit():
                    self._send_json(
                        {"ok": False, "message": "無效的歷史紀錄 ID"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
                hid = int(raw_id)
                if not db.delete_history(hid):
                    self._send_json(
                        {"ok": False, "message": f"找不到歷史紀錄 #{hid}"},
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                self._send_json({"ok": True, "deleted_id": hid})
                return

            self._send_bytes(
                b"Not Found", "text/plain; charset=utf-8", HTTPStatus.NOT_FOUND
            )

    return TrajectoryRequestHandler


class ViewerServer:
    """Manageable background HTTP server for the trajectory viewer."""

    def __init__(
        self,
        host: str = DEFAULT_VIEWER_HOST,
        port: int = DEFAULT_VIEWER_PORT,
        db_path: Path = DB_PATH,
        on_force_refresh: Optional[Callable[[], tuple[bool, str]]] = None,
        get_runtime_settings: Optional[Callable[[], tuple[int, float]]] = None,
        on_history_saved: Optional[Callable[[dict], None]] = None,
    ):
        self.host = host
        self.port = port
        self.db_path = db_path
        self.on_force_refresh = on_force_refresh
        self.get_runtime_settings = get_runtime_settings
        self.on_history_saved = on_history_saved
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def is_running(self) -> bool:
        return self._server is not None and self._thread is not None and self._thread.is_alive()

    @property
    def url(self) -> str:
        actual_port = self._server.server_address[1] if self._server else self.port
        return f"http://{self.host}:{actual_port}"

    def start(self) -> str:
        if self.is_running:
            return self.url
        self._server = ThreadingHTTPServer(
            (self.host, self.port),
            create_handler(
                db_path=self.db_path,
                on_force_refresh=self.on_force_refresh,
                get_runtime_settings=self.get_runtime_settings,
                on_history_saved=self.on_history_saved,
            ),
        )
        self._thread = threading.Thread(
            target=self._server.serve_forever, daemon=True
        )
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None
            self._thread = None


def run_viewer(
    host: str = DEFAULT_VIEWER_HOST,
    port: int = DEFAULT_VIEWER_PORT,
    open_browser: bool = False,
    db_path: Path = DB_PATH,
) -> int:
    server = ThreadingHTTPServer((host, port), create_handler(db_path=db_path))
    url = f"http://{host}:{port}"
    print(f"軌跡圖伺服器已啟動：{url}", flush=True)
    print("按 Ctrl+C 可停止伺服器。", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在關閉軌跡圖伺服器...")
    finally:
        server.server_close()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="mumuloctracker 移動軌跡圖網頁伺服器")
    parser.add_argument("--host", default=DEFAULT_VIEWER_HOST, help="監聽位址")
    parser.add_argument(
        "--port", type=int, default=DEFAULT_VIEWER_PORT, help="監聽埠號（預設 8765）"
    )
    parser.add_argument("--open", action="store_true", help="啟動後自動開啟瀏覽器")
    args = parser.parse_args()
    return run_viewer(host=args.host, port=args.port, open_browser=args.open)


if __name__ == "__main__":
    sys.exit(main())
