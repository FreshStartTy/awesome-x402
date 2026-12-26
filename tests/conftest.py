from __future__ import annotations

import base64
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from common import ROOT, load_toml
from probe import Response

FIXTURES = Path(__file__).parent / "fixtures"
HEADER = (FIXTURES / "payment-required.txt").read_text().strip()
CHALLENGE = (FIXTURES / "www-authenticate.txt").read_text().strip()
SPEC = load_toml("spec.toml")
ASSETS = load_toml("assets.toml")["asset"]
BASE_USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
SERVICE: dict[str, Any] = {
    "name": "Example Weather",
    "kind": "service",
    "protocol": "x402",
    "url": "https://example.com",
    "docs_url": "https://example.com/docs",
    "blurb": "Hourly weather for any city, paid per request.",
    "endpoint": "https://api.example.com/v1/weather?city=Paris",
    "method": "GET",
    "network": "eip155:84532",
    "asset": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
    "price": "0.01 USDC",
}
FACILITATOR: dict[str, Any] = {
    "name": "Example Facilitator",
    "kind": "facilitator",
    "protocol": "x402",
    "url": "https://pay.example.org",
    "docs_url": "https://pay.example.org/docs",
    "blurb": "Settles payments on two networks.",
    "endpoint": "https://facilitator.example.org",
}
SDK: dict[str, Any] = {
    "name": "Example SDK",
    "kind": "sdk",
    "protocol": "mpp",
    "url": "https://github.com/example/sdk/tree/main/python",
    "docs_url": "https://sdk.example.net",
    "blurb": "Python client and server.",
}
KIND = {"x402Version": 2, "scheme": "exact", "network": "eip155:8453"}


def write_entry(repo: Path, slug: str, data: dict[str, Any]) -> Path:
    path = repo / "entries" / f"{slug}.toml"
    path.write_text("".join(f"{k} = {json.dumps(v)}\n" for k, v in data.items()), encoding="utf-8")
    return path


def payment_required(**changes: Any) -> Response:
    """A 402 with the specification's example, some of its fields replaced."""
    data = {**json.loads(base64.b64decode(HEADER)), **changes}
    return Response(402, {"payment-required": base64.b64encode(json.dumps(data).encode()).decode()})


def option(**changes: Any) -> dict[str, Any]:
    first: dict[str, Any] = json.loads(base64.b64decode(HEADER))["accepts"][0]
    return {**first, **changes}


def supported(*kinds: dict[str, Any]) -> Response:
    body = {"kinds": list(kinds), "extensions": [], "signers": {}}
    return Response(200, {}, json.dumps(body).encode())


class FakeWeb:
    """Answers from {url: Response}; 404 for anything else."""

    def __init__(self) -> None:
        self.pages = {
            SERVICE["endpoint"]: payment_required(),
            "https://facilitator.example.org/supported": supported(KIND),
        }

    def __call__(self, url: str, method: str) -> Response:
        return self.pages.get(url, Response(404, {}))


@pytest.fixture
def web() -> FakeWeb:
    return FakeWeb()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "data", tmp_path / "data", ignore=shutil.ignore_patterns("health.json"))
    (tmp_path / "entries").mkdir()
    write_entry(tmp_path, "example-weather", SERVICE)
    write_entry(tmp_path, "example-facilitator", FACILITATOR)
    write_entry(tmp_path, "example-sdk", SDK)
    return tmp_path
