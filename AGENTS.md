# Submitting an x402 entry (for AI agents and people)

1. Search `entries.json` for your endpoint and website.
2. Fork the repo and branch from `develop`.
3. Add one file, `entries/<slug>.toml`. The slug is the name in lowercase, with hyphens for everything else.
4. Fill in the template. Copy `network` and `asset` from your own live 402. Touch no other file.
5. Run `python scripts/validate.py entries/<slug>.toml` and `python scripts/probe.py entries/<slug>.toml` (Python 3.11+, no installs needed).
6. Open a PR to `develop` titled `Add <name>`. One entry per PR.

No fork? Use the "Add an x402 entry" issue form.

## Template

```toml
name = "Example Weather"
kind = "service"          # service | facilitator | sdk | tool
protocol = "x402"         # x402 | mpp
url = "https://example.com"
docs_url = "https://example.com/docs"
blurb = "Hourly weather for any city, paid per request."   # at most 140 characters
endpoint = "https://api.example.com/v1/weather"   # must answer 402 without payment
method = "GET"            # GET | POST (we send an empty JSON object)
network = "eip155:8453"   # CAIP-2 id, must be in your 402
asset = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"      # must be in your 402
price = "0.01 USDC"       # for the call above
facilitator = "https://facilitator.example.com"           # optional
maintainer = false        # optional, true only for the maintainer of this list
```

- `facilitator` entries have `endpoint` (the base URL, without `/supported`) but no `method`, `network`, `asset`, `price` or `facilitator`.
- `sdk` and `tool` entries have none of those. Their `url` is the GitHub repository, or a folder in it.
- Two APIs of one maker need different `url`s: use the product pages.
- For `mpp`, `network` and `asset` are the chain and `currency` of your `Payment` challenge.

## What CI checks

- One file under `entries/` changed. `README.md`, `entries.json`, `data/health.json` and `docs/` are generated.
- Required fields and values, the file name, and no second entry for the same website or endpoint.
- No blocked domain, and no token, investment or gambling wording.
- Live, without paying: the endpoint answers 402 with a valid payment request that offers your `network` and `asset`. A timeout is a warning, not a failure.

## Common rejections

- The endpoint answers 200, 401 or 403 without payment -> list the paid route itself, not the home page.
- A 402 without a `PAYMENT-REQUIRED` header (x402 v1) -> update the server SDK to x402 v2.
- `network` is not CAIP-2, or `network` and `asset` are not in `accepts` -> copy both from your live 402.
- `README.md`, `entries.json` or `docs/` was changed -> drop that change; they are generated after the merge.
- Two entries in one PR, or an endpoint that is listed already -> one PR per entry; edit the existing file.
- The endpoint is http or on a private host -> serve it on a public https host.
- Token, presale, airdrop or investment wording, or a blocked domain -> closed, there is no fix.
