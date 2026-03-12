import pytest
from src.scoring import score_opportunity, run_score_stage
from src.db import insert_app, insert_review, insert_pain_point, insert_opportunity, get_opportunity_for_app


@pytest.fixture
def scoring_config():
    return {
        "scoring_weights": {
            "review_volume": 0.25,
            "avg_severity": 0.35,
            "willingness_to_pay": 0.25,
            "build_complexity_penalty": 0.15,
        }
    }


@pytest.fixture
def scored_app(db):
    app_id = insert_app(db, name="ScoreMe", source="appstore", source_id="com.scoreme", category="Biz", price_model="subscription", url="")
    for i in range(100):
        insert_review(db, app_id=app_id, source="appstore", rating=1, text=f"Bad {i}", author=f"u{i}", date="2024-01-01")
    insert_pain_point(db, app_id=app_id, complaint="Crashes", frequency_score=0.8, severity_score=0.9, is_workflow_blocker=True, user_quote="Crashes")
    insert_pain_point(db, app_id=app_id, complaint="Slow", frequency_score=0.5, severity_score=0.6, is_workflow_blocker=False, user_quote="Slow")
    insert_opportunity(db, app_id=app_id, opportunity_score=0.0, review_volume=100, avg_severity=0.75, willingness_to_pay_signal=0.0, build_complexity_estimate="medium", summary="Build better")
    return app_id


def test_score_opportunity_subscription(db, scored_app, scoring_config):
    score = score_opportunity(db, scored_app, scoring_config["scoring_weights"])
    assert 0 < score < 1
    assert score > 0.2


def test_score_opportunity_paid_vs_freemium(db, scoring_config):
    paid_id = insert_app(db, name="Paid", source="appstore", source_id="paid1", category="Biz", price_model="paid", url="")
    free_id = insert_app(db, name="Free", source="appstore", source_id="free1", category="Biz", price_model="freemium", url="")
    for app_id in [paid_id, free_id]:
        for i in range(20):
            insert_review(db, app_id=app_id, source="appstore", rating=1, text=f"Bad {i}", author=f"u{i}", date="2024-01-01")
        insert_pain_point(db, app_id=app_id, complaint="Bug", frequency_score=0.5, severity_score=0.5, is_workflow_blocker=False, user_quote="Bug")
        insert_opportunity(db, app_id=app_id, opportunity_score=0.0, review_volume=20, avg_severity=0.5, willingness_to_pay_signal=0.0, build_complexity_estimate="low", summary="Fix it")

    paid_score = score_opportunity(db, paid_id, scoring_config["scoring_weights"])
    free_score = score_opportunity(db, free_id, scoring_config["scoring_weights"])
    assert paid_score > free_score


def test_score_opportunity_complexity_penalty(db, scoring_config):
    low_id = insert_app(db, name="Easy", source="appstore", source_id="easy1", category="Biz", price_model="subscription", url="")
    high_id = insert_app(db, name="Hard", source="appstore", source_id="hard1", category="Biz", price_model="subscription", url="")
    for app_id, complexity in [(low_id, "low"), (high_id, "high")]:
        for i in range(50):
            insert_review(db, app_id=app_id, source="appstore", rating=1, text=f"Bad {i}", author=f"u{i}", date="2024-01-01")
        insert_pain_point(db, app_id=app_id, complaint="Bug", frequency_score=0.7, severity_score=0.7, is_workflow_blocker=True, user_quote="Bug")
        insert_opportunity(db, app_id=app_id, opportunity_score=0.0, review_volume=50, avg_severity=0.7, willingness_to_pay_signal=0.0, build_complexity_estimate=complexity, summary="Fix")

    low_score = score_opportunity(db, low_id, scoring_config["scoring_weights"])
    high_score = score_opportunity(db, high_id, scoring_config["scoring_weights"])
    assert low_score > high_score


def test_run_score_stage(db, scored_app, scoring_config):
    run_score_stage(db, scoring_config)
    opp = get_opportunity_for_app(db, scored_app)
    assert opp["opportunity_score"] > 0


def test_score_no_pain_points(db, scoring_config):
    app_id = insert_app(db, name="NoPain", source="appstore", source_id="nopain1", category="Biz", price_model="paid", url="")
    insert_opportunity(db, app_id=app_id, opportunity_score=0.0, review_volume=10, avg_severity=0.0, willingness_to_pay_signal=0.0, build_complexity_estimate="low", summary="None")
    score = score_opportunity(db, app_id, scoring_config["scoring_weights"])
    assert score >= 0
