import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS apps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    source TEXT NOT NULL,
    source_id TEXT,
    category TEXT,
    price_model TEXT,
    estimated_revenue_rank INTEGER,
    url TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source, source_id)
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id INTEGER REFERENCES apps(id),
    source TEXT NOT NULL,
    rating INTEGER,
    text TEXT NOT NULL,
    author TEXT,
    date TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pain_points (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id INTEGER REFERENCES apps(id),
    complaint TEXT NOT NULL,
    frequency_score REAL,
    severity_score REAL,
    is_workflow_blocker BOOLEAN,
    user_quote TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id INTEGER REFERENCES apps(id),
    opportunity_score REAL,
    review_volume INTEGER,
    avg_severity REAL,
    willingness_to_pay_signal REAL,
    build_complexity_estimate TEXT,
    summary TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


def get_connection(db_path="data/pipeline.db"):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn):
    conn.executescript(SCHEMA)
    conn.commit()


def insert_app(conn, *, name, source, source_id, category, price_model, url):
    try:
        cursor = conn.execute(
            "INSERT INTO apps (name, source, source_id, category, price_model, url) VALUES (?, ?, ?, ?, ?, ?)",
            (name, source, source_id, category, price_model, url),
        )
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None


def get_app(conn, app_id):
    return conn.execute("SELECT * FROM apps WHERE id = ?", (app_id,)).fetchone()


def list_apps(conn, source=None):
    if source:
        return conn.execute("SELECT * FROM apps WHERE source = ?", (source,)).fetchall()
    return conn.execute("SELECT * FROM apps").fetchall()


def insert_review(conn, *, app_id, source, rating, text, author, date):
    cursor = conn.execute(
        "INSERT INTO reviews (app_id, source, rating, text, author, date) VALUES (?, ?, ?, ?, ?, ?)",
        (app_id, source, rating, text, author, date),
    )
    conn.commit()
    return cursor.lastrowid


def get_reviews_for_app(conn, app_id):
    return conn.execute("SELECT * FROM reviews WHERE app_id = ?", (app_id,)).fetchall()


def insert_pain_point(conn, *, app_id, complaint, frequency_score, severity_score, is_workflow_blocker, user_quote):
    cursor = conn.execute(
        "INSERT INTO pain_points (app_id, complaint, frequency_score, severity_score, is_workflow_blocker, user_quote) VALUES (?, ?, ?, ?, ?, ?)",
        (app_id, complaint, frequency_score, severity_score, is_workflow_blocker, user_quote),
    )
    conn.commit()
    return cursor.lastrowid


def get_pain_points_for_app(conn, app_id):
    return conn.execute("SELECT * FROM pain_points WHERE app_id = ?", (app_id,)).fetchall()


def insert_opportunity(conn, *, app_id, opportunity_score, review_volume, avg_severity, willingness_to_pay_signal, build_complexity_estimate, summary):
    cursor = conn.execute(
        "INSERT INTO opportunities (app_id, opportunity_score, review_volume, avg_severity, willingness_to_pay_signal, build_complexity_estimate, summary) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (app_id, opportunity_score, review_volume, avg_severity, willingness_to_pay_signal, build_complexity_estimate, summary),
    )
    conn.commit()
    return cursor.lastrowid


def get_opportunity_for_app(conn, app_id):
    return conn.execute("SELECT * FROM opportunities WHERE app_id = ?", (app_id,)).fetchone()


def update_opportunity_score(conn, *, app_id, opportunity_score, willingness_to_pay_signal, avg_severity):
    conn.execute(
        "UPDATE opportunities SET opportunity_score = ?, willingness_to_pay_signal = ?, avg_severity = ? WHERE app_id = ?",
        (opportunity_score, willingness_to_pay_signal, avg_severity, app_id),
    )
    conn.commit()


def list_opportunity_app_ids(conn):
    return conn.execute("SELECT DISTINCT app_id FROM opportunities").fetchall()


def get_top_opportunities(conn, limit=20):
    return conn.execute(
        "SELECT o.*, a.name, a.category, a.price_model, a.url FROM opportunities o JOIN apps a ON o.app_id = a.id ORDER BY o.opportunity_score DESC LIMIT ?",
        (limit,),
    ).fetchall()
