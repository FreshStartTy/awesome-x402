from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from conftest import FACILITATOR, SDK, SERVICE, SPEC, write_entry
from render import item, main, outputs

WEATHER = {"slug": "example-weather", **SERVICE}


def health(slug: str = "example-weather", **info: Any) -> dict[str, Any]:
    return {"checked": "2026-12-23", "entries": {slug: {"state": "ok", **info}}}


def test_service_item() -> None:
    line = (
        "- [Example Weather](https://example.com) - Hourly weather for any city, paid per request. "
        "[Docs](https://example.com/docs), `GET https://api.example.com/v1/weather`, "
        "0.01 USDC on Base Sepolia"
    )
    assert item(WEATHER, health(), SPEC) == f"{line}."
    assert "0.02 USDC on Base" in item(WEATHER, health(live_price="0.02 USDC"), SPEC)
    assert ", up to 0.01 USDC on Base" in item(WEATHER, health(scheme="upto"), SPEC)
    assert item(WEATHER, health(state="no-402"), SPEC) == f"{line}, **no-402**."
    assert item(WEATHER, health(state="unknown"), SPEC) == f"{line}.", "no verdict, no badge"
    mine = item({**WEATHER, "protocol": "mpp", "maintainer": True}, health(), SPEC)
    assert mine == f"{line}, MPP, (maintainer)."


def test_facilitator_and_sdk_items() -> None:
    networks = ["eip155:1", "eip155:8453", "stellar:pubnet"]
    line = item({"slug": "f", **FACILITATOR}, health("f", networks=networks), SPEC)
    assert "`https://facilitator.example.org`, Ethereum, Base, 1 other network." in line
    assert item({"slug": "s", **SDK}, health("s", license="MIT"), SPEC).endswith("MIT, MPP.")
    assert "custom license" in item({"slug": "s", **SDK}, health("s", license="NOASSERTION"), SPEC)


def test_generated_files(repo: Path) -> None:
    (repo / "data" / "health.json").write_text(json.dumps(health()))
    files = outputs(repo)
    readme = files[repo / "README.md"]
    assert "**3 entries**. On 2026-12-23, 1 of 1 paid APIs answered an unpaid call" in readme
    order = [
        "**Add your x402 service:**",
        "## Contents",
        "## Paid APIs",
        "## Facilitators",
        "## SDKs",
    ]
    assert [readme.index(text) for text in order] == sorted(readme.index(text) for text in order)
    assert "## Tools" not in readme, "no empty section"
    data = json.loads(files[repo / "entries.json"])
    weather = next(entry for entry in data["entries"] if entry["slug"] == "example-weather")
    assert data["count"] == 3 and weather["health"] == "ok" and weather["price"] == "0.01 USDC"
    table = files[repo / "docs" / "apis-that-accept-x402.md"]
    assert "| 0.01 USDC | Base Sepolia | x402 | ok |" in table


def test_check_finds_an_outdated_file(repo: Path) -> None:
    assert main([], repo) == 0 and main(["--check"], repo) == 0
    write_entry(repo, "example-sdk", {**SDK, "blurb": "Python client."})
    assert main(["--check"], repo) == 1
