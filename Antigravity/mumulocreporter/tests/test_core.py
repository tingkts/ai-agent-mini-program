import json
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from db import LocationDB, LocationSample, haversine_meters
from geocoder import format_zh_tw_address, has_chinese
from parser import parse_coords_from_url, parse_locationsharing_rpc
from viewer import create_handler

TEST_NAME = "Alice Chen"
TEST_GAIA_ID = "100000000000000000001"


class TestCore(unittest.TestCase):
    def test_haversine_meters(self):
        # ~100m north of Taipei 101
        d_short = haversine_meters(25.0330, 121.5654, 25.0339, 121.5654)
        self.assertGreater(d_short, 90.0)
        self.assertLess(d_short, 110.0)

        # ~611m north of Taipei 101
        d_long = haversine_meters(25.0330, 121.5654, 25.0385, 121.5654)
        self.assertGreater(d_long, 600.0)
        self.assertLess(d_long, 630.0)

    def test_record_if_moved_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = LocationDB(Path(tmp) / "test.db")

            # 1st point always recorded
            s1 = LocationSample(
                name=TEST_NAME,
                lat=25.0330,
                lng=121.5654,
                address="台北市信義區",
                battery_pct=85,
            )
            recorded, dist, pid = db.record_if_moved(s1, threshold_meters=500.0)
            self.assertTrue(recorded)
            self.assertEqual(dist, 0.0)
            self.assertEqual(pid, 1)

            # 2nd point moved ~100m -> skipped, latest_status updated
            s2 = LocationSample(
                name=TEST_NAME,
                lat=25.0339,
                lng=121.5654,
                address="台北市信義區附近",
                battery_pct=84,
            )
            recorded, dist, pid = db.record_if_moved(s2, threshold_meters=500.0)
            self.assertFalse(recorded)
            self.assertLess(dist, 500.0)
            self.assertIsNone(pid)
            self.assertEqual(len(db.get_points()), 1)
            status = db.get_latest_status()
            self.assertEqual(status["battery_pct"], 84)
            self.assertGreater(status["distance_from_last_recorded_m"], 90.0)

            # 3rd point moved ~611m from 1st point -> recorded
            s3 = LocationSample(
                name=TEST_NAME,
                lat=25.0385,
                lng=121.5654,
                address="台北市信義區忠孝東路",
                battery_pct=80,
            )
            recorded, dist, pid = db.record_if_moved(s3, threshold_meters=500.0)
            self.assertTrue(recorded)
            self.assertGreaterEqual(dist, 500.0)
            self.assertEqual(pid, 2)
            self.assertEqual(len(db.get_points()), 2)

            # 4th point moved 0m, but force_record=True -> recorded anyway!
            recorded, dist, pid = db.record_if_moved(
                s3, threshold_meters=500.0, force_record=True
            )
            self.assertTrue(recorded)
            self.assertEqual(dist, 0.0)
            self.assertEqual(pid, 3)
            self.assertEqual(len(db.get_points()), 3)

    def test_delete_point_recalculates_distance(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = LocationDB(Path(tmp) / "delete_test.db")
            p1 = LocationSample(name=TEST_NAME, lat=25.030, lng=121.565)
            p2 = LocationSample(name=TEST_NAME, lat=25.036, lng=121.565)
            p3 = LocationSample(name=TEST_NAME, lat=25.042, lng=121.565)
            _, _, id1 = db.record_if_moved(p1)
            _, _, id2 = db.record_if_moved(p2)
            _, _, id3 = db.record_if_moved(p3)

            # Delete middle point -> p3 distance should now be p1->p3 (~1334m)
            self.assertTrue(db.delete_point(id2))
            pts = db.get_points()
            self.assertEqual([p["id"] for p in pts], [id1, id3])
            self.assertGreater(pts[1]["distance_from_prev_m"], 1200.0)

            # Delete first point -> p3 becomes start with distance 0.0
            self.assertTrue(db.delete_point(id1))
            pts = db.get_points()
            self.assertEqual([p["id"] for p in pts], [id3])
            self.assertEqual(pts[0]["distance_from_prev_m"], 0.0)

            # Deleting non-existent ID returns False
            self.assertFalse(db.delete_point(99999))

    def test_save_and_manage_histories(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = LocationDB(Path(tmp) / "history_test.db")
            # Empty DB returns None
            self.assertIsNone(db.save_current_to_history())

            db.record_if_moved(LocationSample(name=TEST_NAME, lat=25.0330, lng=121.5654))
            db.record_if_moved(LocationSample(name=TEST_NAME, lat=25.0390, lng=121.5654))
            h1 = db.save_current_to_history(name="20261204120000")
            self.assertIsNotNone(h1)
            self.assertEqual(h1["name"], "20261204120000")
            self.assertEqual(h1["point_count"], 2)
            # Current points cleared after save
            self.assertEqual(len(db.get_points()), 0)
            self.assertEqual(len(db.get_history_points(h1["id"])), 2)

            # Save two more histories to test batch delete & clear all
            db.record_if_moved(LocationSample(name=TEST_NAME, lat=25.0400, lng=121.5654))
            h2 = db.save_current_to_history(name="20261204120500")
            db.record_if_moved(LocationSample(name=TEST_NAME, lat=25.0450, lng=121.5654))
            h3 = db.save_current_to_history(name="20261204121000")

            self.assertEqual(len(db.list_histories()), 3)
            self.assertTrue(db.delete_history(h1["id"]))
            self.assertEqual(len(db.list_histories()), 2)
            self.assertEqual(db.delete_histories([h2["id"]]), 1)
            self.assertEqual(len(db.list_histories()), 1)
            self.assertEqual(db.clear_all_histories(), 1)
            self.assertEqual(len(db.list_histories()), 0)

    def test_chinese_address_formatting(self):
        self.assertFalse(has_chinese("No. 1, Shifu Rd, Xinyi District"))
        self.assertTrue(has_chinese("台北市信義區市府路1號"))
        formatted = format_zh_tw_address(
            {
                "postcode": "110",
                "city": "台北市",
                "suburb": "信義區",
                "village": "西村里",
                "road": "市府路",
                "house_number": "1",
            }
        )
        self.assertEqual(formatted, "110 台北市信義區西村里市府路1號")

    def test_parse_locationsharing_rpc(self):
        mock_payload = [
            [
                [
                    [
                        TEST_GAIA_ID,
                        "https://example.com/avatar.jpg",
                        None,
                        TEST_NAME,
                    ],
                    [
                        None,
                        [None, 121.5654, 25.0330],
                        1733100000000,
                        18,
                        "110台灣台北市信義區",
                        None,
                        "TW",
                    ],
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    [1, 78],
                ]
            ]
        ]
        raw = ")]}'\n" + json.dumps(mock_payload, ensure_ascii=False)
        sample = parse_locationsharing_rpc(
            raw, target_name=TEST_NAME, target_gaia_id=TEST_GAIA_ID
        )
        self.assertIsNotNone(sample)
        self.assertEqual(sample.name, TEST_NAME)
        self.assertAlmostEqual(sample.lat, 25.0330, places=6)
        self.assertAlmostEqual(sample.lng, 121.5654, places=6)
        self.assertEqual(sample.timestamp_ms, 1733100000000)
        self.assertEqual(sample.accuracy_m, 18.0)
        self.assertEqual(sample.address, "110台灣台北市信義區")
        self.assertEqual(sample.battery_pct, 78)
        self.assertTrue(sample.charging)

    def test_parse_batchexecute_rpc(self):
        inner = [
            [
                [
                    [TEST_GAIA_ID, "https://example.com/a.jpg", None, TEST_NAME],
                    [None, [None, 121.5654, 25.0330], 1796182104122, 100, "台北市信義區市府路1號"],
                    None, None, None, None, None, None, None, None, None, None, None,
                    [0, 93],
                ]
            ]
        ]
        outer = [["wrb.fr", "Qt4aBe", json.dumps(inner, ensure_ascii=False), None, None, None, "generic"]]
        raw = ")]}'\n\n512\n" + json.dumps(outer, ensure_ascii=False)
        sample = parse_locationsharing_rpc(
            raw, target_name=TEST_NAME, target_gaia_id=TEST_GAIA_ID
        )
        self.assertIsNotNone(sample)
        self.assertEqual(sample.name, TEST_NAME)
        self.assertAlmostEqual(sample.lat, 25.0330, places=6)
        self.assertAlmostEqual(sample.lng, 121.5654, places=6)
        self.assertEqual(sample.address, "台北市信義區市府路1號")
        self.assertEqual(sample.battery_pct, 93)
        self.assertFalse(sample.charging)
        self.assertEqual(sample.source, "rpc")

    def test_parse_coords_from_url(self):
        url = (
            "https://www.google.com.tw/maps/@25.0330,121.5654,15z/"
            "data=!3m1!4b1!4m4!7m3!1m1!1s100000000000000000001!2e2?hl=zh-TW"
        )
        coords = parse_coords_from_url(url)
        self.assertEqual(coords, (25.0330, 121.5654))

    def test_viewer_http_endpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "viewer_test.db"
            db = LocationDB(db_path)
            db.record_if_moved(
                LocationSample(
                    name=TEST_NAME,
                    lat=25.0330,
                    lng=121.5654,
                    address="起點地址",
                    battery_pct=90,
                )
            )
            db.record_if_moved(
                LocationSample(
                    name=TEST_NAME,
                    lat=25.0390,
                    lng=121.5654,
                    address="終點地址",
                    battery_pct=88,
                )
            )

            triggered = {"called": False}

            def mock_refresh():
                triggered["called"] = True
                return True, "triggered"

            server = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                create_handler(db_path=db_path, on_force_refresh=mock_refresh),
            )
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as resp:
                    self.assertEqual(resp.status, 200)
                    html = resp.read().decode("utf-8")
                    self.assertIn("mumuloctracker", html)
                    self.assertIn("/vendor/leaflet/leaflet.js", html)
                    self.assertNotIn("unpkg.com", html)

                with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/vendor/leaflet/leaflet.js"
                ) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertGreater(len(resp.read()), 100000)

                with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/vendor/leaflet/leaflet.css"
                ) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertGreater(len(resp.read()), 5000)

                with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/points"
                ) as resp:
                    self.assertEqual(resp.status, 200)
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(data["count"], 2)
                    self.assertGreater(data["total_distance_m"], 600.0)

                with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/export.csv"
                ) as resp:
                    self.assertEqual(resp.status, 200)
                    csv_text = resp.read().decode("utf-8-sig")
                    self.assertIn("起點地址", csv_text)
                    self.assertIn("終點地址", csv_text)

                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/refresh-now",
                    data=b"",
                    method="POST",
                )
                with urllib.request.urlopen(req) as resp:
                    self.assertEqual(resp.status, 200)
                    body = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(body["ok"])
                    self.assertTrue(triggered["called"])
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
