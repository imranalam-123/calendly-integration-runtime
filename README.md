# Calendly Integration Runtime

Docker-ready FastAPI wrapper around the generated Python API client.

## Included
- client.py: generated API client with bounded collection pagination.
- app.py: authenticated GET-only proxy and a read-only live self-test for Calendly.
- manifest.json: approved GET endpoint list and pagination contract.
- Dockerfile, requirements.txt, and render.yaml.
- .env.example: secret names only; no credentials are included.

## Deploy to Render
1. Extract this ZIP into a new GitHub repository and push it to the main branch.
2. In Render, choose New -> Blueprint and connect that repository (or create a Docker Web Service).
3. Set SAAS_ACCESS_TOKEN to a scoped Calendly Personal Access Token or OAuth access token.
4. Set INTEGRATION_API_KEY to a strong random secret. Never commit either value.
5. After deploy, check /health.
6. Call /integration/self-test with header X-Integration-Key: your-key. This makes read-only GET calls and returns sanitized pass/fail checks, not profile or event records.
7. Call /integration/endpoints with the same header to list approved endpoints.
8. Call /integration/proxy/scheduled_events or /integration/proxy/event_types with the same header to access only the authenticated user's records.
9. Retrieve all pages (bounded by max_pages 1–100) with /integration/collections/scheduled_events or /integration/collections/event_types.

## Calendly read scopes
- users:read for GET /users/me.
- scheduled_events:read for GET /scheduled_events.
- event_types:read for GET /event_types.

A 401 indicates the token may be invalid, expired, or revoked. A 403 usually indicates a missing scope or insufficient account permission. Reauthorize with the necessary read scopes if required.

## Calendly pagination
Calendly returns records in the collection array. The pagination object contains next_page, next_page_token, and related fields. The generated client reads pagination.next_page_token and sends it as page_token, preserves existing filters, requests up to 100 records with count, detects repeated tokens, and caps traversal at 100 pages. If it falls back to pagination.next_page, it verifies HTTPS, host, port, and endpoint path before extracting the token. The ZIP includes offline pagination tests; run them with python -m unittest discover -s tests -v.

## Security and limitations
The live self-test makes only read-only GET requests and returns counts/status, not personal data. The deployed connector imports and executes client.py, so inspect generated source before deployment. The API key protects the wrapper; keep it private. Use a least-privilege token and rotate secrets. Add OAuth lifecycle management, rate limiting, audit logs, and monitoring before production use. The prototype OpenAPI URL fetcher is not hardened against SSRF; only use trusted public specification URLs.
