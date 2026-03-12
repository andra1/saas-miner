# SaaS Idea Miner — Design Spec

## Overview

Python CLI pipeline that mines negative reviews of paid apps to find SaaS opportunities. Five-stage pipeline with SQLite persistence for resumable runs.

## Architecture

```
[CLI (click)] → [seeds.py] → [reviews.py] → [extraction.py] → [scoring.py] → [report.py]
                     ↓              ↓              ↓               ↓              ↓
                 [db.py — shared SQLite database: data/pipeline.db]
```

Each stage reads/writes to SQLite tables. Stages are independently runnable and idempotent.

## Modules

### db.py
- Schema creation for 4 tables: `apps`, `reviews`, `pain_points`, `opportunities`
- CRUD helper functions for each table
- Connection factory using a path from config or default `data/pipeline.db`
- Uses `sqlite3` stdlib only

### seeds.py
- App Store discovery via `app-store-scraper`: top 50 paid/subscription apps per category
- Reddit discovery via `praw`: search complaint patterns in configured subreddits
- Extracts app names from Reddit threads → inserts with `source='reddit_mention'`
- Reads verticals/subreddits/keywords from `config.yaml`

### reviews.py
- App Store: pulls up to 200 reviews per app, filtered to 1-2 stars
- Reddit: searches app name in relevant subreddits, stores negative comment bodies
- Rate limiting: 2s delay between App Store apps; PRAW built-in for Reddit
- Skips already-scraped apps on re-run (idempotent)

### extraction.py
- Groups reviews by `app_id`, batches ~30 reviews per Claude API call
- Apps with >100 reviews: sample 100, weighted toward recent
- Uses `anthropic.Anthropic()` with `claude-sonnet-4-20250514`
- Parses JSON response into `pain_points` and `opportunities` tables
- On JSON parse failure: logs raw response, skips app
- Retry with exponential backoff on API errors
- Logs token usage for cost tracking

### scoring.py
- Pure computation: reads `pain_points`, `reviews`, `apps` tables
- Computes `opportunity_score` using configurable weights from `config.yaml`
- Factors: review_volume (normalized), avg_severity, willingness_to_pay signal, build_complexity penalty
- Updates `opportunities` table with scores

### report.py
- Console: top-N table via `tabulate` (rank, app, category, score, top complaint, complexity, pitch)
- Markdown: detailed report per opportunity saved to `output/report_{timestamp}.md`

### cli.py
- Click CLI with commands: `seed`, `collect`, `extract`, `score`, `report`, `run`
- Each command is idempotent; `--force` flag to overwrite
- `run` executes full pipeline for a vertical

## Configuration

`config.yaml` defines:
- Verticals: name, appstore_categories, subreddits, keywords
- Scoring weights: review_volume (0.25), avg_severity (0.35), willingness_to_pay (0.25), build_complexity_penalty (0.15)
- `min_reviews_threshold`: 10

## Testing Strategy

**Approach A: Module-by-module with co-located tests.**

### Test structure
```
tests/
├── conftest.py          # In-memory SQLite, data factories
├── test_db.py           # Schema, CRUD helpers
├── test_seeds.py        # Mocked app-store-scraper + PRAW
├── test_reviews.py      # Mocked review collection
├── test_extraction.py   # Mocked Claude API, JSON parse errors
├── test_scoring.py      # Pure logic with DB fixtures
├── test_report.py       # Output format verification
└── test_cli.py          # Click CliRunner integration
```

### Key decisions
- **In-memory SQLite** (`:memory:`) for all tests — fast, isolated
- **Fixture factories** in `conftest.py` for apps, reviews, pain points, opportunities
- **Mock Claude responses**: valid JSON fixture + malformed fixture for error paths
- **Click CliRunner** for CLI integration tests
- **No real API calls** in any test — all external services mocked
- **pytest** as test runner with `unittest.mock` for patching

### What each test file covers
- `test_db.py`: table creation, insert/get/list helpers, unique constraints, foreign keys
- `test_seeds.py`: App Store seed parsing, Reddit thread extraction, deduplication
- `test_reviews.py`: review filtering (1-2 stars only), skip-already-scraped logic, rate limit behavior
- `test_extraction.py`: prompt construction, JSON parsing (valid + malformed), batching logic, retry behavior
- `test_scoring.py`: score computation correctness, edge cases (no pain points, missing data), weight application
- `test_report.py`: console table format, markdown file generation, correct data in output
- `test_cli.py`: command invocation, flag handling, `--force` behavior, `run` chains stages

## Review Strategy

After each module + test pair is built:
1. Run `pytest` to verify all tests pass
2. Code review subagent checks against this spec
3. Fix any issues before proceeding to next module

## Error Handling

- All external API calls: retry with exponential backoff
- Claude JSON parse failures: log raw response, skip app, continue pipeline
- App Store/Reddit failures on individual apps: log and continue
- Pipeline never crashes on single-app failure

## Dependencies

- `anthropic>=0.40.0`, `click>=8.0`, `praw>=7.0`, `app-store-scraper>=0.3.5`
- `pyyaml>=6.0`, `tabulate>=0.9`, `python-dotenv>=1.0`
- Dev: `pytest>=8.0`, `pytest-mock>=3.0`
- Python >=3.11
