import os
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.operational_metrics import OperationalMetrics


class MetricsTest(unittest.TestCase):
    def test_scrape_is_private_and_aggregated(self):
        app = FastAPI()
        app.add_middleware(OperationalMetrics, gauges=lambda: {'workers': 1})
        with patch.dict(os.environ, METRICS_TOKEN='x' * 32), TestClient(app) as client:
            self.assertEqual(client.get('/internal/metrics').status_code, 404)
            client.get('/private-example')
            response = client.get('/internal/metrics', headers={'Authorization': 'Bearer ' + 'x' * 32})
            self.assertEqual(response.status_code, 200)
            self.assertIn('api_duration_seconds_count 1', response.text)
            self.assertIn('workers 1', response.text)
            self.assertNotIn('private-example', response.text)
