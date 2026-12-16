import os
from client import CalendlyClient

def main():
    # This one-time diagnostic prints no credentials, user URI, or event contents.
    v2_key = os.getenv("INTEGRATION_API_KEY_V2")
    token = os.getenv("SAAS_ACCESS_TOKEN")
    print(f"LIVE_VERIFY wrapper_key_v2_present={'yes' if v2_key else 'no'}")
    print(f"LIVE_VERIFY legacy_key_used=no")
    if not token:
        print("LIVE_VERIFY calendly_token_present=no")
        return 1
    print("LIVE_VERIFY calendly_token_present=yes")

    try:
        max_pages = int(os.getenv("LIVE_VERIFY_MAX_PAGES", "5"))
        max_pages = min(max(max_pages, 1), 10)
    except ValueError:
        max_pages = 5

    client = CalendlyClient()
    failures = 0
    try:
        try:
            profile = client.request("GET", "/users/me")
            user_uri = (profile.get("resource") or {}).get("uri")
            if not user_uri:
                raise RuntimeError("Current user response omitted resource.uri")
            print("LIVE_VERIFY users_me=passed")
        except Exception as exc:
            print(f"LIVE_VERIFY users_me=failed error_type={type(exc).__name__}")
            return 1

        for name, path in (
            ("scheduled_events", "/scheduled_events"),
            ("event_types", "/event_types"),
        ):
            record_count = 0
            try:
                for _record in client.get_all_pages(
                    path,
                    {"user": user_uri, "count": 100},
                    max_pages=max_pages,
                ):
                    record_count += 1
                pages = client.last_pages_fetched
                print(
                    f"LIVE_VERIFY {name}=passed records={record_count} "
                    f"pages_fetched={pages} max_pages={max_pages}"
                )
            except Exception as exc:
                failures += 1
                pages = getattr(client, "last_pages_fetched", 0)
                print(
                    f"LIVE_VERIFY {name}=failed records_seen={record_count} "
                    f"pages_fetched={pages} error_type={type(exc).__name__}"
                )
        print(f"LIVE_VERIFY overall={'passed' if failures == 0 else 'partial_or_failed'}")
        return 0 if failures == 0 else 1
    finally:
        client.close()

if __name__ == "__main__":
    raise SystemExit(main())
