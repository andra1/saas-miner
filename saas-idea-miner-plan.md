# SaaS Idea Miner — Claude Code Implementation Plan

## Goal

Build a Python CLI pipeline that finds profitable SaaS opportunities by mining negative reviews of existing paid apps. The output is a ranked list of SaaS ideas with extracted pain points, market signals, and opportunity scores.

## High-Level Architecture

```
[Seed Discovery] → [Review Collection] → [Pain Point Extraction (Claude API)] → [Opportunity Scoring] → [Output Report]
```

Each stage writes to a shared SQLite database so runs are resumable and incremental.

---

## Project Structure

```
saas-idea-miner/
├── pyproject.toml
├── .env                    # ANTHROPIC_API_KEY, REDDIT_CLIENT_ID, REDDIT_SECRET
├── config.yaml             # verticals, subreddits, scoring weights
├── src/
│   ├── __init__.py
│   ├── cli.py              # click CLI entrypoint
│   ├── db.py               # SQLite schema + helpers
│   ├── seeds.py            # Stage 1: seed list generation
│   ├── reviews.py          # Stage 2: review collection
│   ├── extraction.py       # Stage 3: Claude API pain point extraction
│   ├── scoring.py          # Stage 4: opportunity scoring + ranking
│   └── report.py           # Stage 5: output generation
├── data/
│   └── pipeline.db         # SQLite database (gitignored)
└── output/
    └── (generated reports)
```

---

## Database Schema (db.py)

Use SQLite via `sqlite3` stdlib. Create these tables:

```sql
CREATE TABLE IF NOT EXISTS apps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    source TEXT NOT NULL,           -- 'appstore', 'g2', 'reddit_mention'
    source_id TEXT,                 -- app store ID, URL, etc.
    category TEXT,
    price_model TEXT,               -- 'paid', 'freemium', 'subscription'
    estimated_revenue_rank INTEGER, -- relative rank within category if available
    url TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source, source_id)
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id INTEGER REFERENCES apps(id),
    source TEXT NOT NULL,           -- 'appstore', 'reddit', 'g2'
    rating INTEGER,                 -- 1-5 if available, NULL for reddit
    text TEXT NOT NULL,
    author TEXT,
    date TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pain_points (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id INTEGER REFERENCES apps(id),
    complaint TEXT NOT NULL,        -- specific pain point description
    frequency_score REAL,           -- 0-1, from Claude extraction
    severity_score REAL,            -- 0-1, from Claude extraction
    is_workflow_blocker BOOLEAN,
    user_quote TEXT,                -- representative quote
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id INTEGER REFERENCES apps(id),
    opportunity_score REAL,
    review_volume INTEGER,
    avg_severity REAL,
    willingness_to_pay_signal REAL,
    build_complexity_estimate TEXT, -- 'low', 'medium', 'high' from Claude
    summary TEXT,                   -- Claude-generated 2-sentence pitch
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

## Stage 1: Seed Discovery (seeds.py)

### App Store Scraping

Use `app_store_scraper` (pip install app-store-scraper).

```python
# For each category in config.yaml, pull top paid/grossing apps
# Categories to start with: Business, Productivity, Finance, Education, Health & Fitness
# Store: app name, app ID, category, price model, URL
```

Target: top 50 paid/subscription apps per category.

### Reddit Discovery

Use `praw` (Reddit API).

Search these patterns across configured subreddits:
- `"switched from {app}" OR "alternative to {app}" OR "{app} sucks" OR "hate {app}" OR "leaving {app}"`
- Also do broader discovery searches: `"looking for alternative" OR "worst software" OR "overpriced app"` in subreddits like r/SaaS, r/smallbusiness, r/Entrepreneur, r/startups, r/sysadmin, r/webdev

Extract app names mentioned in complaint threads → add to apps table with source='reddit_mention'.

### Config (config.yaml)

```yaml
verticals:
  - name: "business_tools"
    appstore_categories: ["Business", "Productivity"]
    subreddits: ["SaaS", "smallbusiness", "Entrepreneur", "startups"]
    keywords: ["CRM", "invoicing", "project management", "scheduling"]
  - name: "fintech"
    appstore_categories: ["Finance"]
    subreddits: ["fintech", "personalfinance", "smallbusiness"]
    keywords: ["payments", "accounting", "expense tracking", "banking"]
  - name: "education"
    appstore_categories: ["Education"]
    subreddits: ["edtech", "teachers", "elearning"]
    keywords: ["LMS", "tutoring", "course", "classroom"]

scoring_weights:
  review_volume: 0.25
  avg_severity: 0.35
  willingness_to_pay: 0.25
  build_complexity_penalty: 0.15

