import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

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
        feed = self.client.get("/api/sensors").json()
        self.assertFalse(feed["hardware_connected"])
        self.assertEqual(feed["bin_count"], 6)
        self.assertGreaterEqual(feed["pickup_count"], 1)
        with patch("main.fetch_osrm_route", return_value=None):
            route = self.client.post("/api/routes/optimize", json={}).json()
        self.assertTrue(route["report_ids"])
        self.assertTrue(route["sensor_ids"])
        self.assertGreater(len(route["stop_ids"]), len(route["report_ids"]))
        self.assertGreater(route["distance_km"], 0)
        self.assertEqual(route["stops"][0]["id"], "depot")

    def test_report_handover_chain_and_qr(self):
        image_data = BytesIO()
        Image.new("RGB", (2, 2), "white").save(image_data, format="JPEG")
        image = image_data.getvalue()
        with patch("main.classify_image", return_value={
            "category": "Plastic",
            "confidence": 0.91,
            "probabilities": {"Wet": 0.02, "Dry": 0.03, "Plastic": 0.91, "Hazardous": 0.04},
            "review_required": False,
            "source": "local MobileNetV2",
            "inference_ms": 5.2,
            "is_waste": None,
        }):
            response = self.client.post(
                "/api/reports",
                data={"lat": "19.0176", "lng": "72.8562", "volume_l": "12", "description": "Demo cleanup", "selected_category": "Plastic"},
                files={"image": ("report.jpg", image, "image/jpeg")},
            )
        self.assertEqual(response.status_code, 200, response.text)
        report = response.json()["report"]
        self.assertEqual(report["category"], "Plastic")
        self.assertEqual(report["volume_l"], 12)
        self.assertIn("local MobileNetV2", report["classification_source"])
        self.assertEqual(response.json()["credits_earned"], 2)
        self.assertEqual(response.json()["pending_credits"], 8)

        # Duplicate photo hash must be rejected to prevent credit farming
        with patch("main.classify_image", return_value={
            "category": "Plastic",
            "confidence": 0.91,
            "probabilities": {"Wet": 0.02, "Dry": 0.03, "Plastic": 0.91, "Hazardous": 0.04},
            "review_required": False,
            "source": "local MobileNetV2",
            "inference_ms": 5.2,
            "is_waste": None,
        }):
            dup = self.client.post(
                "/api/reports",
                data={"lat": "19.0176", "lng": "72.8562"},
                files={"image": ("report.jpg", image, "image/jpeg")},
            )
        self.assertEqual(dup.status_code, 409)

        report_id = report["id"]
        detail = self.client.get(f"/api/reports/{report_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.json()["ledger_blocks"]), 1)
        self.assertEqual(self.client.patch(f"/api/reports/{report_id}/status", json={"status": "verified"}).status_code, 200)

        # Collect with after-cleanup photo & circular recovery destination
        after_data = BytesIO()
        Image.new("RGB", (4, 4), (40, 180, 90)).save(after_data, format="JPEG")
        collected = self.client.post(
            f"/api/reports/{report_id}/collect",
            data={"collector": "Ravi Kumar", "recovery_destination": "MRF / Plastic Recycler"},
            files={"image": ("after.jpg", after_data.getvalue(), "image/jpeg")},
        )
        self.assertEqual(collected.status_code, 200, collected.text)
        self.assertEqual(collected.json()["status"], "collected")
        self.assertEqual(collected.json()["recovery_destination"], "MRF / Plastic Recycler")
        self.assertTrue(collected.json()["cleanup_image_url"])

        # Citizen closes the loop by confirming cleanup (+2 credits)
        confirm = self.client.post(f"/api/reports/{report_id}/confirm")
        self.assertEqual(confirm.status_code, 200)
        self.assertTrue(confirm.json()["report"]["citizen_confirmed"])

        self.assertEqual(len(self.client.get(f"/api/reports/{report_id}").json()["ledger_blocks"]), 4)
        self.assertTrue(self.client.get("/api/ledger").json()["valid"])
        qr = self.client.get(f"/api/reports/{report_id}/qr")
        self.assertEqual(qr.status_code, 200)
        self.assertEqual(qr.headers["content-type"], "image/png")
        bin_qr = self.client.get("/api/bins/BIN-W12-01/qr")
        self.assertEqual(bin_qr.status_code, 200)
        self.assertEqual(bin_qr.headers["content-type"], "image/png")

    def test_validates_query_filters_and_route_inputs(self):
        self.assertEqual(self.client.get("/api/reports?status=invalid").status_code, 422)
        self.assertEqual(self.client.post("/api/routes/optimize", json={"report_ids": "SC-1001"}).status_code, 422)
        with patch("main.fetch_osrm_route", return_value=None):
            empty_route = self.client.post("/api/routes/optimize", json={"report_ids": []})
        self.assertEqual(empty_route.status_code, 200)
        self.assertEqual(empty_route.json()["report_ids"], [])

    def test_dashboard_includes_sustainability_and_wards(self):
        dash = self.client.get("/api/dashboard").json()
        self.assertGreater(dash["diverted_kg"], 0)
        self.assertGreater(dash["co2_avoided_kg"], 0)
        self.assertTrue(dash["ward_scores"])
        self.assertTrue(dash["circular_streams"])
        self.assertIn("title", dash["citizen_level"])

    def test_offline_model_demo_endpoint(self):
        image_data = BytesIO()
        Image.new("RGB", (2, 2), "white").save(image_data, format="JPEG")
        result = {
            "category": "Wet",
            "confidence": 0.72,
            "probabilities": {"Wet": 0.72, "Dry": 0.1, "Plastic": 0.12, "Hazardous": 0.06},
            "review_required": False,
            "source": "local MobileNetV2",
            "inference_ms": 12.5,
            "is_waste": None,
        }
        with patch("main.classify_image", return_value=result):
            response = self.client.post(
                "/api/model/predict",
                files={"image": ("demo.jpg", image_data.getvalue(), "image/jpeg")},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["prediction"]["category"], "Wet")
        self.assertFalse(response.json()["model"]["api_key_required"])

    def test_bundled_model_checkpoint_loads_when_cpu_dependencies_are_installed(self):
        info = main.model_info()
        if not info["ready"] and "dependencies are missing" in info.get("error", ""):
            self.skipTest("Install the CPU PyTorch requirements to run real checkpoint inference.")
        self.assertTrue(info["ready"], info.get("error"))
        self.assertFalse(info["api_key_required"])
        self.assertEqual(len(info["classes"]), 4)
        self.assertTrue({"Wet", "Dry", "Plastic"}.issubset(set(info["classes"])))
        self.assertTrue({"Hazardous", "E-waste"} & set(info["classes"]))

        image_data = BytesIO()
        Image.new("RGB", (64, 64), (112, 142, 91)).save(image_data, format="JPEG")
        prediction = main.classify_image(image_data.getvalue())
        self.assertIn(prediction["category"], info["classes"])
        self.assertTrue(prediction["source"].startswith("local MobileNetV2"))
        self.assertAlmostEqual(sum(prediction["probabilities"].values()), 1.0, places=3)

    def test_rejects_bad_image_and_detects_tampering_without_mutation(self):
        bad = self.client.post(
            "/api/reports",
            data={"lat": "19.0176", "lng": "72.8562"},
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
