import unittest
import httpx
from client import CalendlyClient

USER = "https://api.calendly.com/users/sandbox"

class CalendlyPaginationTests(unittest.TestCase):
    def test_two_pages_follow_nested_token_and_preserve_filters(self):
        seen = []
        def handler(request):
            params = request.url.params
            seen.append(dict(params))
            if params.get("user") != USER or params.get("count") != "100":
                return httpx.Response(400, json={"error": "required filters missing"})
            if params.get("page_token") is None:
                return httpx.Response(200, json={
                    "collection": [{"uri": "record-1"}],
                    "pagination": {"next_page_token": "cursor-2", "next_page": "https://api.calendly.com/scheduled_events?count=100&page_token=cursor-2"},
                })
            return httpx.Response(200, json={
                "collection": [{"uri": "record-2"}],
                "pagination": {"next_page_token": None, "next_page": None},
            })
        client = CalendlyClient(token="test-token", transport=httpx.MockTransport(handler))
        try:
            records = list(client.get_all_pages("/scheduled_events", {"user": USER, "count": 100}))
        finally:
            close = getattr(client, "close", None)
            if close:
                close()
        self.assertEqual([item["uri"] for item in records], ["record-1", "record-2"])
        self.assertEqual(seen[1].get("page_token"), "cursor-2")
        self.assertEqual(client.last_pages_fetched, 2)

    def test_max_pages_must_be_between_1_and_100(self):
        client = CalendlyClient(token="test-token", transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"collection": [], "pagination": {}})
        ))
        try:
            with self.assertRaises(ValueError):
                list(client.get_all_pages("/scheduled_events", {"user": USER}, max_pages=0))
            with self.assertRaises(ValueError):
                list(client.get_all_pages("/scheduled_events", {"user": USER}, max_pages=101))
        finally:
            client.close()

    def test_count_is_clamped_to_100(self):
        seen = []
        def handler(request):
            seen.append(request.url.params.get("count"))
            return httpx.Response(200, json={"collection": [], "pagination": {"next_page_token": None}})
        client = CalendlyClient(token="test-token", transport=httpx.MockTransport(handler))
        try:
            list(client.get_all_pages("/scheduled_events", {"user": USER, "count": 500}))
        finally:
            close = getattr(client, "close", None)
            if close:
                close()
        self.assertEqual(seen, ["100"])

    def test_untrusted_next_page_url_is_rejected(self):
        def handler(request):
            return httpx.Response(200, json={
                "collection": [],
                "pagination": {"next_page_token": None, "next_page": "https://evil.example/scheduled_events?page_token=bad"},
            })
        client = CalendlyClient(token="test-token", transport=httpx.MockTransport(handler))
        try:
            with self.assertRaises(ValueError):
                list(client.get_all_pages("/scheduled_events", {"user": USER}))
        finally:
            close = getattr(client, "close", None)
            if close:
                close()

    def test_repeated_page_token_is_rejected(self):
        def handler(request):
            return httpx.Response(200, json={
                "collection": [],
                "pagination": {"next_page_token": "same-token"},
            })
        client = CalendlyClient(token="test-token", transport=httpx.MockTransport(handler))
        try:
            with self.assertRaises(RuntimeError):
                list(client.get_all_pages("/scheduled_events", {"user": USER}, max_pages=3))
        finally:
            close = getattr(client, "close", None)
            if close:
                close()

if __name__ == "__main__":
    unittest.main()
