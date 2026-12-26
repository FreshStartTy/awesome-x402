from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from conftest import FACILITATOR, SDK, SERVICE, write_entry
from validate import main, validate


def problems(repo: Path, **changes: Any) -> str:
    write_entry(repo, "example-weather", {**SERVICE, **changes})
    return "\n".join(validate(repo))


def test_examples_pass(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([], repo) == 0
    assert capsys.readouterr().out == "3 entries checked, 0 problems\n"
    assert main(["entries/missing.toml"], repo) == 1


def test_slug_must_equal_file_name(repo: Path) -> None:
    assert "rename it to entries/other-name.toml" in problems(repo, name="Other Name")


def test_unknown_kind_fails(repo: Path) -> None:
    assert "kind must be one of service, facilitator, sdk, tool" in problems(repo, kind="wallet")


@pytest.mark.parametrize("network", ["base", "eip155", "eip155:8453\n", "EIP155:8453"])
def test_network_must_be_caip2(repo: Path, network: str) -> None:
    assert "is not a CAIP-2 id" in problems(repo, network=network)


def test_duplicate_endpoint_after_normalization_fails(repo: Path) -> None:
    copy = {**SERVICE, "name": "Copy", "url": "https://copy.example"}
    write_entry(repo, "copy", {**copy, "endpoint": "https://API.example.com/v1/weather/?city=Rome"})
    found = validate(repo, {"copy"})
    assert len(found) == 1 and "already in entries/example-weather.toml" in found[0]
    write_entry(repo, "copy", {**copy, "endpoint": "https://api.copy.example/v1/weather"})
    assert validate(repo) == []


@pytest.mark.parametrize("host", ["bit.ly", "abc.trycloudflare.com", "x.pump.fun"])
def test_blocked_domain_rejected(repo: Path, host: str) -> None:
    assert "shortener, tunnel, preview host or launchpad" in problems(repo, url=f"https://{host}/a")


@pytest.mark.parametrize("words", ["airdrop", "Presale", "token sale", "investment", "100x"])
def test_token_words_rejected(repo: Path, words: str) -> None:
    text = problems(repo, blurb=f"Weather data with a {words} for early users.")
    assert "reads as a token, investment or gambling pitch" in text


@pytest.mark.parametrize(
    ("changes", "text"),
    [
        ({"protocol": "l402"}, "protocol must be one of x402, mpp"),
        ({"method": "PUT"}, "method must be one of GET, POST"),
        ({"price": "$0.01"}, "price must look like '0.01 USDC'"),
        ({"price": 0.01}, "'price' must be a non-empty string"),
        ({"maintainer": "yes"}, "'maintainer' must be true or false"),
        ({"license": "MIT"}, "a service has no field(s) license"),
        ({"endpoint": "http://api.example.com/"}, "'endpoint' must be an https URL"),
        ({"endpoint": "https://203.0.113.7/pay"}, "'endpoint' must be an https URL"),
        ({"url": "https://example.com/?ref=me"}, "'url' must have no query string"),
        ({"blurb": "Example Weather gives forecasts."}, "must not start with the name"),
        ({"blurb": "hourly weather"}, "start with a capital letter and end with a period"),
        ({"blurb": "The best weather data."}, "remove 'best'"),
        ({"blurb": "See https://example.com now."}, "plain text without links"),
        ({"blurb": f"A{'a' * 140}."}, "the limit is 140"),
    ],
)
def test_field_rules(repo: Path, changes: dict[str, Any], text: str) -> None:
    assert text in problems(repo, **changes)


def test_fields_depend_on_the_kind(repo: Path) -> None:
    write_entry(repo, "example-facilitator", {**FACILITATOR, "price": "1 USDC"})
    write_entry(repo, "example-sdk", {**SDK, "url": "https://sdk.example.net/code"})
    (repo / "entries" / "broken.toml").write_text("name = ")
    found = "\n".join(validate(repo))
    assert "a facilitator has no field(s) price" in found
    assert "must be its GitHub repository or folder" in found
    assert "entries/broken.toml" in found
