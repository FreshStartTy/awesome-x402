# Contributing

The steps and the template are in [AGENTS.md](AGENTS.md). This page is the selection policy.

## Selection criteria

- **Service:** an API that answers an unpaid call with a valid x402 v2 or MPP payment request, on its own domain, with public docs.
- **Facilitator:** `GET /supported` lists an x402 v2 payment kind.
- **SDK or tool:** a public GitHub repository with a license, not archived, that implements x402 or MPP.
- The blurb says what it does, in your own words.

Not accepted: tokens, presales, airdrops, trading, investment, gambling or adult services; shorteners, tunnels and preview hosts; the same API under a new name; marketing blurbs; more than three entries per maker per week.

We ask for no star, badge or link back, and we take no sponsors, affiliate links or paid placement.

## Review

- A correct one-file PR passes `pr.yml` and is merged within 48 hours, with a merge commit, never squashed.
- A red PR gets one comment with the fix and is closed after 7 days without an update.
- After the merge, `render.yml` rebuilds the generated files.
- A weekly job calls every endpoint and updates one "Endpoint health" issue. The rules and states are in [docs/how-entries-are-checked.md](docs/how-entries-are-checked.md).

## Maintainer setup (once)

```sh
gh api -X PUT repos/NHTanvir/awesome-x402/actions/permissions/fork-pr-contributor-approval \
  -f approval_policy=first_time_contributors_new_to_github
gh repo edit NHTanvir/awesome-x402 --add-topic awesome,awesome-list,x402,http-402,agentic-payments,ai-payments,ai-agents,agentic-commerce \
  --add-topic micropayments,api-monetization,stablecoin-payments,usdc,machine-payments,mpp,mcp \
  --description "awesome-x402 is a curated, CI-checked list of x402 paid APIs, facilitators and SDKs for AI agent payments. Every endpoint must return a valid HTTP 402."
```

The first command lets `pr.yml` run on most first-time contributors' PRs without a click. The second is needed because awesome-lint fails without a description and the topics `awesome` and `awesome-list`. Merge only when `pr.yml` is green. Do not make it a required check, because `render.yml` pushes the generated files straight to `develop`.

## Development

```sh
uv sync
uv run ruff check . && uv run mypy && uv run pytest
uv run python scripts/validate.py
GITHUB_TOKEN=$(gh auth token) uv run python scripts/health.py
uv run python scripts/render.py
```

Edit the prose in `data/readme_head.md`, `data/readme_tail.md` and `data/pages/`, never in `README.md` or `docs/`. When a specification changes, change `data/spec.toml`. A token gets a printed price after its decimals are added to `data/assets.toml`; read them from the contract.
