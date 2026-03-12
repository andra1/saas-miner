import sqlite3
import pytest
from src.db import init_db


@pytest.fixture
def db():
    """In-memory SQLite database, initialized with schema."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    init_db(conn)
    yield conn
    conn.close()


@pytest.fixture
def sample_app(db):
    """Insert a sample app and return its id."""
    cursor = db.execute(
        "INSERT INTO apps (name, source, source_id, category, price_model, url) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ("TestApp", "appstore", "com.test.app", "Business", "subscription", "https://example.com"),
    )
    db.commit()
    return cursor.lastrowid


@pytest.fixture
def sample_reviews(db, sample_app):
    """Insert sample reviews for the sample app. Returns list of review ids."""
    reviews = [
        (sample_app, "appstore", 1, "Terrible UX, crashes constantly", "user1", "2024-01-01"),
        (sample_app, "appstore", 2, "Too expensive for what it does", "user2", "2024-01-02"),
        (sample_app, "reddit", None, "Switched away from TestApp, it's awful", "redditor1", "2024-01-03"),
    ]
    ids = []
    for app_id, source, rating, text, author, date in reviews:
        cursor = db.execute(
            "INSERT INTO reviews (app_id, source, rating, text, author, date) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (app_id, source, rating, text, author, date),
        )
        ids.append(cursor.lastrowid)
    db.commit()
    return ids


@pytest.fixture
def sample_pain_points(db, sample_app):
    """Insert sample pain points for the sample app."""
    points = [
        (sample_app, "App crashes on launch", 0.8, 0.9, True, "Crashes constantly"),
        (sample_app, "Confusing navigation", 0.5, 0.4, False, "Can never find settings"),
    ]
    ids = []
    for app_id, complaint, freq, severity, blocker, quote in points:
        cursor = db.execute(
            "INSERT INTO pain_points (app_id, complaint, frequency_score, severity_score, is_workflow_blocker, user_quote) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (app_id, complaint, freq, severity, blocker, quote),
        )
        ids.append(cursor.lastrowid)
    db.commit()
    return ids
