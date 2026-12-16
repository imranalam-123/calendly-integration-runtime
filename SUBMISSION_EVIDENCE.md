# Submission Evidence — Calendly Integration Runtime

**Evidence date:** 16 December 2026

## 1. Repository and deployment

- GitHub: https://github.com/imranalam-123/calendly-integration-runtime
- Render service: `generated-calendly-integration-xwyr`
- Service URL: https://generated-calendly-integration-xwyr.onrender.com
- Health endpoint: https://generated-calendly-integration-xwyr.onrender.com/health
- Render service ID: `srv-dcgom449v7es73a7nrbg`
- Render deployment ID at final check: `dep-dch4vg49v7es73em35fg`
- Render deployment status: `live`
- Runtime: Docker / FastAPI / Python

## 2. Implemented functionality

- Bearer-token client for Calendly API.
- Approved read-only endpoints: `GET /users/me`, `GET /scheduled_events`, and `GET /event_types`.
- Current-user URI is obtained from `/users/me`; event and event-type collection requests are scoped to that authenticated user.
- Page size is clamped to 1–100; page traversal is capped at 100 pages by default.
- Pagination follows `pagination.next_page_token`, preserves existing query filters, rejects repeated tokens, and validates fallback next-page URLs.
- Protected summary-only collection mode reports aggregate count and pages fetched without returning appointment records.
- The runtime does not expose Calendly write methods.

## 3. Credential rotation

- A wrapper key was exposed in a Swagger/curl screenshot during setup.
- The Render Blueprint now declares `INTEGRATION_API_KEY_V2` with `generateValue: true` so Render creates a fresh secret.
- The deployed application reads `INTEGRATION_API_KEY_V2` only. It does not read or accept the legacy `INTEGRATION_API_KEY` environment variable.
- The legacy variable name may still appear in the Render environment list, but it is not used by the current application code. It can be deleted from the Render dashboard as housekeeping after confirming no older service version is in use.
- `SAAS_ACCESS_TOKEN` remains stored only in Render and is not included in this repository.
- Automated route tests prove the legacy key is rejected when the new key is configured in the application test fixture. The protected live endpoint has not yet been re-run using the actual V2 secret because Render does not expose secret values to this workflow.

## 4. Live Calendly smoke-test evidence

A user-provided screenshot from 16 December 2026 showed an HTTP 200 response from `GET /integration/self-test` with `passed: true` for these three live checks:

| Check | Live result |
|---|---|
| `GET /users/me` (`users:read`) | Passed |
| `GET /scheduled_events` (`scheduled_events:read`) | Passed; sample returned 0 records |
| `GET /event_types` (`event_types:read`) | Passed; sample returned 1 record |

This screenshot predates the V2 wrapper-key migration. It confirms Calendly token authorization and response shapes at that time, but it is not evidence of a post-rotation protected request.

## 5. Post-rotation live verification

A one-time diagnostic ran inside the Render service on 16 December 2026 using its own environment variables. No secret values or event records were written to logs. The diagnostic reported:

- V2 wrapper key present: yes.
- Legacy key used by application: no.
- Calendly token present: yes.
- `GET /users/me`: passed.
- `GET /scheduled_events`: passed; 0 records, 1 page fetched.
- `GET /event_types`: passed; 1 record, 1 page fetched.
- Overall diagnostic: passed (exit code 0).

This demonstrates post-rotation Calendly authentication and live collection retrieval. Both live collections contained only one page, so live multi-page traversal was not observable from this account's data. Two-page pagination behavior is covered by the offline mocked test.

## 6. Automated regression evidence

- GitHub Actions workflow: `Calendly Runtime Tests`
- Latest workflow run: https://github.com/imranalam-123/calendly-integration-runtime/actions/runs/49756570330
- Run result: `success`
- Job: `unit-tests` — completed successfully.
- Steps completed: dependency installation, regression tests, and Python compilation.
- Test suite currently contains 9 tests: 5 pagination/client tests and 4 protected application-route tests.
- Coverage includes two-page token traversal, preserved query filters, page-size cap, page-limit validation, repeated-token rejection, untrusted next-page URL rejection, legacy-key rejection, summary-only response shape, full collection response shape, and unknown-collection rejection.

## 7. Verification still required

1. The one-time in-service verification has passed after key rotation. The summary-only live collection route remains available for future checks.
2. The live account returned one page for each collection; live multi-page traversal could not be demonstrated because neither collection had multiple pages of data. The mocked two-page test verifies token-based pagination.

## 8. Secret-handling reminder

Do not put `SAAS_ACCESS_TOKEN`, `INTEGRATION_API_KEY_V2`, or any authorization header in source control, screenshots, reports, or shared messages. If either secret is exposed, revoke or rotate it in the relevant provider dashboard.