# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SaaS Idea Miner is a Python CLI pipeline that finds profitable SaaS opportunities by mining negative reviews of existing paid apps. It uses a 5-stage pipeline: Seed Discovery → Review Collection → Pain Point Extraction (Claude API) → Opportunity Scoring → Output Report. Each stage writes to a shared SQLite database (`data/pipeline.db`) for resumable, incremental runs.

## Build & Run Commands

```bash
# Install dependencies
pip install -e .

# Run full pipeline for a vertical
saas-miner run --vertical business_tools

# Run individual stages
saas-miner seed --vertical business_tools --limit 50
saas-miner collect --all
saas-miner extract --all
saas-miner score
saas-miner report --top 20 --format md
```

All CLI commands are idempotent. Use `--force` to overwrite existing data.

## Environment Setup

Requires a `.env` file with:
- `ANTHROPIC_API_KEY` — for Claude API (pain point extraction)
- `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT` — for Reddit API (PRAW)

## Architecture

The pipeline is in `src/` with one module per stage:

| Module | Stage | Purpose |
|---|---|---|
| `db.py` | - | SQLite schema + helpers. All stages share `data/pipeline.db` |
| `seeds.py` | 1 | Discovers apps via App Store scraper (`app-store-scraper`) and Reddit (`praw`) |
| `reviews.py` | 2 | Collects 1-2 star App Store reviews and negative Reddit threads |
| `extraction.py` | 3 | Sends review batches to Claude (`claude-sonnet-4-20250514`) for pain point extraction |
| `scoring.py` | 4 | Computes opportunity scores using configurable weights from `config.yaml` |
| `report.py` | 5 | Generates console table or detailed Markdown reports in `output/` |
| `cli.py` | - | Click CLI entrypoint wiring all stages |

### Key Database Tables
- `apps` — discovered apps with source/category/pricing
- `reviews` — negative reviews linked to apps
- `pain_points` — Claude-extracted complaints with frequency/severity scores
- `opportunities` — scored/ranked opportunities with build complexity and pitch

### Config
`config.yaml` defines verticals (app store categories + subreddits + keywords) and scoring weights.

## Key Conventions

- Claude API calls use `anthropic.Anthropic()` client with model `claude-sonnet-4-20250514`
- Reviews are batched ~30 per API call; apps with >100 reviews sample 100 weighted toward recent
- Claude responses must be parsed as JSON; log raw response and skip app on parse failure
- All external API calls (App Store, Reddit, Claude) must use retry with exponential backoff
- Rate limiting: 2-second delays between App Store apps; PRAW handles Reddit rate limits
- Pipeline must never crash on a single-app failure — log and continue
- Python >=3.11 required

## Implementation Order

Build/test stages in order: db.py → config.yaml → seeds.py → reviews.py → extraction.py → scoring.py → report.py → cli.py. Test each stage independently using the SQLite DB to inspect state between stages.
