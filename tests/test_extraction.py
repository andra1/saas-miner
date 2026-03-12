import json
import pytest
from unittest.mock import MagicMock, patch
from src.extraction import build_extraction_prompt, parse_extraction_response, extract_for_app, run_extract_stage
from src.db import insert_app, insert_review, get_pain_points_for_app, get_opportunity_for_app


VALID_RESPONSE = json.dumps({
    "pain_points": [
        {
            "complaint": "App crashes frequently on mobile",
            "frequency_score": 0.7,
            "severity_score": 0.9,
            "is_workflow_blocker": True,
            "representative_quote": "Crashes every time I open it"
        },
        {
            "complaint": "No offline mode available",
            "frequency_score": 0.4,
            "severity_score": 0.5,
            "is_workflow_blocker": False,
            "representative_quote": "Useless without internet"
        },
    ],
    "build_complexity_estimate": "medium",
    "build_complexity_reasoning": "Standard mobile app with sync",
    "opportunity_summary": "Build a stable, offline-first alternative."
})


MALFORMED_RESPONSE = "This is not JSON at all { broken"


@pytest.fixture
def app_with_reviews(db):
    app_id = insert_app(db, name="CrashyApp", source="appstore", source_id="com.crashy", category="Business", price_model="subscription", url="")
    for i in range(15):
        insert_review(db, app_id=app_id, source="appstore", rating=1, text=f"Review {i}: this app is terrible", author=f"user{i}", date="2024-01-01")
    return app_id


def test_build_extraction_prompt():
    reviews = [{"text": "Bad app", "rating": 1}]
    prompt = build_extraction_prompt("TestApp", "Business", reviews)
    assert "TestApp" in prompt
    assert "Business" in prompt
    assert "Bad app" in prompt


def test_parse_extraction_response_valid():
    pain_points, complexity, summary = parse_extraction_response(VALID_RESPONSE)
    assert len(pain_points) == 2
    assert pain_points[0]["complaint"] == "App crashes frequently on mobile"
    assert complexity == "medium"
    assert "offline-first" in summary


def test_parse_extraction_response_malformed():
    result = parse_extraction_response(MALFORMED_RESPONSE)
    assert result is None


def test_extract_for_app(db, app_with_reviews):
    mock_message = MagicMock()
    mock_message.content = [MagicMock(text=VALID_RESPONSE)]
    mock_message.usage = MagicMock(input_tokens=500, output_tokens=300)

    mock_client = MagicMock()
    mock_client.messages.create.return_value = mock_message

    with patch("src.extraction.anthropic.Anthropic", return_value=mock_client):
        result = extract_for_app(db, app_with_reviews, min_reviews=10)
        assert result is True

    points = get_pain_points_for_app(db, app_with_reviews)
    assert len(points) == 2

    opp = get_opportunity_for_app(db, app_with_reviews)
    assert opp is not None
    assert opp["build_complexity_estimate"] == "medium"


def test_extract_for_app_skips_below_threshold(db):
    app_id = insert_app(db, name="FewReviews", source="appstore", source_id="com.few", category="Biz", price_model="paid", url="")
    for i in range(3):
        insert_review(db, app_id=app_id, source="appstore", rating=1, text=f"Bad {i}", author=f"u{i}", date="2024-01-01")

    result = extract_for_app(db, app_id, min_reviews=10)
    assert result is False


def test_extract_for_app_handles_api_error(db, app_with_reviews):
    mock_client = MagicMock()
    mock_client.messages.create.side_effect = Exception("API error")

    with patch("src.extraction.anthropic.Anthropic", return_value=mock_client):
        result = extract_for_app(db, app_with_reviews, min_reviews=10)
        assert result is False


def test_run_extract_stage(db, app_with_reviews):
    with patch("src.extraction.extract_for_app", return_value=True) as mock_extract:
        config = {"min_reviews_threshold": 10}
        count = run_extract_stage(db, config)
        assert count == 1
        mock_extract.assert_called_once()
