from fastapi.testclient import TestClient
import io
from pathlib import Path
import tempfile
import unittest

import fitz
from PIL import Image

from research_lab.figures import extract_figures, figure_folder
from unittest.mock import patch
import time
import app as module
from database import DBManager


class FigureExtractionTest(unittest.TestCase):
    def test_figure_api_checks_owner_on_jobs_manifests_and_images(self):
        root = Path(__file__).resolve().parents[2] / ".codex-test/backend-tests"
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as directory:
            folder = Path(directory)
            database = DBManager(str(folder / "test.db"))
            with patch.object(module, "db", database), patch.object(module.auth_service, "database", database), patch.object(module, "UPLOAD_FOLDER", folder):
                module.auth_rate_limiter._hits.clear()
                client = TestClient(module.app)
                account = client.post("/api/auth/register", json={"email":"figure-owner@example.test", "password":"research-password-42"}).json()
                other = client.post("/api/auth/register", json={"email":"figure-other@example.test", "password":"research-password-42"}).json()
                owner_headers = {"Authorization": "Bearer " + account["token"]}
                other_headers = {"Authorization": "Bearer " + other["token"]}
                pdf = fitz.open(); page = pdf.new_page()
                image = Image.new("RGB", (200,100), "navy")
                stream = io.BytesIO(); image.save(stream, format="PNG")
                page.insert_image(fitz.Rect(40,60,240,160), stream=stream.getvalue())
                page.insert_text((40,180), "Figure 1: Test region.")
                path = folder / "owned.pdf"; pdf.save(path); pdf.close()
                database.save_document("owned", "owned.pdf", str(path), {"summary":{}}, owner_id=account["user"]["id"])
                endpoint = "/api/v2/lab/documents/owned/figures"
                self.assertEqual(401, client.get(endpoint).status_code)
                self.assertEqual(404, client.post(endpoint, headers=other_headers).status_code)
                submitted = client.post(endpoint, headers=owner_headers)
                self.assertEqual(202, submitted.status_code)
                job_id = submitted.json()["job_id"]
                for _ in range(100):
                    job = module.job_manager.get(job_id, account["user"]["id"])
                    if job["status"] in {"done", "failed"}: break
                    time.sleep(.02)
                self.assertEqual("done", job["status"], job)
                figure_id = job["result"]["figures"][0]["element_id"]
                image_endpoint = endpoint + "/" + figure_id + "/image"
                self.assertEqual(404, client.get(endpoint, headers=other_headers).status_code)
                self.assertEqual(404, client.get(image_endpoint, headers=other_headers).status_code)
                response = client.get(image_endpoint, headers=owner_headers)
                self.assertEqual(200, response.status_code)
                self.assertEqual("private, no-store", response.headers["Cache-Control"])
                response.close()
                assets = figure_folder(folder, account["user"]["id"], "owned")
                self.assertTrue(assets.is_dir())
                self.assertEqual(404, client.delete("/api/documents/owned", headers=other_headers).status_code)
                self.assertTrue(assets.is_dir())
                self.assertEqual(200, client.delete("/api/documents/owned", headers=owner_headers).status_code)
                self.assertFalse(assets.exists())
                self.assertEqual(404, client.get(image_endpoint, headers=owner_headers).status_code)
            import gc
            gc.collect()

    def test_actual_pdf_crop_caption_checksum_and_rotated_page(self):
        root = Path(__file__).resolve().parents[2] / ".codex-test/backend-tests"
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as folder:
            folder = Path(folder)
            image = Image.new("RGB", (200, 100), "navy")
            stream = io.BytesIO(); image.save(stream, format="PNG")
            pdf = fitz.open()
            for rotation in (0, 90):
                page = pdf.new_page()
                page.insert_image(fitz.Rect(40, 60, 240, 160), stream=stream.getvalue())
                page.insert_text((40, 180), "Figure 1: Synthetic blue test region.")
                page.set_rotation(rotation)
            pdf.save(folder / "source.pdf"); pdf.close()
            output = figure_folder(folder, "alice", "document")
            result = extract_figures(folder / "source.pdf", output)
            self.assertEqual(2, len(result["figures"]))
            self.assertEqual([1, 2], [figure["page"] for figure in result["figures"]])
            for figure in result["figures"]:
                self.assertIn("Synthetic blue", figure["caption"])
                self.assertTrue((output / (figure["element_id"] + ".png")).is_file())
                self.assertLessEqual(figure["width"] * figure["height"], 2000000)
            self.assertEqual(result, extract_figures(folder / "source.pdf", output))
            self.assertNotEqual(output, figure_folder(folder, "bob", "document"))
