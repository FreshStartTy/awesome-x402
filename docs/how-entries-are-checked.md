# How are entries checked?

<!-- Generated from data/pages/how-entries-are-checked.md. Edit that file. -->

## In a pull request

1. The PR changes one file under `entries/` and nothing else.
2. `scripts/validate.py` checks the fields, the file name, the network id, blocked domains, token and investment wording, and duplicates.
3. `scripts/probe.py` calls the endpoint once, without payment. It waits up to 10 seconds, and tries again (three times at most) only when there was no answer.

An API passes when it answers 402 and the payment request is valid: for x402, a `PAYMENT-REQUIRED` header with version 2 and every required field; for MPP, a `Payment` challenge with every required parameter. The entry's `network` and `asset` must be among those offered. A facilitator passes when `GET /supported` lists an x402 v2 payment kind.

The probe calls public https hosts only. It refuses private addresses, also after a redirect. It sends no payment header, and there is no wallet or key in this repository.

## Every week

`scripts/health.py` repeats the calls and looks up SDKs and tools on GitHub.

| State | Meaning |
| --- | --- |
| `ok` | The last check passed. |
| `no-402` | The endpoint answered an unpaid call with another status, such as 200 or 401. |
| `malformed` | The 402 has no payment header, or the header breaks the specification. |
| `mismatch` | The 402 is valid but does not offer the entry's network and asset. |
| `stale` | An SDK or tool had no push for 365 days. |
| `broken` | The host is gone, the page is 404 or 410, or the repository is archived, missing or without a license. |
| `unknown` | No verdict: a timeout, a 429 or a server error. The entry keeps its count of bad weeks. |

A changed price is reported and shown in the README; it is not an error. The report counts the bad weeks in a row; after two, a maintainer removes the entry by hand. `stale` and `unknown` never count.

The versions, header names and required fields are pinned in `data/spec.toml`.
