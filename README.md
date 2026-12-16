# Calendly Integration Runtime

Docker-ready FastAPI wrapper around a generated Python Calendly API client.

## What is included

- `client.py`: authenticated Calendly HTTP client and bounded collection pagination.
- `app.py`: authenticated GET-only proxy, live read-only smoke test, and full-collection endpoint.
- `manifest.json`: approved GET endpoints, pagination contract, and required scopes.
- `Dockerfile`, `requirements.txt`, and `render.yaml`: Render deployment configuration.
- `tests/`: offline pagination and route/authentication regression tests.
- `.env.example`: environment variable names only; never store credentials in source control.

## Deployment

Repository: https://github.com/imranalam-123/calendly-integration-runtime

Render service: https://generated-calendly-integration-xwyr.onrender.com

Health check: `GET /health`

Render uses a Blueprint-generated `INTEGRATION_API_KEY_V2` secret. The application reads only `INTEGRATION_API_KEY_V2`; it deliberately ignores the legacy `INTEGRATION_API_KEY` that was exposed in a Swagger screenshot. Keep the V2 secret private and never include it in screenshots, issue reports, or source control.

The Calendly access token is supplied as `SAAS_ACCESS_TOKEN` in the Render environment. It must have only the read scopes needed by this integration:
- `users:read` for `GET /users/me`
- `scheduled_events:read` for `GET /scheduled_events`
- `event_types:read` for `GET /event_types`

## Protected API endpoints

Every route below, except `/health` and FastAPI's public `/docs`, requires the `X-Integration-Key` header containing the current V2 key.

- `GET /integration/endpoints`: list the approved GET endpoints.
- `GET /integration/self-test`: read-only smoke checks for current-user authentication, scheduled events, and event types. It returns check status and response-shape/count summaries, not event records.
- `GET /integration/proxy/scheduled_events`: retrieve the first Calendly scheduled-events page for the authenticated Calendly user.
- `GET /integration/proxy/event_types`: retrieve the first event-types page for the authenticated user.
- `GET /integration/collections/scheduled_events?max_pages=100`: collect scheduled-event records across pages, bounded to 1–100 pages.
- `GET /integration/collections/event_types?max_pages=100`: collect event types across pages, bounded to 1–100 pages.
- Add `summary_only=true` to either collection endpoint to return only `count`, `pages_fetched`, and `pages_limit`, without returning event records. This is the preferred setting for safe pagination verification.

The collection endpoint returns Calendly records when `summary_only=false` (the default). Treat those responses as personal data and do not share them publicly.

## Live verification evidence

On 16 December 2026, the deployed `/integration/self-test` returned HTTP 200 with `passed: true` for all three checks:
- `GET /users/me` authenticated successfully with `users:read`.
- `GET /scheduled_events` returned a valid collection and pagination object; the sample request returned 0 records.
- `GET /event_types` returned a valid collection and pagination object; the sample request returned 1 record.

This smoke test requested one record from each collection to check authorization and response shape. It did **not** demonstrate multi-page live scheduled-event retrieval. Use the protected collection endpoint with `summary_only=true` to measure live page traversal without disclosing event details.

The Render service health route returned `{"status":"ok","integration":"calendly"}`, and Render reported the deployment as live.

## Pagination behavior

Calendly collection responses use a `collection` array and a `pagination` object. The client:
- reads `pagination.next_page_token` and sends it as `page_token`;
- preserves existing query filters, including the authenticated `user` URI;
- clamps `count` to 1–100;
- rejects repeated page tokens and stops after the configured maximum (up to 100 pages);
- validates a fallback `pagination.next_page` URL against HTTPS, the Calendly API host/port, and the requested endpoint path.

## Run tests locally

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m py_compile client.py app.py
```

Tests use mocked HTTP responses; they do not require Calendly credentials or make external Calendly API calls. The current regression suite contains 9 tests across pagination and protected application routes. GitHub Actions run #1 completed successfully on 16 December 2026, including the regression-test and compile steps.

## Security notes and limitations

- Use a least-privilege Calendly token and revoke any token or wrapper key exposed in screenshots.
- Never commit `SAAS_ACCESS_TOKEN`, `INTEGRATION_API_KEY_V2`, or any other secret.
- The app only exposes the approved GET endpoints; it does not perform writes to Calendly.
- Add rate limiting, audit logging, monitoring, and an OAuth token lifecycle before treating this prototype as a production multi-user integration.
- The upstream OpenAPI URL fetcher in the builder is a prototype and is not hardened against SSRF. Only analyze trusted public API specification URLs.