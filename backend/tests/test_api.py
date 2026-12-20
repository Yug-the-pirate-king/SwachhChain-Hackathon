import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

import main


class SwachhChainApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = main.DB_PATH
        self.old_uploads = main.UPLOAD_DIR
        main.DB_PATH = Path(self.temp.name) / "test.db"
        main.UPLOAD_DIR = Path(self.temp.name) / "uploads"
        main.UPLOAD_DIR.mkdir()
        self.client_context = TestClient(main.app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        main.DB_PATH = self.old_db
        main.UPLOAD_DIR = self.old_uploads
        self.temp.cleanup()

    def test_seed_dashboard_route_and_chain(self):
        dashboard = self.client.get("/api/dashboard").json()
        self.assertEqual(dashboard["total_reports"], 8)
        self.assertGreaterEqual(dashboard["awaiting_pickup"], 1)
        self.assertTrue(self.client.get("/api/ledger").json()["valid"])
        route = self.client.post("/api/routes/optimize", json={}).json()
        self.assertTrue(route["report_ids"])
        self.assertGreater(route["distance_km"], 0)
        self.assertEqual(route["stops"][0]["id"], "depot")

    def test_report_handover_chain_and_qr(self):
        image_data = BytesIO()
        Image.new("RGB", (2, 2), "white").save(image_data, format="JPEG")
        image = image_data.getvalue()
        response = self.client.post(
            "/api/reports",
            data={"lat": "28.36", "lng": "79.43", "description": "Demo cleanup", "selected_category": "Plastic"},
            files={"image": ("report.jpg", image, "image/jpeg")},
        )
        self.assertEqual(response.status_code, 200, response.text)
        report = response.json()["report"]
        self.assertEqual(report["category"], "Plastic")
        self.assertIn("manual review", report["classification_source"])
        self.assertEqual(response.json()["credits_earned"], 10)

        report_id = report["id"]
        self.assertEqual(self.client.patch(f"/api/reports/{report_id}/status", json={"status": "verified"}).status_code, 200)
        self.assertEqual(self.client.patch(f"/api/reports/{report_id}/status", json={"status": "collected"}).status_code, 200)
        self.assertTrue(self.client.get("/api/ledger").json()["valid"])
        qr = self.client.get(f"/api/reports/{report_id}/qr")
        self.assertEqual(qr.status_code, 200)
        self.assertEqual(qr.headers["content-type"], "image/png")

    def test_rejects_bad_image_and_detects_tampering_without_mutation(self):
        bad = self.client.post(
            "/api/reports",
            data={"lat": "28.36", "lng": "79.43"},
            files={"image": ("not-image.txt", b"nope", "text/plain")},
        )
        self.assertEqual(bad.status_code, 415)
        demo = self.client.post("/api/ledger/tamper-demo").json()
        self.assertTrue(demo["chain_valid"])
        self.assertTrue(demo["tampering_detected"])
        self.assertFalse(demo["real_chain_changed"])
        self.assertTrue(self.client.get("/api/ledger").json()["valid"])


if __name__ == "__main__":
    unittest.main()
