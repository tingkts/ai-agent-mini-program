import math
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from config import DB_PATH, DISTANCE_THRESHOLD_METERS


@dataclass
class LocationSample:
    name: str
    lat: float
    lng: float
    timestamp_ms: Optional[int] = None
    accuracy_m: Optional[float] = None
    address: Optional[str] = None
    battery_pct: Optional[int] = None
    charging: Optional[bool] = None
    source: str = "rpc"


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance in meters between two WGS84 coordinates."""
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


def _iso_now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _ms_to_iso(timestamp_ms: Optional[int]) -> Optional[str]:
    if not timestamp_ms:
        return None
    try:
        dt = datetime.fromtimestamp(timestamp_ms / 1000.0, tz=timezone.utc).astimezone()
        return dt.isoformat(timespec="seconds")
    except (ValueError, OSError, OverflowError):
        return None


class LocationDB:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS location_points (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at TEXT NOT NULL,
                    reported_at TEXT,
                    reported_ts_ms INTEGER,
                    name TEXT NOT NULL,
                    lat REAL NOT NULL,
                    lng REAL NOT NULL,
                    accuracy_m REAL,
                    address TEXT,
                    battery_pct INTEGER,
                    charging INTEGER,
                    distance_from_prev_m REAL NOT NULL DEFAULT 0.0,
                    source TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_location_points_recorded_at
                    ON location_points(recorded_at);

                CREATE TABLE IF NOT EXISTS latest_status (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    checked_at TEXT NOT NULL,
                    reported_at TEXT,
                    name TEXT,
                    lat REAL,
                    lng REAL,
                    accuracy_m REAL,
                    address TEXT,
                    battery_pct INTEGER,
                    charging INTEGER,
                    distance_from_last_recorded_m REAL,
                    source TEXT,
                    error_message TEXT,
                    check_interval_sec REAL
                );

                CREATE TABLE IF NOT EXISTS histories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL,
                    point_count INTEGER NOT NULL DEFAULT 0,
                    total_distance_m REAL NOT NULL DEFAULT 0.0,
                    start_at TEXT,
                    end_at TEXT
                );

                CREATE TABLE IF NOT EXISTS history_points (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    history_id INTEGER NOT NULL,
                    recorded_at TEXT NOT NULL,
                    reported_at TEXT,
                    reported_ts_ms INTEGER,
                    name TEXT NOT NULL,
                    lat REAL NOT NULL,
                    lng REAL NOT NULL,
                    accuracy_m REAL,
                    address TEXT,
                    battery_pct INTEGER,
                    charging INTEGER,
                    distance_from_prev_m REAL NOT NULL DEFAULT 0.0,
                    source TEXT NOT NULL,
                    FOREIGN KEY (history_id) REFERENCES histories(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_history_points_history_id
                    ON history_points(history_id);
                """
            )
            cols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(latest_status)").fetchall()
            }
            if "check_interval_sec" not in cols:
                conn.execute(
                    "ALTER TABLE latest_status ADD COLUMN check_interval_sec REAL;"
                )

    def get_last_recorded_point(self, name: Optional[str] = None) -> Optional[dict]:
        with self._connect() as conn:
            if name:
                row = conn.execute(
                    "SELECT * FROM location_points WHERE name = ? ORDER BY id DESC LIMIT 1",
                    (name,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM location_points ORDER BY id DESC LIMIT 1"
                ).fetchone()
            return dict(row) if row else None

    def record_if_moved(
        self,
        sample: LocationSample,
        threshold_meters: float = DISTANCE_THRESHOLD_METERS,
        force_record: bool = False,
    ) -> tuple[bool, float, Optional[int]]:
        """
        Update latest_status and insert into location_points if this is the first point,
        if force_record is True, or if the distance from the last recorded point is >= threshold_meters.

        Returns: (was_recorded, distance_from_last_m, new_point_id)
        """
        now_iso = _iso_now()
        reported_iso = _ms_to_iso(sample.timestamp_ms)
        last = self.get_last_recorded_point(sample.name)

        if last is None:
            distance_m = 0.0
            should_record = True
        else:
            distance_m = haversine_meters(
                float(last["lat"]), float(last["lng"]), sample.lat, sample.lng
            )
            should_record = force_record or (distance_m >= threshold_meters)

        new_id: Optional[int] = None
        charging_int = None if sample.charging is None else int(bool(sample.charging))

        with self._connect() as conn:
            prev_status = conn.execute(
                "SELECT checked_at FROM latest_status WHERE id = 1"
            ).fetchone()
            check_interval_sec: Optional[float] = None
            if prev_status and prev_status["checked_at"]:
                try:
                    prev_dt = datetime.fromisoformat(prev_status["checked_at"])
                    now_dt = datetime.fromisoformat(now_iso)
                    diff = (now_dt - prev_dt).total_seconds()
                    if diff >= 0:
                        check_interval_sec = round(diff, 1)
                except ValueError:
                    pass

            if should_record:
                cur = conn.execute(
                    """
                    INSERT INTO location_points (
                        recorded_at, reported_at, reported_ts_ms, name,
                        lat, lng, accuracy_m, address, battery_pct, charging,
                        distance_from_prev_m, source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        now_iso,
                        reported_iso,
                        sample.timestamp_ms,
                        sample.name,
                        sample.lat,
                        sample.lng,
                        sample.accuracy_m,
                        sample.address,
                        sample.battery_pct,
                        charging_int,
                        round(distance_m, 2),
                        sample.source,
                    ),
                )
                new_id = cur.lastrowid

            conn.execute(
                """
                INSERT INTO latest_status (
                    id, checked_at, reported_at, name, lat, lng,
                    accuracy_m, address, battery_pct, charging,
                    distance_from_last_recorded_m, source, error_message,
                    check_interval_sec
                ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
                ON CONFLICT(id) DO UPDATE SET
                    checked_at = excluded.checked_at,
                    reported_at = excluded.reported_at,
                    name = excluded.name,
                    lat = excluded.lat,
                    lng = excluded.lng,
                    accuracy_m = excluded.accuracy_m,
                    address = excluded.address,
                    battery_pct = excluded.battery_pct,
                    charging = excluded.charging,
                    distance_from_last_recorded_m = excluded.distance_from_last_recorded_m,
                    source = excluded.source,
                    error_message = NULL,
                    check_interval_sec = excluded.check_interval_sec
                """,
                (
                    now_iso,
                    reported_iso,
                    sample.name,
                    sample.lat,
                    sample.lng,
                    sample.accuracy_m,
                    sample.address,
                    sample.battery_pct,
                    charging_int,
                    0.0 if should_record else round(distance_m, 2),
                    sample.source,
                    check_interval_sec,
                ),
            )

        return should_record, round(distance_m, 2), new_id

    def record_error(self, error_message: str) -> None:
        now_iso = _iso_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO latest_status (id, checked_at, error_message)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    checked_at = excluded.checked_at,
                    error_message = excluded.error_message
                """,
                (now_iso, error_message),
            )

    def get_points(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> list[dict]:
        clauses = []
        params: list = []

        if start_date:
            clauses.append("recorded_at >= ?")
            params.append(start_date)
        if end_date:
            # If user passes YYYY-MM-DD, include the whole day
            end_val = f"{end_date}T23:59:59+99:99" if len(end_date) == 10 else end_date
            clauses.append("recorded_at <= ?")
            params.append(end_val)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = f"LIMIT {int(limit)}" if limit else ""

        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM location_points {where_sql} ORDER BY id ASC {limit_sql}",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def get_latest_status(self) -> Optional[dict]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM latest_status WHERE id = 1").fetchone()
            return dict(row) if row else None

    def delete_point(self, point_id: int) -> bool:
        """Delete a recorded location point and recalculate the next point's distance."""
        with self._connect() as conn:
            target = conn.execute(
                "SELECT id, name FROM location_points WHERE id = ?", (point_id,)
            ).fetchone()
            if target is None:
                return False

            name = target["name"]
            prev_row = conn.execute(
                "SELECT id, lat, lng FROM location_points WHERE name = ? AND id < ? ORDER BY id DESC LIMIT 1",
                (name, point_id),
            ).fetchone()
            next_row = conn.execute(
                "SELECT id, lat, lng FROM location_points WHERE name = ? AND id > ? ORDER BY id ASC LIMIT 1",
                (name, point_id),
            ).fetchone()

            conn.execute("DELETE FROM location_points WHERE id = ?", (point_id,))

            if next_row is not None:
                if prev_row is not None:
                    new_dist = round(
                        haversine_meters(
                            float(prev_row["lat"]),
                            float(prev_row["lng"]),
                            float(next_row["lat"]),
                            float(next_row["lng"]),
                        ),
                        2,
                    )
                else:
                    new_dist = 0.0
                conn.execute(
                    "UPDATE location_points SET distance_from_prev_m = ? WHERE id = ?",
                    (new_dist, next_row["id"]),
                )

            return True

    def save_current_to_history(self, name: Optional[str] = None) -> Optional[dict]:
        """Archive all current location_points into a new history snapshot and clear current points."""
        now_dt = datetime.now(timezone.utc).astimezone()
        now_iso = now_dt.isoformat(timespec="seconds")
        base_name = (name or now_dt.strftime("%Y%m%d%H%M%S")).strip()

        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM location_points ORDER BY id ASC"
            ).fetchall()
            if not rows:
                return None

            final_name = base_name
            suffix = 1
            while (
                conn.execute(
                    "SELECT 1 FROM histories WHERE name = ?", (final_name,)
                ).fetchone()
                is not None
            ):
                final_name = f"{base_name}_{suffix}"
                suffix += 1

            total_dist = round(
                sum(float(r["distance_from_prev_m"] or 0.0) for r in rows), 2
            )
            start_at = rows[0]["recorded_at"]
            end_at = rows[-1]["recorded_at"]

            cur = conn.execute(
                """
                INSERT INTO histories (
                    name, created_at, point_count, total_distance_m, start_at, end_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (final_name, now_iso, len(rows), total_dist, start_at, end_at),
            )
            history_id = cur.lastrowid

            conn.executemany(
                """
                INSERT INTO history_points (
                    history_id, recorded_at, reported_at, reported_ts_ms, name,
                    lat, lng, accuracy_m, address, battery_pct, charging,
                    distance_from_prev_m, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        history_id,
                        r["recorded_at"],
                        r["reported_at"],
                        r["reported_ts_ms"],
                        r["name"],
                        r["lat"],
                        r["lng"],
                        r["accuracy_m"],
                        r["address"],
                        r["battery_pct"],
                        r["charging"],
                        r["distance_from_prev_m"],
                        r["source"],
                    )
                    for r in rows
                ],
            )

            conn.execute("DELETE FROM location_points")
            conn.execute(
                "UPDATE latest_status SET distance_from_last_recorded_m = 0.0 WHERE id = 1"
            )

            row = conn.execute(
                "SELECT * FROM histories WHERE id = ?", (history_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_histories(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM histories ORDER BY id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_history(self, history_id: int) -> Optional[dict]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM histories WHERE id = ?", (history_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_history_points(self, history_id: int) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM history_points WHERE history_id = ? ORDER BY id ASC",
                (history_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_history(self, history_id: int) -> bool:
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM history_points WHERE history_id = ?", (history_id,)
            )
            cur = conn.execute("DELETE FROM histories WHERE id = ?", (history_id,))
            return cur.rowcount > 0

    def delete_histories(self, history_ids: list[int]) -> int:
        clean_ids = [int(i) for i in history_ids]
        if not clean_ids:
            return 0
        placeholders = ",".join("?" for _ in clean_ids)
        with self._connect() as conn:
            conn.execute(
                f"DELETE FROM history_points WHERE history_id IN ({placeholders})",
                clean_ids,
            )
            cur = conn.execute(
                f"DELETE FROM histories WHERE id IN ({placeholders})",
                clean_ids,
            )
            return cur.rowcount

    def clear_all_histories(self) -> int:
        with self._connect() as conn:
            conn.execute("DELETE FROM history_points")
            cur = conn.execute("DELETE FROM histories")
            return cur.rowcount
