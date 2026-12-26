"""Call every service and facilitator unpaid, look up SDKs on GitHub, write data/health.json.

Usage: python scripts/health.py [--no-write] [--report PATH] [--now YYYY-MM-DD]
Exit codes: 0 nothing to report, 1 something to report, 3 rate limited (nothing written).
Set GITHUB_TOKEN for the SDK and tool entries.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from common import ROOT, Json, github_repo, load_entries, load_health, load_toml
from probe import USER_AGENT, Send, check_facilitator, check_service, http_send

WORKERS = 16
STALE_AFTER = timedelta(days=365)
API = "https://api.github.com/repos"
BAD = ("no-402", "malformed", "mismatch", "broken")
Fetch = Callable[[str], tuple[int, str]]


class RateLimitedError(Exception):
    """GitHub refused more requests; no verdict can be given."""


def github_fetch(url: str) -> tuple[int, str]:
    """HTTP status and body; status 0 for a timeout or connection error."""
    headers = {"User-Agent": USER_AGENT}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, headers=headers), timeout=20
        ) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        limited = exc.headers.get("X-RateLimit-Remaining") == "0" or exc.headers.get("Retry-After")
        if exc.code == 429 or (exc.code == 403 and limited):
            raise RateLimitedError(url) from exc
        return exc.code, ""
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return 0, ""


def check_code(entry: Json, fetch: Fetch, today: date) -> Json:
    """ok, stale, broken or unknown for an SDK or tool on GitHub."""
    status, body = fetch(f"{API}/{github_repo(entry['url'])}")
    if status in (404, 410, 451):
        return {"state": "broken", "note": "repository not found"}
    if status != 200:
        return {"state": "unknown", "note": f"no answer from GitHub (HTTP {status or 'timeout'})"}
    data = json.loads(body)
    license_id = (data.get("license") or {}).get("spdx_id")
    result: Json = {"license": license_id, "pushed_at": data["pushed_at"]}
    if data.get("archived"):
        return {**result, "state": "broken", "note": "the repository is archived"}
    if license_id is None:
        return {**result, "state": "broken", "note": "GitHub finds no license"}
    pushed = datetime.fromisoformat(str(data["pushed_at"]).replace("Z", "+00:00")).date()
    if today - pushed > STALE_AFTER:
        return {**result, "state": "stale", "note": f"no push since {pushed}"}
    return {**result, "state": "ok"}


def with_history(result: Json, previous: Json) -> Json:
    """Count bad weeks in a row; a week without a verdict keeps the count."""
    runs = int(previous.get("bad_runs", 0))
    if result["state"] in BAD:
        return {**result, "bad_runs": runs + 1}
    return {**result, "bad_runs": runs} if result["state"] == "unknown" and runs else result


def check_all(
    entries: list[Json], send: Send, fetch: Fetch, today: date, old: Json, root: Path = ROOT
) -> Json:
    spec, assets = load_toml("spec.toml", root), load_toml("assets.toml", root)["asset"]

    def run(entry: Json) -> Json:
        if entry["kind"] == "service":
            return check_service(entry, send, spec, assets)
        if entry["kind"] == "facilitator":
            return check_facilitator(entry, send, spec)
        return check_code(entry, fetch, today)

    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(run, entries))
    named = {
        entry["slug"]: with_history(result, old["entries"].get(entry["slug"], {}))
        for entry, result in zip(entries, results, strict=True)
    }
    return {"checked": today.isoformat(), "entries": dict(sorted(named.items()))}


def report(health: Json, entries: list[Json]) -> str:
    lines = []
    for entry in entries:
        info, name = health["entries"][entry["slug"]], f"entries/{entry['slug']}.toml"
        weeks = f", {info['bad_runs']} checks in a row" if info.get("bad_runs", 0) > 1 else ""
        if info["state"] != "ok":
            lines.append(f"- {info['state']}: {name} ({info.get('note', '')}{weeks})")
        if info.get("live_price", entry.get("price")) != entry.get("price"):
            lines.append(f'- price: {name}, set price = "{info["live_price"]}"')
    if not lines:
        return f"All entries are healthy (checked {health['checked']}).\n"
    return "\n".join([f"Endpoint health, {health['checked']}:", "", *lines]) + "\n"


def main(
    argv: list[str], root: Path = ROOT, send: Send = http_send, fetch: Fetch = github_fetch
) -> int:
    def option(name: str) -> str | None:
        return argv[argv.index(name) + 1] if name in argv else None

    now = option("--now")
    today = date.fromisoformat(now) if now else datetime.now(UTC).date()
    entries = load_entries(root)
    try:
        health = check_all(entries, send, fetch, today, load_health(root), root)
    except RateLimitedError as exc:
        print(f"rate limited ({exc}); nothing was marked", file=sys.stderr)
        return 3
    if "--no-write" not in argv:
        path = root / "data" / "health.json"
        path.write_text(json.dumps(health, indent=2) + "\n", encoding="utf-8")
    text = report(health, entries)
    print(text, end="")
    target = option("--report")
    if target:
        Path(target).write_text(text, encoding="utf-8")
    return 0 if text.startswith("All entries are healthy") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
