# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SaaS Idea Miner is a Python CLI pipeline that finds profitable SaaS opportunities by mining negative reviews of existing paid apps. It uses a 5-stage pipeline: Seed Discovery → Review Collection → Pain Point Extraction (Claude API) → Opportunity Scoring → Output Report. Each stage writes to a shared SQLite database (`data/pipeline.db`) for resumable, incremental runs.

## Build & Run Commands

```bash
# Install dependencies (dev includes pytest)
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run a single test file or test
pytest tests/test_scoring.py -v
pytest tests/test_extraction.py::test_extract_for_app -v

# Run full pipeline for a vertical
saas-miner run --vertical business_tools

# Run individual stages
saas-miner seed --vertical business_tools --limit 50
saas-miner collect --app-id 123
saas-miner extract --app-id 123
saas-miner score
saas-miner report --top 20 --format md
```

All CLI commands are idempotent — stages skip apps that already have data.

## Environment Setup

Requires a `.env` file (see `.env.example`) with:
- `ANTHROPIC_API_KEY` — for Claude API (pain point extraction)
- `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT` — for Reddit API (PRAW)

## Architecture

The pipeline is in `src/` with one module per stage:

| Module | Stage | Purpose |
|---|---|---|
| `db.py` | - | SQLite schema + CRUD helpers. All DB access goes through this module |
| `seeds.py` | 1 | Discovers apps via App Store scraper (`app-store-scraper`) and Reddit (`praw`) |
| `reviews.py` | 2 | Collects 1-2 star App Store reviews and negative Reddit threads |
| `extraction.py` | 3 | Sends review batches to Claude (`claude-sonnet-4-20250514`) for pain point extraction |
| `scoring.py` | 4 | Computes opportunity scores using configurable weights from `config.yaml` |
| `report.py` | 5 | Generates console table or detailed Markdown reports in `output/` |
| `cli.py` | - | Click CLI entrypoint wiring all stages |

### Database Tables (SQLite)
- `apps` — discovered apps with source/category/pricing (UNIQUE on source+source_id)
- `reviews` — negative reviews linked to apps
- `pain_points` — Claude-extracted complaints with frequency/severity scores
- `opportunities` — scored/ranked opportunities with build complexity and pitch

### Config
`config.yaml` defines verticals (app store categories + subreddits + keywords) and scoring weights.

## Testing

Tests are in `tests/` using pytest with full mocking of external APIs:
- `tests/conftest.py` — shared fixtures: in-memory SQLite DB, sample app/review/pain point factories
- All external APIs (App Store, Reddit, Claude) are mocked — no credentials needed to run tests
- 38 tests covering all modules

## Key Conventions

- All database access goes through `src/db.py` helpers — no raw SQL in other modules
- Claude API uses `anthropic.Anthropic()` client with model `claude-sonnet-4-20250514`
- Reviews batched ~30 per API call; apps with >100 reviews sample 100 weighted toward recent (without replacement)
- Claude responses parsed as JSON; malformed responses logged and app skipped
- All external API calls use retry with exponential backoff
- Rate limiting: 2-second delays between App Store apps; PRAW handles Reddit rate limits
- Pipeline never crashes on single-app failure — log and continue
- Idempotency: stages skip apps that already have reviews/pain points
- Python >=3.11 required
