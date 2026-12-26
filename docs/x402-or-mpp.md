# x402 or MPP?

<!-- Generated from data/pages/x402-or-mpp.md. Edit that file. -->

Both protocols answer an unpaid request with HTTP 402 and let a program pay and repeat the request. They differ in the headers. An API can offer both in one 402: StableEnrich, Telnyx and mpmworld did when we called them on 2026-12-23.

| | x402 v2 | MPP |
| --- | --- | --- |
| The server asks for payment in | `PAYMENT-REQUIRED`, base64 JSON | `WWW-Authenticate: Payment`, with parameters |
| Price and token are in | `accepts[]`: one item for each way to pay | `request`: base64url JSON, one for each challenge |
| The client pays in | `PAYMENT-SIGNATURE` | `Authorization: Payment` |
| The server confirms in | `PAYMENT-RESPONSE` | `Payment-Receipt` (optional) |
| Network is written as | CAIP-2 id, such as `eip155:8453` | Defined by each payment method |
| Specification | [x402-foundation/x402](https://github.com/x402-foundation/x402) | [tempoxyz/mpp-specs](https://github.com/tempoxyz/mpp-specs) |

## Which one to choose

- **You sell an API and your buyers pay in USDC on Base or Solana:** start with x402. Most of the paid APIs on this list speak it.
- **Your buyers pay on Tempo or through Stripe:** use MPP. Its Python and Rust SDKs document both.
- **You buy:** use a client that reads both, such as [Pay](https://github.com/solana-foundation/pay).

Facts were read on 2026-12-23 from x402 commit `dcd6d4f` and mpp-specs commit `7904052`.
