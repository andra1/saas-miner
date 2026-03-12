# SaaS Idea Miner

A CLI pipeline that finds profitable SaaS opportunities by mining negative reviews of existing paid apps. It discovers apps, collects their worst reviews, uses Claude to extract pain points, scores the opportunities, and outputs a ranked report.

## How It Works

```
Seed Discovery → Review Collection → Pain Point Extraction → Opportunity Scoring → Report
```

1. **Seed** — Discovers paid/subscription apps from the App Store and complaint threads on Reddit
2. **Collect** — Pulls 1-2 star App Store reviews and negative Reddit comments for each app
3. **Extract** — Sends review batches to Claude to identify pain points, severity, and build complexity
4. **Score** — Ranks opportunities using a weighted formula (review volume, severity, willingness-to-pay, build complexity)
5. **Report** — Outputs a ranked table to the console or a detailed Markdown file

Each stage writes to a shared SQLite database (`data/pipeline.db`), so runs are resumable and incremental.

## Prerequisites

- Python 3.11+
- An [Anthropic API key](https://console.anthropic.com/)
- A [Reddit API app](https://www.reddit.com/prefs/apps) (script type)

## Setup

```bash
# Clone and install
git clone https://github.com/andra1/saas-miner.git
cd saas-miner
pip install -e .

# Configure API keys
cp .env.example .env
# Edit .env with your keys:
#   ANTHROPIC_API_KEY=sk-ant-...
#   REDDIT_CLIENT_ID=...
#   REDDIT_CLIENT_SECRET=...
#   REDDIT_USER_AGENT=saas-idea-miner/0.1
```

## Usage

### Run the full pipeline

```bash
# All verticals
saas-miner run

# Single vertical
saas-miner run --vertical business_tools
```

### Run individual stages

```bash
# Stage 1: Discover apps
saas-miner seed --vertical business_tools --limit 50

# Stage 2: Collect negative reviews
saas-miner collect                  # all apps
saas-miner collect --app-id 42     # specific app

# Stage 3: Extract pain points (calls Claude API)
saas-miner extract                  # all apps
saas-miner extract --app-id 42    # specific app

# Stage 4: Score and rank
saas-miner score

# Stage 5: Generate report
saas-miner report                   # console table
saas-miner report --format md       # detailed Markdown file in output/
saas-miner report --top 10          # top 10 only
```

All commands are idempotent — re-running skips apps that already have data.

## Configuration

Edit `config.yaml` to customize verticals, subreddits, and scoring weights:

```yaml
verticals:
  - name: "business_tools"
    appstore_categories: ["Business", "Productivity"]
    subreddits: ["SaaS", "smallbusiness", "Entrepreneur", "startups"]
    keywords: ["CRM", "invoicing", "project management", "scheduling"]

scoring_weights:
  review_volume: 0.25
  avg_severity: 0.35
  willingness_to_pay: 0.25
  build_complexity_penalty: 0.15

min_reviews_threshold: 10
```

## Output

### Console (default)

```
+------+------------+------------+-------+-------------------+------------+-----------+
| Rank | App Name   | Category   | Score | Top Complaint     | Complexity | Pitch     |
+------+------------+------------+-------+-------------------+------------+-----------+
|    1 | BadCRM     | Business   |  0.82 | Crashes on mobile | low        | Build ... |
|    2 | SlowBooks  | Finance    |  0.71 | Sync never works  | medium     | Build ... |
+------+------------+------------+-------+-------------------+------------+-----------+
```

### Markdown report (`--format md`)

Saved to `output/report_YYYYMMDD_HHMMSS.md` with full details per opportunity: pain points, severity scores, user quotes, build complexity assessment, and a product pitch.

## Cost

The pipeline calls Claude (Sonnet) during the extraction stage. Estimated cost per full run:
- ~200 apps x ~1000 tokens each = ~200K tokens
- A few dollars at Sonnet pricing

Token usage is logged during extraction for monitoring.

## Development

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Run all tests (no API keys needed — all external calls are mocked)
pytest tests/ -v

# Run a specific test
pytest tests/test_scoring.py::test_score_opportunity_subscription -v
```
