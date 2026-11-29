import concurrent.futures
import threading
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as module


class ASGITransportTest(unittest.TestCase):
    def test_openapi_describes_opaque_bearer_auth_and_public_health(self):
        with TestClient(module.app) as client:
            schema = client.get("/openapi.json").json()
        self.assertEqual("bearer", schema["components"]["securitySchemes"]["SessionBearer"]["scheme"])
        self.assertEqual([], schema["paths"]["/health"]["get"]["security"])
        self.assertEqual([{"SessionBearer": []}], schema["paths"]["/api/documents"]["get"]["security"])

    def test_public_preflight_and_request_without_origin(self):
        with TestClient(module.app) as client:
            result = client.options("/api/documents", headers={
                "Origin": module.RuntimeConfig.CORS_ORIGINS[0],
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization",
            })
            self.assertEqual(200, result.status_code)
            self.assertEqual(module.RuntimeConfig.CORS_ORIGINS[0], result.headers["Access-Control-Allow-Origin"])
            self.assertEqual(404, client.options("/missing").status_code)

    def test_multipart_payload_is_bounded(self):
        with TestClient(module.app) as client, patch.object(module, "enforce_user_auth", return_value=None):
            with patch.object(module.RuntimeConfig, "MAX_CONTENT_LENGTH", 100):
                response = client.post("/api/upload/pdf", files={"file": ("test.pdf", b"x" * 150)})
            self.assertEqual(413, response.status_code)
            self.assertIn("X-Request-ID", response.headers)

    def test_request_backpressure_and_lifespan_shutdown(self):
        entered = threading.Event()
        release = threading.Event()

        def long_auth():
            entered.set()
            if not release.wait(timeout=5):
                raise TimeoutError("Test request was not released")

        with patch.object(module, "request_capacity", module.CapacityLimiter(1)):
            with TestClient(module.app) as client:
                manager = module.job_manager
                with concurrent.futures.ThreadPoolExecutor(1) as pool:
                    with patch.object(module, "enforce_user_auth", side_effect=long_auth):
                        pending = pool.submit(client.get, "/health", headers={"X-Request-ID": "first"})
                        try:
                            self.assertTrue(entered.wait(timeout=5))
                            rejected = client.get("/health", headers={"X-Request-ID": "second"})
                            self.assertEqual(503, rejected.status_code)
                            self.assertEqual("second", rejected.headers["X-Request-ID"])
                        finally:
                            release.set()
                        self.assertEqual("first", pending.result(timeout=5).headers["X-Request-ID"])
            with self.assertRaises(RuntimeError):
                manager.executor.submit(lambda: None)
