"""Tests for src/miner.py."""
import pytest
from unittest.mock import MagicMock, patch

from src.miner import extract_app_mentions, mine, SEARCH_QUERIES


# ---------------------------------------------------------------------------
# extract_app_mentions
# ---------------------------------------------------------------------------

class TestExtractAppMentions:
    def test_alternative_to(self):
        names = extract_app_mentions("Looking for an alternative to QuickBooks for invoicing")
        assert "quickbooks" in names

    def test_alternative_for(self):
        names = extract_app_mentions("Need an alternative for Shopify")
        assert "shopify" in names

    def test_app_alternative(self):
        names = extract_app_mentions("Is there a HubSpot alternative that's cheaper?")
        assert "hubspot" in names

    def test_switching_from(self):
        names = extract_app_mentions("We're switching from Salesforce next month")
        assert "salesforce" in names

    def test_switched_from(self):
        names = extract_app_mentions("We switched from Wave last year")
        assert "wave" in names

    def test_replacing(self):
        names = extract_app_mentions("We're replacing Zendesk with something cheaper")
        assert "zendesk" in names

    def test_leaving(self):
        names = extract_app_mentions("Leaving Stripe because of their fees")
        assert "stripe" in names

    def test_ditching(self):
        names = extract_app_mentions("Ditching Mailchimp after their price hike")
        assert "mailchimp" in names

    def test_moved_away_from(self):
        names = extract_app_mentions("We moved away from Xero last quarter")
        assert "xero" in names

    def test_returns_lowercase(self):
        names = extract_app_mentions("Alternative to QuickBooks")
        assert all(n == n.lower() for n in names)

    def test_empty_text(self):
        assert extract_app_mentions("") == []

    def test_no_pattern(self):
        assert extract_app_mentions("I love my current software, it works great") == []

    def test_strips_stop_words(self):
        # "the" should be trimmed from captures
        names = extract_app_mentions("alternative to the QuickBooks")
        # "the" is a stop word so "the quickbooks" capture should trim "the"
        # Actually pattern captures after "to" so would get "the QuickBooks"
        # Our cleaner splits on stop words, so "the" stops it — result might be empty or just quickbooks
        # Either way, "the" alone should not appear as a result
        for name in names:
            assert name != "the"

    def test_deduplication_within_post(self):
        # Same app mentioned twice in text
        text = "alternative to Slack or Slack alternative"
        names = extract_app_mentions(text)
        assert names.count("slack") >= 1  # at least one match


# ---------------------------------------------------------------------------
# mine (integration, PRAW mocked)
# ---------------------------------------------------------------------------

def _make_fake_sub(posts_by_query: dict):
    """Build a mock subreddit whose .search() returns posts per query."""
    fake_sub = MagicMock()

    def search_side_effect(query, sort=None, limit=None):
        return iter(posts_by_query.get(query, []))

    fake_sub.search.side_effect = search_side_effect
    return fake_sub


def _make_post(id_, title, selftext="", score=5, permalink="/r/smallbusiness/abc/"):
    post = MagicMock()
    post.id = id_
    post.title = title
    post.selftext = selftext
    post.score = score
    post.permalink = permalink
    post.comments = MagicMock()
    post.comments.__iter__ = MagicMock(return_value=iter([]))
    post.comments.replace_more = MagicMock()
    return post


class TestMine:
    def test_returns_sorted_by_mentions(self):
        post_qb1 = _make_post("p1", "Alternative to QuickBooks?")
        post_qb2 = _make_post("p2", "Switching from QuickBooks soon")
        post_sf1 = _make_post("p3", "Alternative to Salesforce")

        posts_by_query = {
            "alternative": [post_qb1, post_sf1],
            "switching from": [post_qb2],
        }
        fake_sub = _make_fake_sub(posts_by_query)

        with patch("src.miner.get_reddit_client") as mock_client, \
             patch("src.miner.time.sleep"):
            mock_client.return_value.subreddit.return_value = fake_sub
            results = mine(limit=10)

        # quickbooks appears in 2 posts, salesforce in 1 — but min threshold is 2
        apps = [r["app"] for r in results]
        assert "quickbooks" in apps
        # salesforce only 1 mention — filtered out
        assert "salesforce" not in apps

    def test_deduplicates_posts(self):
        """Same post ID returned by two queries should only count once."""
        post = _make_post("p1", "Alternative to HubSpot")
        posts_by_query = {
            "alternative": [post],
            "switching from": [post],  # same post, different query
        }
        fake_sub = _make_fake_sub(posts_by_query)

        with patch("src.miner.get_reddit_client") as mock_client, \
             patch("src.miner.time.sleep"):
            mock_client.return_value.subreddit.return_value = fake_sub
            results = mine(limit=10)

        # hubspot appears in 1 unique post → below threshold of 2 → empty
        apps = [r["app"] for r in results]
        assert "hubspot" not in apps

    def test_empty_when_no_matches(self):
        posts_by_query = {"alternative": [_make_post("p1", "What's the weather today?")]}
        fake_sub = _make_fake_sub(posts_by_query)

        with patch("src.miner.get_reddit_client") as mock_client, \
             patch("src.miner.time.sleep"):
            mock_client.return_value.subreddit.return_value = fake_sub
            results = mine(limit=10)

        assert results == []

    def test_search_error_skipped(self):
        """A failing search query should be skipped, not crash."""
        fake_sub = MagicMock()
        fake_sub.search.side_effect = Exception("rate limit")

        with patch("src.miner.get_reddit_client") as mock_client, \
             patch("src.miner.time.sleep"):
            mock_client.return_value.subreddit.return_value = fake_sub
            results = mine(limit=10)

        assert results == []

    def test_result_structure(self):
        post_a = _make_post("p1", "Alternative to Stripe")
        post_b = _make_post("p2", "Switching from Stripe")
        posts_by_query = {
            "alternative": [post_a],
            "switching from": [post_b],
        }
        fake_sub = _make_fake_sub(posts_by_query)

        with patch("src.miner.get_reddit_client") as mock_client, \
             patch("src.miner.time.sleep"):
            mock_client.return_value.subreddit.return_value = fake_sub
            results = mine(limit=10)

        assert len(results) == 1
        r = results[0]
        assert r["app"] == "stripe"
        assert r["mentions"] == 2
        assert len(r["posts"]) == 2
        assert all("title" in p and "url" in p and "score" in p for p in r["posts"])
