"""Call a paid endpoint once without paying and check the 402 it answers.

Usage: python scripts/probe.py entries/<slug>.toml ...
Exit codes: 0 passed or no verdict (a warning is printed), 1 a definite problem.
No payment header is ever sent, and this code holds no wallet and no key.
"""

from __future__ import annotations

import base64
import binascii
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import sys
import time
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urljoin, urlsplit

from common import ROOT, Json, load_toml, read_entry

TIMEOUT_SECONDS = 10
TRIES = 3
MAX_REDIRECTS = 3
MAX_BODY = 2_000_000
NO_ANSWER = 0
NO_HOST = -1
USER_AGENT = "awesome-x402-check/0.1 (unpaid 402 check)"
CAIP2 = re.compile(r"[-a-z0-9]{3,8}:[-_a-zA-Z0-9]{1,32}")
AUTH_PARAM = re.compile(r'([A-Za-z0-9_-]+)\s*=\s*(?:"((?:[^"\\]|\\.)*)"|([^\s,"]+))')


class Response(NamedTuple):
    """One answer. Header names are lowercase."""

    status: int
    headers: dict[str, str]
    body: bytes = b""


Send = Callable[[str, str], Response]


class PrivateHostError(Exception):
    """The address is not on the public internet."""


class MalformedError(Exception):
    """The 402 does not follow the spec."""


def require_public(address: str) -> None:
    ip = ipaddress.ip_address(address.split("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    if not ip.is_global or ip.is_multicast:
        raise PrivateHostError(f"{address} is not a public address")


class PublicConnection(http.client.HTTPSConnection):
    """HTTPS that refuses private addresses before it connects, and again before it sends."""

    def connect(self) -> None:
        for info in socket.getaddrinfo(self.host, self.port, type=socket.SOCK_STREAM):
            require_public(str(info[4][0]))
        super().connect()
        require_public(str(self.sock.getpeername()[0]))


def request_headers(method: str) -> dict[str, str]:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    return {**headers, "Content-Type": "application/json"} if method == "POST" else headers


def send_once(url: str, method: str) -> Response:
    """One request, following redirects to public https hosts only."""
    for _ in range(MAX_REDIRECTS + 1):
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname:
            raise PrivateHostError(f"{url} is not an https address")
        target = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        connection = PublicConnection(parts.hostname, parts.port or 443, timeout=TIMEOUT_SECONDS)
        try:
            body = b"{}" if method == "POST" else None
            connection.request(method, target, body, request_headers(method))
            answer = connection.getresponse()
            headers = {name.lower(): value for name, value in answer.getheaders()}
            if answer.status in (301, 302, 303, 307, 308) and "location" in headers:
                url = urljoin(url, headers["location"])
                continue
            return Response(answer.status, headers, answer.read(MAX_BODY))
        finally:
            connection.close()
    return Response(NO_ANSWER, {})


def http_send(url: str, method: str) -> Response:
    """send_once, repeated only when there was no answer at all."""
    for attempt in range(TRIES):
        try:
            return send_once(url, method)
        except socket.gaierror:
            return Response(NO_HOST, {})
        except (OSError, http.client.HTTPException, ssl.SSLError):
            time.sleep(attempt)
    return Response(NO_ANSWER, {})


def _missing(data: Json, fields: list[str]) -> list[str]:
    return [field for field in fields if data.get(field) in (None, "", [], {})]


def parse_x402(header: str, spec: Json) -> Json:
    """The PaymentRequired object in a PAYMENT-REQUIRED header."""
    try:
        raw = base64.b64decode(header + "=" * (-len(header) % 4), validate=True)
        data = json.loads(raw)
    except (binascii.Error, ValueError) as exc:
        raise MalformedError(f"the {spec['header']} header is not base64 JSON") from exc
    if not isinstance(data, dict):
        raise MalformedError(f"the {spec['header']} header is not a JSON object")
    if data.get("x402Version") != spec["version"]:
        raise MalformedError(f"x402Version is {data.get('x402Version')}, not {spec['version']}")
    missing = _missing(data, spec["required"])
    if missing:
        raise MalformedError(f"PaymentRequired has no {', '.join(missing)}")
    if not isinstance(data["resource"], dict) or not data["resource"].get("url"):
        raise MalformedError("PaymentRequired has no resource.url")
    for i, item in enumerate(data["accepts"] if isinstance(data["accepts"], list) else [None]):
        lacks = _missing(item, spec["accepts_required"]) if isinstance(item, dict) else ["object"]
        if lacks:
            raise MalformedError(f"accepts[{i}] has no {', '.join(lacks)}")
        if not isinstance(item["amount"], str) or not item["amount"].isdigit():
            raise MalformedError(f"accepts[{i}].amount is not a string of digits")
        if not CAIP2.fullmatch(str(item["network"])):
            raise MalformedError(f"accepts[{i}].network '{item['network']}' is not CAIP-2")
    return data


def parse_mpp(header: str, spec: Json) -> Json:
    """The first Payment challenge in a WWW-Authenticate header, with its decoded request."""
    match = re.search(rf"(?:^|,\s*){spec['scheme']}\s+(.*)", header, re.IGNORECASE | re.DOTALL)
    if match is None:
        raise MalformedError(f"{spec['header']} has no {spec['scheme']} challenge")
    params: Json = {}
    for name, quoted, plain in AUTH_PARAM.findall(match.group(1)):
        params.setdefault(name.lower(), re.sub(r"\\(.)", r"\1", quoted) or plain)
    missing = _missing(params, spec["required"])
    if missing:
        raise MalformedError(f"the Payment challenge has no {', '.join(missing)}")
    try:
        text = params["request"]
        request = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))
    except (binascii.Error, ValueError) as exc:
        raise MalformedError("the challenge's request is not base64url JSON") from exc
    return {**params, "request": request if isinstance(request, dict) else {}}


