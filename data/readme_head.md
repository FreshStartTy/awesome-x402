# Awesome `x402` [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)

> A curated list of x402 paid APIs, facilitators and SDKs. Every API must answer an unpaid call with a valid HTTP 402, and is tested again each week.

With x402, a program pays for a single API request over HTTP. The server answers `402 Payment Required` with a price; the program pays, usually in a stablecoin such as USDC, and repeats the request. The list also holds entries for MPP, the Machine Payments Protocol, which uses the same status code.

**Add your x402 service:**

1. Fork this repo and branch from `develop`.
2. Add one file, `entries/<slug>.toml`, from the template in [AGENTS.md](AGENTS.md). Touch nothing else.
3. Copy `network` and `asset` from your own 402 (the `PAYMENT-REQUIRED` header is base64 JSON).
4. Run `python scripts/validate.py entries/<slug>.toml && python scripts/probe.py entries/<slug>.toml`.
5. Open a pull request against `develop`. CI calls your endpoint unpaid and expects a valid x402 v2 402.

`README.md`, `entries.json` and `docs/` are generated after the merge: do not edit them. No tokens, presales, airdrops or investment offers. Review within 48 hours. No fork? Use the "Add an x402 entry" issue form.