min_reviews_threshold: 10
```

---

## Stage 2: Review Collection (reviews.py)

For each app in the `apps` table:

### App Store Reviews
Use `app_store_scraper` to pull reviews. Filter to **1-2 star reviews only**. Pull up to 200 per app. Store in `reviews` table.

### Reddit Reviews
Use PRAW to search `"{app_name}"` in relevant subreddits. Pull comment bodies from threads where the app is discussed negatively (heuristic: look for threads with negative signal words in title or top comments). Store in `reviews` table with `rating=NULL`.

### Rate Limiting
- App Store: add 2-second delays between apps
- Reddit: respect PRAW's built-in rate limiting
- Track which apps have already been scraped (skip on re-run)

---

## Stage 3: Pain Point Extraction (extraction.py)

Use the **Anthropic Python SDK** (`anthropic` package) with `claude-sonnet-4-20250514`.

### Batch Processing

Group reviews by app_id. For each app with >= `min_reviews_threshold` reviews, send a batch to Claude:

```python
EXTRACTION_PROMPT = """You are analyzing negative reviews of a SaaS/app product to identify business opportunities.

Product: {app_name}
Category: {category}

Here are {n} negative reviews:

{reviews_text}

Analyze these reviews and extract pain points. Return ONLY valid JSON, no markdown:

{{
  "pain_points": [
    {{
      "complaint": "Specific, actionable description of the problem",
      "frequency_score": 0.0-1.0,
      "severity_score": 0.0-1.0,
      "is_workflow_blocker": true/false,
      "representative_quote": "Short quote from a review illustrating this"
    }}
  ],
  "build_complexity_estimate": "low|medium|high",
  "build_complexity_reasoning": "Why this complexity level",
  "opportunity_summary": "2-sentence pitch for a product that solves the top complaints"
}}

Rules:
- Extract 3-7 pain points, ranked by frequency
- frequency_score: what fraction of reviews mention this issue
- severity_score: how much this blocks users from getting value
- is_workflow_blocker: true if users literally cannot complete their core task
- Deduplicate similar complaints into one pain point
- Ignore complaints about price alone — focus on product/UX gaps
"""
```

### Implementation Notes

- Use `anthropic.Anthropic()` client, model `claude-sonnet-4-20250514`
- Chunk reviews into batches of ~30 per API call (stay within context window)
- If an app has >100 reviews, sample 100 randomly but weight toward more recent
- Parse JSON response, store each pain point in `pain_points` table
- Store build_complexity and opportunity_summary in `opportunities` table
- Add retry logic with exponential backoff for API errors
- Log token usage for cost tracking

---

## Stage 4: Opportunity Scoring (scoring.py)

For each app, compute:

```python
def score_opportunity(app_id, weights, db):
    pain_points = get_pain_points(app_id, db)
    reviews = get_reviews(app_id, db)
    app = get_app(app_id, db)

    review_volume = len(reviews)
    review_volume_norm = min(review_volume / 500, 1.0)  # normalize to 0-1

    avg_severity = mean([pp.severity_score for pp in pain_points])

    # WTP signal: app is paid/subscription AND still has users complaining
    # (they pay AND are unhappy = strong signal)
    wtp_signal = 1.0 if app.price_model == 'subscription' else (
        0.7 if app.price_model == 'paid' else 0.3
    )

    complexity_penalty = {'low': 0.1, 'medium': 0.5, 'high': 0.9}.get(
        app.build_complexity_estimate, 0.5
    )

    score = (
        weights['review_volume'] * review_volume_norm +
        weights['avg_severity'] * avg_severity +
        weights['willingness_to_pay'] * wtp_signal -
        weights['build_complexity_penalty'] * complexity_penalty
    )
    return score
```

Rank all apps by score. Store in `opportunities` table.

---

## Stage 5: Report Generation (report.py)

Generate two outputs:

### 1. Console Summary (default)
Top 20 opportunities, printed as a table:
```
Rank | App Name | Category | Score | Top Complaint | Complexity | Pitch
```

### 2. Detailed Markdown Report (--report flag)
For each top-20 opportunity:
- App name, category, source links
- Opportunity score breakdown
- All extracted pain points with severity/frequency
- Representative user quotes
- Build complexity assessment
- 2-sentence product pitch
- Number of negative reviews analyzed

Save to `output/report_{timestamp}.md`.

---

## CLI Interface (cli.py)

Use `click` for the CLI:

```
saas-miner seed [--vertical business_tools] [--limit 50]
saas-miner collect [--app-id 123] [--all]
saas-miner extract [--app-id 123] [--all]
saas-miner score
saas-miner report [--top 20] [--format md]
saas-miner run [--vertical business_tools]   # runs full pipeline
```

Each command is idempotent — safe to re-run. Use `--force` to overwrite existing data.

---

## Dependencies (pyproject.toml)

```toml
[project]
name = "saas-idea-miner"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "anthropic>=0.40.0",
    "click>=8.0",
    "praw>=7.0",
    "app-store-scraper>=0.3.5",
    "pyyaml>=6.0",
    "tabulate>=0.9",
    "python-dotenv>=1.0",
]
```

---

## Environment Variables (.env)

```
ANTHROPIC_API_KEY=sk-ant-...
REDDIT_CLIENT_ID=...
REDDIT_CLIENT_SECRET=...
REDDIT_USER_AGENT=saas-idea-miner/0.1
```

---

## Implementation Order

Build and test in this order:
1. `db.py` — schema creation, helper functions
2. `config.yaml` — start with one vertical (business_tools)
3. `seeds.py` — App Store seeding first, then Reddit
4. `reviews.py` — App Store review collection first, then Reddit
5. `extraction.py` — Claude API integration + JSON parsing
6. `scoring.py` — scoring formula
7. `report.py` — console output first, then markdown
8. `cli.py` — wire it all together

Test each stage independently before chaining. The SQLite DB makes this easy — you can inspect state between stages.

---

## Error Handling Priorities

- All API calls (App Store, Reddit, Claude) need retry with exponential backoff
- JSON parsing from Claude should have a fallback: if parsing fails, log the raw response and skip that app
- Reddit API may return 429s — respect rate limits, add sleep
- App Store scraper may fail for some apps — log and continue
- Never crash the full pipeline on a single-app failure

---

## Cost Estimate

With Sonnet, ~30 reviews per app at ~500 tokens input + ~500 tokens output:
- 200 apps × ~1000 tokens = ~200K tokens
- At Sonnet pricing this is a few dollars per full pipeline run
- Log actual usage in extraction.py for monitoring
