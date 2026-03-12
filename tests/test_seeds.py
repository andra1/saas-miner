import pytest
from unittest.mock import MagicMock, patch
from src.seeds import seed_from_appstore, seed_from_reddit, run_seed_stage


@pytest.fixture
def config():
    return {
        "verticals": [
            {
                "name": "business_tools",
                "appstore_categories": ["Business", "Productivity"],
                "subreddits": ["SaaS", "smallbusiness"],
                "keywords": ["CRM", "invoicing"],
            }
        ],
        "min_reviews_threshold": 10,
    }


@pytest.fixture
def mock_appstore_app():
    app = MagicMock()
    app.app_name = "SalesForce"
    app.app_id = "com.salesforce.chatter"
    app.url = "https://apps.apple.com/app/id123"
    return app


def test_seed_from_appstore_inserts_apps(db, config, mock_appstore_app):
    with patch("src.seeds.AppStore") as MockAppStore:
        instance = MockAppStore.return_value
        instance.search.return_value = [mock_appstore_app]
        count = seed_from_appstore(db, config["verticals"][0], limit=50)
        assert count >= 1
        from src.db import list_apps
        apps = list_apps(db, source="appstore")
        assert len(apps) >= 1
        assert apps[0]["name"] == "SalesForce"


def test_seed_from_appstore_skips_duplicates(db, config, mock_appstore_app):
    with patch("src.seeds.AppStore") as MockAppStore:
        instance = MockAppStore.return_value
        instance.search.return_value = [mock_appstore_app]
        seed_from_appstore(db, config["verticals"][0], limit=50)
        count = seed_from_appstore(db, config["verticals"][0], limit=50)
        assert count == 0


def test_seed_from_reddit_inserts_apps(db, config):
    mock_submission = MagicMock()
    mock_submission.title = "Looking for alternative to Asana for project management"
    mock_submission.id = "abc123"
    mock_submission.url = "https://reddit.com/r/SaaS/abc123"

    with patch("src.seeds.praw.Reddit") as MockReddit:
        mock_subreddit = MagicMock()
        mock_subreddit.search.return_value = [mock_submission]
        MockReddit.return_value.subreddit.return_value = mock_subreddit

        count = seed_from_reddit(db, config["verticals"][0])
        assert count >= 1


def test_run_seed_stage(db, config):
    with patch("src.seeds.seed_from_appstore", return_value=5) as mock_as, \
         patch("src.seeds.seed_from_reddit", return_value=3) as mock_rd:
        total = run_seed_stage(db, config, vertical_name="business_tools")
        assert total == 8
        mock_as.assert_called_once()
        mock_rd.assert_called_once()