def _x402_option(entry: Json, data: Json, assets: list[Json]) -> Json | None:
    """The accepts item with the entry's network and asset; the one at its price if several fit."""
    fits: list[Json] = [
        item
        for item in data["accepts"]
        if item["network"] == entry["network"]
        and str(item["asset"]).lower() == entry["asset"].lower()
    ]
    for item in fits:
        if price_text(item["amount"], item["network"], item["asset"], assets) == entry["price"]:
            return item
    return fits[0] if fits else None


def _mpp_option(entry: Json, request: Json) -> Json | None:
    """The challenge's request when its currency and chain are the entry's."""
    chain = (request.get("methodDetails") or {}).get("chainId")
    if str(request.get("currency", "")).lower() != entry["asset"].lower():
        return None
    if chain is not None and entry["network"] != f"eip155:{chain}":
        return None
    return {"amount": str(request.get("amount", ""))}


def price_text(amount: str, network: str, asset: str, assets: list[Json]) -> str | None:
    """'0.01 USDC' for an asset whose decimals are pinned in data/assets.toml, else None."""
    for known in assets:
        if known["network"] == network and known["asset"].lower() == asset.lower():
            value = Decimal(amount).scaleb(-int(known["decimals"]))
            return f"{format(value.normalize(), 'f')} {known['symbol']}"
    return None


def _failed(response: Response) -> Json | None:
    """A verdict from the status alone, or None when the status is 402."""
    if response.status == NO_HOST:
        return {"state": "broken", "note": "the host name does not resolve"}
    if response.status == NO_ANSWER:
        return {"state": "unknown", "note": "timeout or connection error"}
    if response.status in (404, 410):
        return {"state": "broken", "note": f"HTTP {response.status}"}
    if response.status == 429 or response.status >= 500:
        return {"state": "unknown", "note": f"HTTP {response.status}"}
    if response.status != 402:
        return {"state": "no-402", "note": f"answered {response.status} without payment"}
    return None


def check_service(entry: Json, send: Send, spec: Json, assets: list[Json]) -> Json:
    """ok, no-402, malformed, mismatch, broken or unknown."""
    try:
        response = send(entry["endpoint"], entry["method"])
    except PrivateHostError as exc:
        return {"state": "broken", "note": str(exc)}
    failed = _failed(response)
    if failed:
        return failed
    rules = spec[entry["protocol"]]
    header = response.headers.get(rules["header"].lower())
    if not header:
        return {"state": "malformed", "note": f"402 without a {rules['header']} header"}
    try:
        if entry["protocol"] == "mpp":
            option = _mpp_option(entry, parse_mpp(header, rules)["request"])
        else:
            option = _x402_option(entry, parse_x402(header, rules), assets)
    except MalformedError as exc:
        return {"state": "malformed", "note": str(exc)}
    if option is None:
        return {"state": "mismatch", "note": "the 402 does not offer the entry's network and asset"}
    result: Json = {"state": "ok", "amount": option["amount"]}
    result |= {"scheme": option["scheme"]} if "scheme" in option else {}
    if option["amount"].isdigit():
        price = price_text(option["amount"], entry["network"], entry["asset"], assets)
        result |= {"live_price": price} if price else {}
    return result


def check_facilitator(entry: Json, send: Send, spec: Json) -> Json:
    """GET /supported must list at least one payment kind of the pinned version."""
    try:
        response = send(entry["endpoint"].rstrip("/") + "/supported", "GET")
    except PrivateHostError as exc:
        return {"state": "broken", "note": str(exc)}
    if response.status != 200:
        failed = _failed(response) or {"state": "broken", "note": "HTTP 402"}
        return (
            {"state": "broken", "note": failed["note"]} if failed["state"] == "no-402" else failed
        )
    try:
        kinds = json.loads(response.body)["kinds"]
        good = [
            kind
            for kind in kinds
            if kind.get("x402Version") == spec["x402"]["version"]
            and not _missing(kind, spec["x402"]["kind_required"])
            and CAIP2.fullmatch(str(kind["network"]))
        ]
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"state": "malformed", "note": "/supported is not a list of payment kinds"}
    if not good:
        return {"state": "malformed", "note": "/supported lists no x402 v2 kind"}
    return {"state": "ok", "networks": sorted({str(kind["network"]) for kind in good})}


def main(argv: list[str], send: Send = http_send, root: Path = ROOT) -> int:
    spec = load_toml("spec.toml", root)
    assets = load_toml("assets.toml", root)["asset"]
    actions = os.environ.get("GITHUB_ACTIONS") == "true"
    failed = False
    for arg in argv:
        entry, error = read_entry(Path(arg))
        if entry is None:
            print(error)
            failed = True
            continue
        if entry.get("kind") == "service":
            result = check_service(entry, send, spec, assets)
        elif entry.get("kind") == "facilitator":
            result = check_facilitator(entry, send, spec)
        else:
            print(f"{arg}: {entry.get('kind')} entries have no endpoint to call")
            continue
        level = {"ok": "", "unknown": "warning"}.get(result["state"], "error")
        failed = failed or level == "error"
        text = f"{result['state']}: {result.get('note', 'the endpoint asks for payment correctly')}"
        price = result.get("live_price")
        if price and price != entry["price"]:
            level, text = "warning", f"{text}; the live price is {price}, not {entry['price']}"
        print(f"{f'::{level}::' if actions and level else ''}{arg}: {text}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
