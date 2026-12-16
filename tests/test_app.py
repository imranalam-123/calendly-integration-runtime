import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import app as app_module


class FakeCalendlyClient:
    def __init__(self, *args, **kwargs):
        self.last_pages_fetched = 0

    def request(self, method, path, **kwargs):
        if path == "/users/me":
            return {"resource": {"uri": "https://api.calendly.com/users/test-user"}}
        raise AssertionError(f"Unexpected request: {method} {path}")

    def get_all_pages(self, path, params=None, max_pages=100):
        if path != "/scheduled_events":
            raise AssertionError(f"Unexpected collection path: {path}")
        self.last_pages_fetched = 2
        yield {"uri": "event-1"}
        yield {"uri": "event-2"}

    def close(self):
        pass


class RuntimeRouteTests(unittest.TestCase):
    def setUp(self):
        self.key_patch = patch.object(app_module, "EXPECTED_KEY", "new-v2-test-key")
        self.key_patch.start()
        self.client_patch = patch.object(app_module, "CalendlyClient", FakeCalendlyClient)
        self.client_patch.start()
        self.client = TestClient(app_module.app)

    def tearDown(self):
        self.client.close()
        self.client_patch.stop()
        self.key_patch.stop()

    def test_legacy_key_is_rejected(self):
        response = self.client.get(
            "/integration/self-test",
            headers={"X-Integration-Key": "old-exposed-key"},
        )
        self.assertEqual(response.status_code, 401)

    def test_summary_only_collection_returns_count_and_pages_not_records(self):
        response = self.client.get(
            "/integration/collections/scheduled_events",
            params={"summary_only": "true", "max_pages": 5},
            headers={"X-Integration-Key": "new-v2-test-key"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "count": 2,
            "pages_fetched": 2,
            "pages_limit": 5,
        })
        self.assertNotIn("collection", response.json())

    def test_full_collection_route_returns_records(self):
        response = self.client.get(
            "/integration/collections/scheduled_events",
            headers={"X-Integration-Key": "new-v2-test-key"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 2)
        self.assertEqual(len(response.json()["collection"]), 2)

    def test_unknown_collection_is_rejected(self):
        response = self.client.get(
            "/integration/collections/contacts",
            headers={"X-Integration-Key": "new-v2-test-key"},
        )
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
