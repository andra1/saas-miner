import time
import re
import logging
import praw
from app_store_scraper import AppStore
from src.db import insert_app

logger = logging.getLogger(__name__)

COMPLAINT_PATTERNS = [
    '"alternative to" OR "switched from" OR "hate" OR "leaving" OR "sucks"',
    '"looking for alternative" OR "worst software" OR "overpriced app"',
]

APP_NAME_RE = re.compile(r"\b(?:alternative to|switched from|leaving|hate)\s+([A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+)?)", re.IGNORECASE)


def seed_from_appstore(db, vertical, limit=50):
    count = 0
    for category in vertical["appstore_categories"]:
        try:
            store = AppStore(country="us", app_name="", app_id="")
            results = store.search(category, num=limit)
            for app in results:
                result = insert_app(
                    db,
                    name=app.app_name,
                    source="appstore",
                    source_id=str(app.app_id),
                    category=category,
                    price_model="paid",
                    url=getattr(app, "url", ""),
                )
                if result is not None:
                    count += 1
            time.sleep(2)
        except Exception:
            logger.exception(f"Failed to scrape App Store category: {category}")
    return count


def seed_from_reddit(db, vertical):
    count = 0
    try:
        reddit = praw.Reddit()
        for subreddit_name in vertical["subreddits"]:
            subreddit = reddit.subreddit(subreddit_name)
            for pattern in COMPLAINT_PATTERNS:
                try:
                    for submission in subreddit.search(pattern, limit=50, sort="relevance"):
                        app_names = extract_app_names(submission.title, vertical.get("keywords", []))
                        for name in app_names:
                            result = insert_app(
                                db,
                                name=name,
                                source="reddit_mention",
                                source_id=submission.id,
                                category=vertical["name"],
                                price_model="unknown",
                                url=submission.url,
                            )
                            if result is not None:
                                count += 1
                except Exception:
                    logger.exception(f"Failed searching r/{subreddit_name} for pattern")
    except Exception:
        logger.exception("Failed to connect to Reddit API")
    return count


def extract_app_names(title, keywords):
    names = []
    match = APP_NAME_RE.search(title)
    if match:
        names.append(match.group(1).strip())
    return names


def run_seed_stage(db, config, vertical_name=None, limit=50):
    total = 0
    for vertical in config["verticals"]:
        if vertical_name and vertical["name"] != vertical_name:
            continue
        appstore_count = seed_from_appstore(db, vertical, limit=limit)
        reddit_count = seed_from_reddit(db, vertical)
        total += appstore_count + reddit_count
        logger.info(f"Vertical {vertical['name']}: {appstore_count} appstore + {reddit_count} reddit apps")
    return total
