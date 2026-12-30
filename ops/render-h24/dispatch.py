"""One bounded Render tick. No provider data, private repo access or POST retry."""
import http.client
import json
import os
import sys
from datetime import datetime, timedelta, timezone

WORKFLOW = "/repos/scrubsleft/multipla-paper-engine/actions/workflows/snapshot-live-light.yml"
WORKFLOW_ID = 467137511


class Stop(Exception):
    pass


def request(path, token, payload=None):
    headers = {
        "User-Agent": "multipla-h24-timer",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    if payload is not None:
        headers["Content-Type"] = "application/json"
    client = http.client.HTTPSConnection("api.github.com", timeout=10)
    try:
        # Never follow redirects, forward a response body to logs or repeat a POST.
        client.request("GET" if payload is None else "POST", path,
                       body=None if payload is None else json.dumps(payload), headers=headers)
        response = client.getresponse()
        if response.status != 200:
            raise Stop(f"HTTP_{response.status}")
        return json.loads(response.read(65536))
    finally:
        client.close()


def tick(now, mode, token):
    if mode not in ("check", "verify", "capture"):
        raise Stop("BAD_MODE")
    if mode != "check" and not token:
        raise Stop("TOKEN_REQUIRED")
    if token:
        if not token.startswith("github_pat_") or token.strip() != token:
            raise Stop("FINE_GRAINED_PAT_REQUIRED")
        if request("/user", token).get("login") != "scrubsleft":
            raise Stop("WRONG_OWNER")
    if mode == "check":
        info = request(WORKFLOW, token)
        if (info.get("id"), info.get("path"), info.get("state")) != (
                WORKFLOW_ID, ".github/workflows/snapshot-live-light.yml", "active"):
            raise Stop("WORKFLOW_UNAVAILABLE")
        return "CHECK_OWNER_OK NO_DISPATCH" if token else "CHECK_PUBLIC_OK TOKEN_PENDING NO_DISPATCH"

    if mode == "verify":
        # Explicit offline GitHub verification. No timestamp, capture or finalizer.
        inputs = {"stage": "verify", "confirm": "PAPER_ONLY"}
        stamp = "OFFLINE"
    else:
        # Allow two minutes of Render startup jitter, never replay a missed tick.
        slot = (now - timedelta(minutes=(now.minute - 3) % 10)).replace(second=0, microsecond=0)
        if (now - slot).total_seconds() >= 120 or now.date() != slot.date():
            raise Stop("OUTSIDE_START_WINDOW")
        stamp = slot.strftime("%Y-%m-%dT%H:%MZ")
        inputs = {"stage": "capture", "confirm": "PAPER_ONLY", "expected_slot_utc": stamp}
    payload = {"ref": "main", "inputs": inputs}
    print(f"H24 DISPATCH_REQUEST slot={stamp}", flush=True)
    result = request(WORKFLOW + "/dispatches", token, payload)
    run_id = result.get("workflow_run_id")
    if type(run_id) is not int or run_id < 1:
        raise Stop("UNCONFIRMED_RUN")
    return f"DISPATCH_ACCEPTED slot={stamp} run={run_id}"


if __name__ == "__main__":
    try:
        print("H24", tick(datetime.now(timezone.utc), os.getenv("H24_MODE", "check"),
                          os.getenv("H24_DISPATCH_TOKEN", "")))
    except Stop as exc:
        sys.exit(f"H24 STOP {exc}")
    except Exception:
        sys.exit("H24 UNCONFIRMED CHECK_GITHUB_BEFORE_RETRY")
