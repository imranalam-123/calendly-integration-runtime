import hmac
import os
import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from client import CalendlyClient

app = FastAPI(title="calendly integration runtime")

@app.on_event("startup")
def run_optional_live_verification():
    # One-time, opt-in diagnostic. It emits only aggregate status/counts,
    # never credentials, the Calendly user URI, or event records.
    if os.getenv("RUN_LIVE_VERIFY_ON_STARTUP", "").lower() != "true":
        return
    try:
        from live_verify import main as run_live_verify
        exit_code = run_live_verify()
        print(f"LIVE_VERIFY_EXIT={exit_code}")
    except Exception as exc:
        print(f"LIVE_VERIFY_FATAL error_type={type(exc).__name__}")
API_ENDPOINTS = [
  {
    "method": "GET",
    "path": "/users/me",
    "summary": "Get current user"
  },
  {
    "method": "GET",
    "path": "/scheduled_events",
    "summary": "List scheduled events"
  },
  {
    "method": "GET",
    "path": "/event_types",
    "summary": "List event types"
  }
]
ALLOWED_PATHS = {item["path"] for item in API_ENDPOINTS}
# The old INTEGRATION_API_KEY was exposed in a screenshot. Do not accept it.
# Render generates a fresh value for INTEGRATION_API_KEY_V2 during Blueprint sync.
EXPECTED_KEY = os.getenv("INTEGRATION_API_KEY_V2")

def require_key(value):
    if not EXPECTED_KEY or not value or not hmac.compare_digest(value, EXPECTED_KEY):
        raise HTTPException(status_code=401, detail="Invalid integration key")

def api_error(exc):
    status = exc.response.status_code
    if status == 401:
        return "Calendly rejected the access token (invalid, expired, or revoked)."
    if status == 403:
        return "Calendly denied access. Check the required read scope and account permissions."
    if status == 429:
        return "Calendly rate limit reached. Retry later with backoff."
    return f"Calendly returned HTTP {status}."

def current_user_uri(connector):
    profile = connector.request("GET", "/users/me")
    uri = (profile.get("resource") or {}).get("uri")
    if not uri:
        raise HTTPException(status_code=502, detail="Calendly user profile did not include resource.uri.")
    return uri

@app.get("/health")
def health():
    return {"status": "ok", "integration": "calendly"}

@app.get("/integration/endpoints")
def list_endpoints(x_integration_key: str = Header(default="")):
    require_key(x_integration_key)
    return {"endpoints": API_ENDPOINTS}

@app.get("/integration/self-test")
def live_self_test(x_integration_key: str = Header(default="")):
    require_key(x_integration_key)
    if not os.getenv("SAAS_ACCESS_TOKEN"):
        return {
            "passed": False,
            "mode": "Live Calendly API smoke test using read-only GET requests",
            "checks": [{
                "name": "Calendly access token",
                "passed": False,
                "details": "Set SAAS_ACCESS_TOKEN in the deployment environment, then retry this self-test.",
                "required_scope": "users:read, scheduled_events:read, event_types:read",
            }],
        }
    connector = CalendlyClient()
    checks = []
    user_uri = None
    try:
        try:
            user_uri = current_user_uri(connector)
            checks.append({
                "name": "Calendly authentication and current user",
                "passed": True,
                "details": "GET /users/me succeeded and returned a user URI.",
                "required_scope": "users:read",
            })
        except httpx.HTTPStatusError as exc:
            checks.append({
                "name": "Calendly authentication and current user",
                "passed": False,
                "details": api_error(exc),
                "required_scope": "users:read",
            })
        except httpx.RequestError:
            checks.append({
                "name": "Calendly authentication and current user",
                "passed": False,
                "details": "Could not reach api.calendly.com. Check service networking and retry.",
                "required_scope": "users:read",
            })
        except HTTPException as exc:
            checks.append({
                "name": "Calendly authentication and current user",
                "passed": False,
                "details": str(exc.detail),
                "required_scope": "users:read",
            })

        if user_uri:
            for path, scope in [
                ("/scheduled_events", "scheduled_events:read"),
                ("/event_types", "event_types:read"),
            ]:
                if path not in ALLOWED_PATHS:
                    continue
                try:
                    payload = connector.request("GET", path, params={"user": user_uri, "count": 1})
                    collection = payload.get("collection")
                    pagination = payload.get("pagination")
                    valid_shape = isinstance(collection, list) and isinstance(pagination, dict)
                    checks.append({
                        "name": path,
                        "passed": valid_shape,
                        "details": (
                            f"Live response returned {len(collection)} collection item(s) with pagination metadata."
                            if valid_shape else
                            "Live response did not contain the expected collection and pagination objects."
                        ),
                        "required_scope": scope,
                    })
                except httpx.HTTPStatusError as exc:
                    checks.append({
                        "name": path,
                        "passed": False,
                        "details": api_error(exc),
                        "required_scope": scope,
                    })
                except httpx.RequestError:
                    checks.append({
                        "name": path,
                        "passed": False,
                        "details": "Could not reach api.calendly.com. Check service networking and retry.",
                        "required_scope": scope,
                    })
        return {
            "passed": bool(checks) and all(item["passed"] for item in checks),
            "mode": "Live Calendly API smoke test using read-only GET requests",
            "checks": checks,
        }
    finally:
        connector.close()

