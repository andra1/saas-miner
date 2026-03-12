import time
import logging
from datetime import datetime, timezone
import praw
from app_store_scraper import AppStore
from src.db import insert_review, get_reviews_for_app, get_app, list_apps

logger = logging.getLogger(__name__)


def collect_appstore_reviews(db, app_id, source_id, max_reviews=200):
    existing = get_reviews_for_app(db, app_id)
    if any(r["source"] == "appstore" for r in existing):
        logger.info(f"App {app_id} already has App Store reviews, skipping")
        return 0

    count = 0
    try:
        store = AppStore(country="us", app_name="", app_id=source_id)
        reviews = store.review(num=max_reviews)
        for r in reviews:
            if r.get("rating", 5) <= 2:
                insert_review(
                    db,
                    app_id=app_id,
                    source="appstore",
                    rating=r["rating"],
                    text=r["review"],
                    author=r.get("userName", ""),
                    date=str(r.get("date", "")),
                )
                count += 1
        time.sleep(2)
    except Exception:
        logger.exception(f"Failed to collect App Store reviews for app {app_id}")
    return count


def collect_reddit_reviews(db, app_id, app_name, subreddits):
    existing = get_reviews_for_app(db, app_id)
    if any(r["source"] == "reddit" for r in existing):
        logger.info(f"App {app_id} already has Reddit reviews, skipping")
        return 0

    count = 0
    try:
        reddit = praw.Reddit()
        for subreddit_name in subreddits:
            subreddit = reddit.subreddit(subreddit_name)
            try:
                for submission in subreddit.search(f'"{app_name}"', limit=20, sort="relevance"):
                    for comment in submission.comments.list():
                        if hasattr(comment, "body") and app_name.lower() in comment.body.lower():
                            author_name = getattr(comment.author, "name", "") if comment.author else ""
                            date_str = datetime.fromtimestamp(comment.created_utc, tz=timezone.utc).strftime("%Y-%m-%d") if hasattr(comment, "created_utc") else ""
                            insert_review(
                                db,
                                app_id=app_id,
                                source="reddit",
                                rating=None,
                                text=comment.body,
                                author=author_name,
                                date=date_str,
                            )
                            count += 1
            except Exception:
                logger.exception(f"Failed searching r/{subreddit_name} for {app_name}")
    except Exception:
        logger.exception("Failed to connect to Reddit API")
    return count


def run_collect_stage(db, config, app_id=None):
    total = 0
    if app_id:
        apps = [get_app(db, app_id)]
    else:
        apps = list_apps(db)

    all_subreddits = []
    for v in config.get("verticals", []):
        all_subreddits.extend(v.get("subreddits", []))
    all_subreddits = list(set(all_subreddits))

    for app in apps:
        if app["source"] == "appstore" and app["source_id"]:
            total += collect_appstore_reviews(db, app["id"], app["source_id"])
        total += collect_reddit_reviews(db, app["id"], app["name"], all_subreddits)
    return total
