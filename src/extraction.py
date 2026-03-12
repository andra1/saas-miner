import json
import logging
import random
import time
import anthropic
from src.db import get_app, list_apps, get_reviews_for_app, get_pain_points_for_app, insert_pain_point, insert_opportunity

logger = logging.getLogger(__name__)

MODEL = "claude-sonnet-4-20250514"
BATCH_SIZE = 30
MAX_RETRIES = 3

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


def build_extraction_prompt(app_name, category, reviews):
    reviews_text = "\n\n".join(
        f"[Rating: {r.get('rating', 'N/A')}] {r['text']}" for r in reviews
    )
    return EXTRACTION_PROMPT.format(
        app_name=app_name,
        category=category,
        n=len(reviews),
        reviews_text=reviews_text,
    )


def parse_extraction_response(text):
    try:
        data = json.loads(text)
        pain_points = data["pain_points"]
        complexity = data["build_complexity_estimate"]
        summary = data["opportunity_summary"]
        return pain_points, complexity, summary
    except (json.JSONDecodeError, KeyError):
        logger.error(f"Failed to parse extraction response: {text[:200]}")
        return None


def _sample_reviews(reviews, max_count=100):
    if len(reviews) <= max_count:
        return reviews
    weights = [i + 1 for i in range(len(reviews))]
    indices = list(range(len(reviews)))
    sampled_indices = set()
    while len(sampled_indices) < max_count:
        chosen = random.choices(indices, weights=weights, k=max_count - len(sampled_indices))
        sampled_indices.update(chosen)
    return [reviews[i] for i in sorted(sampled_indices)[:max_count]]


def extract_for_app(db, app_id, min_reviews=10):
    app = get_app(db, app_id)
    reviews = get_reviews_for_app(db, app_id)

    existing_points = get_pain_points_for_app(db, app_id)
    if existing_points:
        logger.info(f"App {app['name']}: already has {len(existing_points)} pain points, skipping")
        return False

    if len(reviews) < min_reviews:
        logger.info(f"App {app['name']}: only {len(reviews)} reviews, skipping (threshold: {min_reviews})")
        return False

    sampled = _sample_reviews(reviews, max_count=100)
    review_dicts = [{"text": r["text"], "rating": r["rating"]} for r in sampled]

    all_pain_points = []
    complexity = "medium"
    summary = ""
    client = anthropic.Anthropic()

    for i in range(0, len(review_dicts), BATCH_SIZE):
        batch = review_dicts[i:i + BATCH_SIZE]
        prompt = build_extraction_prompt(app["name"], app["category"], batch)

        for attempt in range(MAX_RETRIES):
            try:
                message = client.messages.create(
                    model=MODEL,
                    max_tokens=2000,
                    messages=[{"role": "user", "content": prompt}],
                )
                response_text = message.content[0].text
                logger.info(f"Tokens used: input={message.usage.input_tokens}, output={message.usage.output_tokens}")

                result = parse_extraction_response(response_text)
                if result is None:
                    logger.warning(f"Malformed response for {app['name']}, batch {i}")
                    break

                batch_points, complexity, summary = result
                all_pain_points.extend(batch_points)
                break
            except Exception:
                wait = 2 ** (attempt + 1)
                logger.exception(f"API error for {app['name']}, retry in {wait}s")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(wait)
                else:
                    return False

    if not all_pain_points:
        return False

    for pp in all_pain_points:
        insert_pain_point(
            db,
            app_id=app_id,
            complaint=pp["complaint"],
            frequency_score=pp["frequency_score"],
            severity_score=pp["severity_score"],
            is_workflow_blocker=pp.get("is_workflow_blocker", False),
            user_quote=pp.get("representative_quote", ""),
        )

    avg_severity = sum(pp["severity_score"] for pp in all_pain_points) / len(all_pain_points)
    insert_opportunity(
        db,
        app_id=app_id,
        opportunity_score=0.0,
        review_volume=len(reviews),
        avg_severity=avg_severity,
        willingness_to_pay_signal=0.0,
        build_complexity_estimate=complexity,
        summary=summary,
    )
    return True


def run_extract_stage(db, config, app_id=None):
    min_reviews = config.get("min_reviews_threshold", 10)
    count = 0
    if app_id:
        apps = [get_app(db, app_id)]
    else:
        apps = list_apps(db)

    for app in apps:
        if extract_for_app(db, app["id"], min_reviews=min_reviews):
            count += 1
    return count