@app.get("/integration/proxy/{api_path:path}")
def proxy_get(api_path: str, request: Request, x_integration_key: str = Header(default="")):
    require_key(x_integration_key)
    if any(part in {"", ".", ".."} for part in api_path.split("/")):
        raise HTTPException(status_code=400, detail="Invalid API path")
    requested = "/" + api_path
    if requested not in ALLOWED_PATHS:
        raise HTTPException(status_code=403, detail="Endpoint is not in the approved OpenAPI GET list")
    connector = CalendlyClient()
    try:
        params = dict(request.query_params)
        if requested in {"/scheduled_events", "/event_types"}:
            authenticated_user = current_user_uri(connector)
            supplied_user = params.get("user")
            if supplied_user and supplied_user != authenticated_user:
                raise HTTPException(status_code=403, detail="Only the authenticated Calendly user's data is available.")
            params["user"] = authenticated_user
            try:
                count = int(params.get("count", "100"))
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="count must be an integer")
            params["count"] = str(min(max(count, 1), 100))
        return connector.request("GET", requested, params=params)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail=api_error(exc))
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Could not reach api.calendly.com. Check service networking and retry.")
    finally:
        connector.close()

@app.get("/integration/collections/{collection_name}")
def list_all_collection(
    collection_name: str,
    request: Request,
    max_pages: int = 100,
    summary_only: bool = False,
    x_integration_key: str = Header(default=""),
):
    require_key(x_integration_key)
    route_map = {
        "scheduled_events": "/scheduled_events",
        "event_types": "/event_types",
    }
    if collection_name not in route_map:
        raise HTTPException(status_code=404, detail="Unknown collection")
    if not 1 <= max_pages <= 100:
        raise HTTPException(status_code=400, detail="max_pages must be between 1 and 100")
    connector = CalendlyClient()
    try:
        user_uri = current_user_uri(connector)
        params = dict(request.query_params)
        params.pop("max_pages", None)
        params.pop("summary_only", None)
        supplied_user = params.get("user")
        if supplied_user and supplied_user != user_uri:
            raise HTTPException(status_code=403, detail="Only the authenticated Calendly user's data is available.")
        params["user"] = user_uri
        records = list(connector.get_all_pages(route_map[collection_name], params=params, max_pages=max_pages))
        if summary_only:
            return {
                "count": len(records),
                "pages_fetched": connector.last_pages_fetched,
                "pages_limit": max_pages,
            }
        return {"collection": records, "count": len(records), "pages_limit": max_pages}
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail=api_error(exc))
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Could not reach api.calendly.com. Check service networking and retry.")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        connector.close()
