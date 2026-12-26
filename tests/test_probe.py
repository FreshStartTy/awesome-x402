from __future__ import annotations

import socket
from pathlib import Path
from typing import Any

import probe
import pytest
from conftest import (
    ASSETS,
    BASE_USDC,
    CHALLENGE,
    FACILITATOR,
    HEADER,
    KIND,
    SERVICE,
    SPEC,
    FakeWeb,
    option,
    payment_required,
    supported,
    write_entry,
)
from probe import PrivateHostError, Response, check_facilitator, check_service, main, send_once


def check(response: Response, **entry: Any) -> dict[str, Any]:
    return check_service({**SERVICE, **entry}, lambda url, method: response, SPEC, ASSETS)


def test_probe_accepts_spec_example_header() -> None:
    answer = Response(402, {"payment-required": HEADER})
    price = {"amount": "10000", "scheme": "exact", "live_price": "0.01 USDC"}
    assert check(answer) == {"state": "ok", **price}


def test_probe_accepts_spec_example_challenge() -> None:
    mpp = {"protocol": "mpp", "network": "eip155:4217", "asset": "usd"}
    answer = Response(402, {"www-authenticate": f'Bearer realm="x", {CHALLENGE}'})
    assert check(answer, **mpp) == {"state": "ok", "amount": "1000"}, "no price without decimals"
    assert check(answer, **{**mpp, "asset": "eur"})["state"] == "mismatch"
    no_request = Response(402, {"www-authenticate": CHALLENGE.split(", request")[0]})
    assert check(no_request, **mpp)["note"] == "the Payment challenge has no request"


@pytest.mark.parametrize(
    ("answer", "state"),
    [
        (Response(200, {}), "no-402"),
        (Response(401, {}), "no-402"),
        (Response(402, {}), "malformed"),
        (Response(402, {"www-authenticate": CHALLENGE}), "malformed"),
        (Response(404, {}), "broken"),
        (Response(probe.NO_HOST, {}), "broken"),
        (Response(429, {}), "unknown"),
        (Response(503, {}), "unknown"),
        (Response(probe.NO_ANSWER, {}), "unknown"),
    ],
)
def test_probe_rejects_200_and_bare_402(answer: Response, state: str) -> None:
    assert check(answer)["state"] == state


@pytest.mark.parametrize(
    ("answer", "note"),
    [
        (Response(402, {"payment-required": "not base64!"}), "is not base64 JSON"),
        (payment_required(x402Version=1), "x402Version is 1, not 2"),
        (payment_required(resource={}), "has no resource"),
        (payment_required(accepts=[]), "has no accepts"),
        (payment_required(accepts=[option(payTo="")]), "accepts[0] has no payTo"),
        (payment_required(accepts=[option(network="base")]), "is not CAIP-2"),
        (payment_required(accepts=[option(amount=10000)]), "is not a string of digits"),
    ],
)
def test_malformed_header(answer: Response, note: str) -> None:
    result = check(answer)
    assert result["state"] == "malformed" and note in result["note"]


def test_network_and_asset_must_be_offered() -> None:
    assert check(payment_required(), network="eip155:8453")["state"] == "mismatch"
    assert check(payment_required(), asset=BASE_USDC)["state"] == "mismatch"
    two = payment_required(accepts=[option(amount="5000000"), option(amount="1000")])
    assert check(two, price="0.001 USDC")["live_price"] == "0.001 USDC", "one option has this price"
    assert check(two)["live_price"] == "5 USDC"


def test_facilitator() -> None:
    def run(response: Response) -> dict[str, Any]:
        return check_facilitator(FACILITATOR, lambda url, method: response, SPEC)

    v1 = {"x402Version": 1, "scheme": "exact", "network": "base"}
    assert run(supported(v1, KIND)) == {"state": "ok", "networks": ["eip155:8453"]}
    assert run(supported(v1))["note"] == "/supported lists no x402 v2 kind"
    assert run(Response(200, {}, b"<html>"))["state"] == "malformed"
    assert run(Response(401, {}))["state"] == "broken"
    assert run(Response(500, {}))["state"] == "unknown"


def test_main_exit_codes(
    repo: Path, web: FakeWeb, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    path = str(write_entry(repo, "example-weather", {**SERVICE, "price": "0.02 USDC"}))
    assert main([path, str(repo / "entries" / "example-sdk.toml")], web, repo) == 0
    out = capsys.readouterr().out
    assert "::warning::" in out and "the live price is 0.01 USDC, not 0.02 USDC" in out
    web.pages[SERVICE["endpoint"]] = Response(0, {})
    assert main([path], web, repo) == 0 and "::warning::" in capsys.readouterr().out
    web.pages[SERVICE["endpoint"]] = Response(200, {})
    assert main([path], web, repo) == 1 and "::error::" in capsys.readouterr().out


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.0.0.5", "169.254.169.254", "100.64.0.1", "::1", "fd00::1", "::ffff:10.0.0.5"],
)
def test_private_host_is_refused_before_connecting(
    address: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_connection(*args: object, **kwargs: object) -> None:
        raise AssertionError("connected")

    found = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: found)
    monkeypatch.setattr(socket, "create_connection", no_connection)
    with pytest.raises(PrivateHostError):
        send_once("https://api.example.com/", "GET")


class FakeConnection:
    """Stands in for PublicConnection and records what is sent."""

    sent: list[tuple[str, str, dict[str, str]]] = []
    location: str | None = None
    status = 402

    def __init__(self, host: str, port: int, timeout: int) -> None:
        self.host = host

    def request(
        self, method: str, target: str, body: bytes | None, headers: dict[str, str]
    ) -> None:
        self.sent.append((method, f"{self.host}{target}", headers))

    def getresponse(self) -> FakeConnection:
        self.status = 302 if self.location else 402
        return self

    def getheaders(self) -> list[tuple[str, str]]:
        return [("Location", self.location)] if self.location else [("PAYMENT-REQUIRED", HEADER)]

    def read(self, limit: int) -> bytes:
        return b""

    def close(self) -> None: ...


@pytest.fixture
def connection(monkeypatch: pytest.MonkeyPatch) -> type[FakeConnection]:
    monkeypatch.setattr(FakeConnection, "sent", [])
    monkeypatch.setattr(probe, "PublicConnection", FakeConnection)
    return FakeConnection


def test_one_request_without_payment(connection: type[FakeConnection]) -> None:
    result = check_service({**SERVICE, "method": "POST"}, send_once, SPEC, ASSETS)
    assert result["state"] == "ok" and len(connection.sent) == 1
    method, url, headers = connection.sent[0]
    assert (method, url) == ("POST", "api.example.com/v1/weather?city=Paris")
    assert set(headers) == {"User-Agent", "Accept", "Content-Type"}


@pytest.mark.parametrize("target", ["http://api.example.com/", "file:///etc/passwd"])
def test_redirect_must_stay_on_https(
    target: str, connection: type[FakeConnection], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(connection, "location", target)
    result = check_service(SERVICE, send_once, SPEC, ASSETS)
    assert result["state"] == "broken" and "is not an https address" in result["note"]
    monkeypatch.setattr(connection, "location", "/again")
    assert send_once(SERVICE["endpoint"], "GET").status == 0, "a redirect loop gives no verdict"
