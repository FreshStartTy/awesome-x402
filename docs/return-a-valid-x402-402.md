# How do I make my API return a valid x402 402?

<!-- Generated from data/pages/return-a-valid-x402-402.md. Edit that file. -->

Answer a request that has no payment with status 402 and a `PAYMENT-REQUIRED` header. The header value is a JSON object in base64. This is the object from the example in the x402 v2 specification, without its optional fields:

```json
{
  "x402Version": 2,
  "resource": { "url": "https://api.example.com/premium-data" },
  "accepts": [
    {
      "scheme": "exact",
      "network": "eip155:84532",
      "amount": "10000",
      "asset": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
      "payTo": "0x209693Bc6afc0C5328bA36FaF03C514EF312287C",
      "maxTimeoutSeconds": 60
    }
  ]
}
```

- `network` is a CAIP-2 id. `eip155:84532` is Base Sepolia, a test network; `eip155:8453` is Base.
- `scheme` is `exact` for a fixed price, or `upto` for a ceiling that the server may charge less than.
- `amount` is a string in the smallest unit of the token. USDC has 6 decimals, so `"10000"` is 0.01 USDC.
- `asset` is the token contract and `payTo` is the address that receives the money.
- Keep the header at or under 8,190 bytes. The specification warns that common HTTP clients fail on longer ones.

The [x402 TypeScript SDK](https://github.com/x402-foundation/x402/tree/main/typescript) and [Python SDK](https://github.com/x402-foundation/x402/tree/main/python/x402) have middleware that builds this header for you. The [quickstart for sellers](https://docs.x402.org/getting-started/quickstart-for-sellers) shows the setup.

## Test it

Read the header of your own endpoint:

```sh
curl -s -o /dev/null -D - "https://api.example.com/premium-data" \
  | tr -d '\r' | sed -n 's/^payment-required: //Ip' | base64 -d
```

Then run the check that our CI runs. It sends one request and never pays:

```sh
python scripts/probe.py entries/<slug>.toml
```

## Common mistakes

- The 402 has a JSON body with `maxAmountRequired` but no `PAYMENT-REQUIRED` header. That is x402 v1: update the server SDK.
- `network` is a name such as `base`. That is x402 v1 too: v2 uses `eip155:8453`.
- The endpoint answers 400, 401 or 422 before it asks for payment. Send the 402 first, before you validate the input.
- `amount` is a number or has a decimal point. It must be a string of digits.
