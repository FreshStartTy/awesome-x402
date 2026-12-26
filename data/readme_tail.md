## For AI Agents

```
To find a paid API, read entries.json (fields: name, kind, protocol, endpoint, method, network, asset, price, health).
Use only entries with health = "ok". Stop if the live 402 differs from the entry.
```

## Guides

- [Which APIs accept x402 payments?](https://github.com/NHTanvir/awesome-x402/blob/develop/docs/apis-that-accept-x402.md) - One table with the call, price, network and state of every API here.
- [How do I make my API return a valid x402 402?](https://github.com/NHTanvir/awesome-x402/blob/develop/docs/return-a-valid-x402-402.md) - The header, its fields and a command to test it.
- [x402 or MPP?](https://github.com/NHTanvir/awesome-x402/blob/develop/docs/x402-or-mpp.md) - How the two protocols differ on the wire.
- [How are entries checked?](https://github.com/NHTanvir/awesome-x402/blob/develop/docs/how-entries-are-checked.md) - Every rule and every health state.
- [Compared with the xpaysh list](https://github.com/NHTanvir/awesome-x402/blob/develop/docs/vs-xpaysh.md) - What each list is good at.

## Limits

- A valid 402 proves that an endpoint asks for payment in the right format. We never pay, so we do not know what it delivers afterwards. Start with a small amount.
- The price is what the endpoint asked for the call shown, with an empty JSON body for `POST`. Many APIs change the price with the input.
- "Up to" means that the payment scheme is `upto`: the server may charge less than this ceiling.
- Prices are printed only for the tokens in `data/assets.toml`, whose decimals we read from the contracts.
- A facilitator is tested with `GET /supported` only. We do not test that it verifies or settles a payment.
- An entry named "X by Y" is served by Y. We did not check the agreement between the two companies.
- SDKs and tools are looked up on GitHub: license, archived or not, last push. Nothing is installed or run.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and `AGENTS.md`, then open a pull request that adds one file under `entries/`. Entries by the maintainer are tagged "(maintainer)". No sponsors and no affiliate links.
