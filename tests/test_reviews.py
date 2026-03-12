import pytest
from unittest.mock import MagicMock, patch
from src.reviews import collect_appstore_reviews, collect_reddit_reviews, run_collect_stage
from src.db import insert_app, get_reviews_for_app


@pytest.fixture
def app_in_db(db):
    return insert_app(db, name="BadApp", source="appstore", source_id="com.bad.app", category="Business", price_model="subscription", url="https://example.com")


def test_collect_appstore_reviews_filters_low_ratings(db, app_in_db):
    mock_reviews = [
        {"rating": 1, "review": "Terrible app", "userName": "u1", "date": "2024-01-01"},
        {"rating": 5, "review": "Love it", "userName": "u2", "date": "2024-01-02"},
        {"rating": 2, "review": "Buggy mess", "userName": "u3", "date": "2024-01-03"},
        {"rating": 3, "review": "It's okay", "userName": "u4", "date": "2024-01-04"},
    ]
    with patch("src.reviews.AppStore") as MockAppStore:
        instance = MockAppStore.return_value
        instance.review.return_value = mock_reviews
        count = collect_appstore_reviews(db, app_in_db, "com.bad.app")
    reviews = get_reviews_for_app(db, app_in_db)
    assert count == 2  # Only 1-star and 2-star
    assert all(r["rating"] <= 2 for r in reviews)


def test_collect_appstore_reviews_skips_already_collected(db, app_in_db):
    mock_reviews = [
        {"rating": 1, "review": "Bad", "userName": "u1", "date": "2024-01-01"},
    ]
    with patch("src.reviews.AppStore") as MockAppStore:
        instance = MockAppStore.return_value
        instance.review.return_value = mock_reviews
        collect_appstore_reviews(db, app_in_db, "com.bad.app")
        count = collect_appstore_reviews(db, app_in_db, "com.bad.app")
        assert count == 0


def test_collect_reddit_reviews(db, app_in_db):
    mock_comment = MagicMock()
    mock_comment.body = "BadApp is terrible, crashes all the time"
    mock_comment.author = MagicMock()
    mock_comment.author.name = "redditor1"
    mock_comment.created_utc = 1704067200

    mock_submission = MagicMock()
    mock_submission.title = "BadApp is the worst"
    mock_submission.comments.list.return_value = [mock_comment]

    with patch("src.reviews.praw.Reddit") as MockReddit:
        mock_subreddit = MagicMock()
        mock_subreddit.search.return_value = [mock_submission]
        MockReddit.return_value.subreddit.return_value = mock_subreddit

        count = collect_reddit_reviews(db, app_in_db, "BadApp", ["SaaS"])
        assert count >= 1

    reviews = get_reviews_for_app(db, app_in_db)
    assert any(r["source"] == "reddit" for r in reviews)


def test_run_collect_stage(db, app_in_db):
    with patch("src.reviews.collect_appstore_reviews", return_value=5) as mock_as, \
         patch("src.reviews.collect_reddit_reviews", return_value=3) as mock_rd:
        config = {"verticals": [{"name": "biz", "subreddits": ["SaaS"]}]}
        total = run_collect_stage(db, config, app_id=app_in_db)
        assert total == 8
