from src.db import init_db, insert_app, get_app, list_apps, insert_review, get_reviews_for_app, insert_pain_point, get_pain_points_for_app, insert_opportunity, get_opportunity_for_app, get_top_opportunities


def test_init_db_creates_tables(db):
    tables = db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    table_names = {t["name"] for t in tables}
    assert "apps" in table_names
    assert "reviews" in table_names
    assert "pain_points" in table_names
    assert "opportunities" in table_names


def test_insert_and_get_app(db):
    app_id = insert_app(db, name="Notion", source="appstore", source_id="com.notion", category="Productivity", price_model="freemium", url="https://notion.so")
    app = get_app(db, app_id)
    assert app["name"] == "Notion"
    assert app["source"] == "appstore"
    assert app["price_model"] == "freemium"


def test_insert_app_unique_constraint(db):
    insert_app(db, name="Notion", source="appstore", source_id="com.notion", category="Productivity", price_model="freemium", url="https://notion.so")
    result = insert_app(db, name="Notion", source="appstore", source_id="com.notion", category="Productivity", price_model="freemium", url="https://notion.so")
    assert result is None


def test_list_apps(db):
    insert_app(db, name="App1", source="appstore", source_id="1", category="Business", price_model="paid", url="")
    insert_app(db, name="App2", source="reddit_mention", source_id="2", category="Finance", price_model="subscription", url="")
    apps = list_apps(db)
    assert len(apps) == 2


def test_list_apps_by_source(db):
    insert_app(db, name="App1", source="appstore", source_id="1", category="Business", price_model="paid", url="")
    insert_app(db, name="App2", source="reddit_mention", source_id="2", category="Finance", price_model="subscription", url="")
    apps = list_apps(db, source="appstore")
    assert len(apps) == 1
    assert apps[0]["name"] == "App1"


def test_insert_and_get_reviews(db, sample_app):
    insert_review(db, app_id=sample_app, source="appstore", rating=1, text="Horrible", author="user1", date="2024-06-01")
    reviews = get_reviews_for_app(db, sample_app)
    assert len(reviews) == 1
    assert reviews[0]["text"] == "Horrible"
    assert reviews[0]["rating"] == 1


def test_insert_and_get_pain_points(db, sample_app):
    insert_pain_point(db, app_id=sample_app, complaint="Crashes", frequency_score=0.8, severity_score=0.9, is_workflow_blocker=True, user_quote="It crashes all the time")
    points = get_pain_points_for_app(db, sample_app)
    assert len(points) == 1
    assert points[0]["complaint"] == "Crashes"
    assert points[0]["is_workflow_blocker"] == 1


def test_insert_and_get_opportunity(db, sample_app):
    insert_opportunity(db, app_id=sample_app, opportunity_score=0.85, review_volume=150, avg_severity=0.7, willingness_to_pay_signal=1.0, build_complexity_estimate="medium", summary="Build a better version")
    opp = get_opportunity_for_app(db, sample_app)
    assert opp["opportunity_score"] == 0.85
    assert opp["build_complexity_estimate"] == "medium"


def test_get_top_opportunities(db):
    id1 = insert_app(db, name="App1", source="appstore", source_id="1", category="Biz", price_model="paid", url="")
    id2 = insert_app(db, name="App2", source="appstore", source_id="2", category="Biz", price_model="paid", url="")
    insert_opportunity(db, app_id=id1, opportunity_score=0.5, review_volume=10, avg_severity=0.3, willingness_to_pay_signal=0.7, build_complexity_estimate="low", summary="Meh")
    insert_opportunity(db, app_id=id2, opportunity_score=0.9, review_volume=200, avg_severity=0.8, willingness_to_pay_signal=1.0, build_complexity_estimate="medium", summary="Great")
    top = get_top_opportunities(db, limit=2)
    assert len(top) == 2
    assert top[0]["opportunity_score"] >= top[1]["opportunity_score"]
