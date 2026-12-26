from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import SERVICE, FakeWeb, option, payment_required
from health import Fetch, RateLimitedError, main
from probe import Response

NOW = ["--now", "2026-12-23"]


def github(**changes: Any) -> Fetch:
    data = {"archived": False, "license": {"spdx_id": "MIT"}, "pushed_at": "2026-12-01T00:00:00Z"}
    return lambda url: (200, json.dumps({**data, **changes}))


def saved(repo: Path, slug: str) -> dict[str, Any]:
    data = json.loads((repo / "data" / "health.json").read_text())
    entry: dict[str, Any] = data["entries"][slug]
    return entry


def test_healthy_run(repo: Path, web: FakeWeb, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(NOW, repo, web, github()) == 0
    assert "All entries are healthy (checked 2026-12-23)" in capsys.readouterr().out
    price = {"amount": "10000", "scheme": "exact", "live_price": "0.01 USDC"}
    assert saved(repo, "example-weather") == {"state": "ok", **price}
    assert saved(repo, "example-facilitator") == {"state": "ok", "networks": ["eip155:8453"]}
    assert saved(repo, "example-sdk")["state"] == "ok"


def test_bad_weeks_are_counted_and_unknown_keeps_the_count(repo: Path, web: FakeWeb) -> None:
    runs = []
    for status in (200, 503, 404):
        web.pages[SERVICE["endpoint"]] = Response(status, {})
        assert main(NOW, repo, web, github()) == 1
        runs.append(
            (saved(repo, "example-weather")["state"], saved(repo, "example-weather")["bad_runs"])
        )
    assert runs == [("no-402", 1), ("unknown", 1), ("broken", 2)]
    web.pages[SERVICE["endpoint"]] = payment_required()
    main(NOW, repo, web, github())
    assert "bad_runs" not in saved(repo, "example-weather")


def test_rate_limit_exits_3(repo: Path, web: FakeWeb, capsys: pytest.CaptureFixture[str]) -> None:
    def limited(url: str) -> tuple[int, str]:
        raise RateLimitedError(url)

    assert main(NOW, repo, web, limited) == 3
    assert "nothing was marked" in capsys.readouterr().err
    assert not (repo / "data" / "health.json").exists()


def test_report_names_a_changed_price(repo: Path, web: FakeWeb) -> None:
    web.pages[SERVICE["endpoint"]] = payment_required(accepts=[option(amount="25000")])
    report = repo / "report.md"
    assert main([*NOW, "--no-write", "--report", str(report)], repo, web, github()) == 1
    assert '- price: entries/example-weather.toml, set price = "0.025 USDC"' in report.read_text()
    assert not (repo / "data" / "health.json").exists()


@pytest.mark.parametrize(
    ("fetch", "state"),
    [
        (github(archived=True), "broken"),
        (github(license=None), "broken"),
        (github(pushed_at="2025-12-01T00:00:00Z"), "stale"),
        (lambda url: (404, ""), "broken"),
        (lambda url: (500, ""), "unknown"),
    ],
)
def test_sdk_states(repo: Path, web: FakeWeb, fetch: Fetch, state: str) -> None:
    assert main(NOW, repo, web, fetch) == 1
    assert saved(repo, "example-sdk")["state"] == state
