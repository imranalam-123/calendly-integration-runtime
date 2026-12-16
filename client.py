import os, logging, httpx
logger = logging.getLogger("integration")

class CalendlyClient:
    def __init__(self, token=None, transport=None):
        token = token or os.getenv("SAAS_ACCESS_TOKEN")
        if not token: raise ValueError("Set SAAS_ACCESS_TOKEN")
        self.base_url = 'https://api.calendly.com'
        self.client = httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": "Bearer " + token},
            timeout=20, transport=transport
        )

    def request(self, method, path, **kwargs):
        try:
            response = self.client.request(method, path, **kwargs)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError:
            logger.exception("API request failed")
            raise

    def get_users(self): return self.request('GET', '/users/me')
    def get_usage_data(self): raise NotImplementedError('No usage endpoint found in the API specification')

    def get_all_pages(self, path, params=None, max_pages=100):
        current_params = dict(params or {})
        try:
            requested_count = int(current_params.get('count', 100))
        except (TypeError, ValueError):
            raise ValueError('count must be an integer')
        current_params['count'] = min(max(requested_count, 1), 100)
        if not isinstance(max_pages, int) or max_pages < 1 or max_pages > 100:
            raise ValueError('max_pages must be between 1 and 100')
        seen_tokens = set()
        self.last_pages_fetched = 0
        for _page_number in range(max_pages):
            payload = self.request('GET', path, params=current_params)
            self.last_pages_fetched += 1
            items = payload.get('collection')
            if items is None:
                items = payload.get('data', [])
            if not isinstance(items, list):
                raise ValueError('Expected a collection or data array in API response')
            yield from items
            pagination = payload.get('pagination') or {}
            token = pagination.get('next_page_token') or payload.get('next_page_token')
            if not token:
                next_page = pagination.get('next_page') or payload.get('next_page')
                if next_page:
                    next_url = httpx.URL(next_page)
                    base_url = httpx.URL(self.base_url)
                    if next_url.scheme != 'https' or next_url.host != base_url.host or next_url.port != base_url.port or next_url.path != path:
                        raise ValueError('Rejected unexpected pagination URL')
                    token = next_url.params.get('page_token')
            if not token:
                return
            if token in seen_tokens:
                raise RuntimeError('Pagination returned a repeated page token')
            seen_tokens.add(token)
            current_params['page_token'] = token
        raise RuntimeError(f'Pagination exceeded max_pages={max_pages}')

    def get_scheduled_events(self, user_uri, max_pages=100):
        yield from self.get_all_pages('/scheduled_events', {'user': user_uri, 'count': 100}, max_pages)

    def get_event_types(self, user_uri, max_pages=100):
        yield from self.get_all_pages('/event_types', {'user': user_uri, 'count': 100}, max_pages)

    def close(self): self.client.close()
    def __enter__(self): return self
    def __exit__(self, exc_type, exc, tb): self.close()
