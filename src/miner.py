"""Mine r/smallbusiness for apps people want alternatives to."""

import re
import time
import logging
import os
from collections import defaultdict

import praw
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

SUBREDDIT = "smallbusiness"

# Search queries that surface "I want an alternative" posts
SEARCH_QUERIES = [
    "alternative",
    "switching from",
    "looking to replace",
    "leaving",
    "moved away from",
    "ditching",
]

# Patterns to extract app names from text.
# Capture group is single-word only (no spaces) to avoid greedily pulling in
# surrounding words like "next month" or "because of".
_APP = r'([\w][\w\-\.&+]{0,20})'  # one word, possibly hyphenated/dotted
_ALT_PATTERNS = [
    re.compile(r'\balternatives?\s+(?:to|for)\s+' + _APP, re.I),
    re.compile(_APP + r'\s+alternatives?', re.I),
    re.compile(r'\bswitching?\s+(?:away\s+)?from\s+' + _APP, re.I),
    re.compile(r'\bswitched\s+(?:away\s+)?from\s+' + _APP, re.I),
    re.compile(r'\breplac(?:e|ing|ed)\s+' + _APP, re.I),
    re.compile(r'\bleav(?:e|ing|left)\s+' + _APP, re.I),
    re.compile(r'\bmov(?:e|ing|ed)\s+away\s+from\s+' + _APP, re.I),
    re.compile(r'\bditch(?:ing|ed)\s+' + _APP, re.I),
    re.compile(r'\bdump(?:ing|ed)\s+' + _APP, re.I),
]

_STOP_WORDS = {
    'the', 'a', 'an', 'and', 'or', 'but', 'for', 'to', 'with', 'any',
    'some', 'this', 'that', 'these', 'those', 'my', 'our', 'your', 'their',
    'it', 'its', 'we', 'i', 'you', 'they', 'he', 'she', 'what', 'which',
    'who', 'how', 'why', 'when', 'where', 'if', 'is', 'are', 'was', 'were',
    'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did',
    'can', 'could', 'would', 'should', 'may', 'might', 'will', 'shall',
    'not', 'no', 'more', 'less', 'much', 'many', 'few', 'also', 'just',
    'really', 'very', 'so', 'then', 'now', 'still', 'already', 'currently',
    'looking', 'trying', 'using', 'use', 'used', 'something', 'anything',
    'everything', 'nothing', 'other', 'another', 'others', 'same', 'different',
    'better', 'cheaper', 'good', 'bad', 'new', 'old', 'free', 'paid',
}


def _clean_app_name(raw: str) -> str | None:
    """Strip trailing punctuation and reject stop words / too-short captures."""
    name = raw.strip().rstrip('.,!?;:/\\)')
    if not name or len(name) < 2 or len(name) > 35:
        return None
    if name.lower() in _STOP_WORDS:
        return None
    return name


def extract_app_mentions(text: str) -> list[str]:
    """Return lowercased app names mentioned as alternatives in text."""
    found = []
    for pattern in _ALT_PATTERNS:
        for match in pattern.finditer(text):
            name = _clean_app_name(match.group(1))
            if name:
                found.append(name.lower())
    return found


def get_reddit_client() -> praw.Reddit:
    return praw.Reddit(
        client_id=os.environ["REDDIT_CLIENT_ID"],
        client_secret=os.environ["REDDIT_CLIENT_SECRET"],
        user_agent=os.environ.get("REDDIT_USER_AGENT", "saas-miner/0.1"),
    )


def mine(limit: int = 500) -> list[dict]:
    """Search r/smallbusiness for apps people want alternatives to.

    Returns a list sorted by mention count:
        [{"app": str, "mentions": int, "posts": [{"title", "url", "score"}]}]
    """
    reddit = get_reddit_client()
    sub = reddit.subreddit(SUBREDDIT)

    # app_name -> {count, posts}
    app_data: dict[str, dict] = defaultdict(lambda: {"count": 0, "posts": []})
    seen_post_ids: set[str] = set()

    for query in SEARCH_QUERIES:
        logger.info("Searching r/%s for: %r", SUBREDDIT, query)
        try:
            for post in sub.search(query, sort="relevance", limit=limit):
                if post.id in seen_post_ids:
                    continue
                seen_post_ids.add(post.id)

                text = f"{post.title}\n{post.selftext}"
                mentions = extract_app_mentions(text)

                # Scan top-level comments (no more-comments expansion to stay fast)
                post.comments.replace_more(limit=0)
                for comment in post.comments[:20]:
                    if hasattr(comment, "body"):
                        mentions.extend(extract_app_mentions(comment.body))

                post_info = {
                    "title": post.title,
                    "url": f"https://reddit.com{post.permalink}",
                    "score": post.score,
                }
                for app_name in set(mentions):  # dedupe within a single post
                    app_data[app_name]["count"] += 1
                    app_data[app_name]["posts"].append(post_info)

            time.sleep(1)  # be polite between queries
        except Exception as e:
            logger.warning("Search failed for %r: %s", query, e)

    results = [
        {"app": app, "mentions": data["count"], "posts": data["posts"]}
        for app, data in app_data.items()
        if data["count"] >= 2  # filter one-off noise
    ]
    results.sort(key=lambda x: x["mentions"], reverse=True)
    return results
